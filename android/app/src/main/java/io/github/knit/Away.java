package io.github.knit;

import android.content.Context;
import android.util.Log;
import computer.iroh.*;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import kotlin.coroutines.Continuation;
import kotlin.coroutines.CoroutineContext;
import kotlin.coroutines.intrinsics.IntrinsicsKt;

/** The way to the laptop over the internet. The library iroh finds the laptop by its name (a public key) and goes straight to it or, if that is impossible, through a relay; a door on this device leads there. What goes through is encrypted twice, and the laptop must show the certificate that was seen when pairing. On the laptop dumbpipe answers, so this speaks its language. */
final class Away {
    private static final byte[] TALK = "DUMBPIPEV0".getBytes(), HELLO = "hello".getBytes(); private static final int PIECE = 1 << 16;
    private static Endpoint end; private static final java.util.Map<String, ServerSocket> doors = new java.util.HashMap<>(); private static Method read, arrived; private static boolean known; private static volatile Connection now;
    interface Ask { Object of(Continuation<Object> c) throws Exception; }
    /** Waits for one answer of the library. */
    @SuppressWarnings("unchecked") private static <T> T wait(int s, Ask a) throws IOException {
        CompletableFuture<Object> f = new CompletableFuture<>(); try {
            Object r = a.of(new Continuation<Object>() { @Override public CoroutineContext getContext() { return kotlinx.coroutines.Dispatchers.getIO(); } @Override public void resumeWith(Object v) { try { kotlin.ResultKt.throwOnFailure(v); f.complete(v); } catch (Throwable e) { f.completeExceptionally(e); } } });
            return (T) (r != IntrinsicsKt.getCOROUTINE_SUSPENDED() ? r : s == 0 ? f.get() : f.get(s, TimeUnit.SECONDS));
        } catch (Exception e) { Throwable x = e.getCause() == null ? e : e.getCause(); throw new IOException("internet way: " + x, x); }
    }
    static boolean good(String t) { return t != null && t.matches("endpoint[a-z2-7]{40,80}"); }
    static boolean can(Context c) { return new java.io.File(c.getApplicationInfo().nativeLibraryDir, "libiroh_ffi.so").exists(); }
    /** "direct" or "relay" while the way is in use. */
    static String how() { Connection c = now; if (c != null) try { for (PathSnapshot p : c.paths()) if (p.isSelected()) return p.isRelay() ? "relay" : "direct"; } catch (Exception e) { /* closed just now */ } return ""; }
    private static void shut(AutoCloseable x) { if (x != null) try { x.close(); } catch (Exception e) { /* closed already */ } }
    static synchronized void stop() { for (ServerSocket d : doors.values()) shut(d); doors.clear(); Endpoint e = end; end = null; now = null; if (e != null) new Thread(() -> { try { wait(5, e::shutdown); } catch (IOException x) { /* it goes anyway */ } shut(e); }, "knit-away-end").start(); }
    private static synchronized void ready(Context c) throws NoSuchMethodException { if (!known) { IrohAndroid.INSTANCE.installAndroidContext(c.getApplicationContext()); read = RecvStream.class.getMethod("read-qim9Vi0", int.class, Continuation.class); arrived = SendStream.class.getMethod("stopped-JlBESG8", Continuation.class); known = true; } }
    // this device is found by its own name, while it stands in for the laptop
    private static volatile Endpoint home; private static volatile Object turn;
    /** With port 0 only the name is made and kept. */
    static void home(Knit k, int port) {
        Object me = turn = new Object(); run("knit-home", () -> { if (!can(k.c)) return; ready(k.c); String kept = k.p.getString("standkey", null); byte[] key = kept == null ? new byte[32] : android.util.Base64.decode(kept, android.util.Base64.NO_WRAP); if (kept == null) { new java.security.SecureRandom().nextBytes(key); k.p.edit().putString("standkey", android.util.Base64.encodeToString(key, android.util.Base64.NO_WRAP)).apply(); }
            EndpointOptions o = new EndpointOptions(); o.setPreset(Iroh_ffiKt.presetN0()); o.setSecretKey(key); o.setAlpns(java.util.List.of(TALK)); Endpoint e = wait(10, x -> Endpoint.Companion.bind(o, x)); if (turn != me) { wait(5, e::shutdown); return; } home = e; try { wait(20, e::online); } catch (IOException x) { /* no internet now; it may come */ } String t = EndpointTicket.Companion.fromAddr(new EndpointAddr(e.id(), null, java.util.List.of())).toString(); if (good(t)) { k.p.edit().putString("standway", t).apply(); Line l = k.line; org.json.JSONObject a = Stand.about(k); if (l != null && a != null) l.put(a); } if (port == 0) { homeOff(); return; }
            while (turn == me) { Incoming i = wait(0, e::acceptNext); if (i == null) break; run("knit-home-line", () -> { Accepting a = wait(10, i::accept); Connection d = wait(15, a::connect); BiStream b = wait(15, d::acceptBi); RecvStream in = b.recv(); byte[] h = new byte[0]; while (h.length < HELLO.length) { int want = HELLO.length - h.length; byte[] r = wait(10, x -> read.invoke(in, want, x)); if (r.length == 0) return; byte[] j = java.util.Arrays.copyOf(h, h.length + r.length); System.arraycopy(r, 0, j, h.length, r.length); h = j; } if (!java.util.Arrays.equals(h, HELLO)) return; try (Socket s = new Socket("127.0.0.1", port)) { s.setTcpNoDelay(true); both(s, b.send(), in); } finally { try { d.close(0L, new byte[0]); } catch (Exception x) { /* closed */ } } }); } });
    }
    static void homeOff() { turn = null; Endpoint e = home; home = null; if (e != null) new Thread(() -> { try { wait(5, e::shutdown); } catch (IOException x) { /* it goes anyway */ } shut(e); }, "knit-home-end").start(); }
    private static synchronized int door(Context c, String ticket) throws IOException {
        ServerSocket was = doors.get(ticket); if (was != null && !was.isClosed()) return was.getLocalPort(); if (!can(c)) throw new IOException("This device has no part for the internet way.");
        try {
            ready(c); if (end == null) { EndpointOptions o = new EndpointOptions(); o.setPreset(Iroh_ffiKt.presetN0()); end = wait(10, k -> Endpoint.Companion.bind(o, k)); } Endpoint e = end; EndpointAddr a = EndpointTicket.Companion.fromString(ticket).endpointAddr(); ServerSocket s = new ServerSocket(0, 8, InetAddress.getByName("127.0.0.1")); doors.put(ticket, s);
            run("knit-away", () -> { while (true) { Socket x = s.accept(); run("knit-away-line", () -> through(e, a, x)); } }); return s.getLocalPort();
        } catch (IOException e) { stop(); throw e; } catch (Throwable e) { stop(); Log.i("Knit", "away: " + e); throw new IOException("There is no way out to the internet.", e); }
    }
    interface Work { void go() throws Exception; }
    private static void run(String n, Work w) { Thread t = new Thread(() -> { try { w.go(); } catch (Exception e) { if (!(e instanceof java.net.SocketException)) Log.i("Knit", n + ": " + e.getMessage()); } }, n); t.setDaemon(true); t.start(); }
    /** One connection of ours, one of theirs, and what comes in at either goes out at the other. */
    private static void through(Endpoint e, EndpointAddr a, Socket x) throws Exception {
        Connection c = null; try (Socket s = x) {
            s.setTcpNoDelay(true); Connection d = c = wait(18, k -> e.connect(a, TALK, k)); now = d; BiStream b = wait(10, d::openBi); SendStream out = b.send(); RecvStream in = b.recv(); wait(10, k -> out.writeAll(HELLO, k));
            both(s, out, in);
        } finally { if (now == c) now = null; if (c != null) { try { c.close(0L, new byte[0]); } catch (Exception y) { /* closed already */ } shut(c); } }
    }
    private static void both(Socket s, SendStream out, RecvStream in) throws Exception {
            java.util.concurrent.CountDownLatch back = new java.util.concurrent.CountDownLatch(1); run("knit-away-back", () -> { Socket q = s; try { OutputStream o = q.getOutputStream(); byte[] r; while ((r = wait(0, k -> read.invoke(in, PIECE, k))).length > 0) o.write(r); q.shutdownOutput(); } finally { back.countDown(); } });
            InputStream i = s.getInputStream(); byte[] m = new byte[PIECE]; int n; try { while ((n = i.read(m)) > 0) { byte[] p = n == m.length ? m.clone() : java.util.Arrays.copyOf(m, n); wait(0, k -> out.writeAll(p, k)); } } catch (java.net.SocketException y) { /* closed on this side; what was read before still has to arrive */ }
            wait(5, out::finish); try { wait(15, k -> arrived.invoke(out, k)); back.await(15, TimeUnit.SECONDS); } catch (IOException y) { /* the other side has closed already */ }
    }
    static Line line(Context c, String ticket, byte[] pin) throws IOException { return new Line("127.0.0.1", door(c, ticket), pin, 5000); }
}

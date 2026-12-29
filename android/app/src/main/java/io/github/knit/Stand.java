package io.github.knit;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.util.Log;
import java.io.IOException;
import java.math.BigInteger;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.security.auth.x500.X500Principal;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** While the laptop is off, one phone stands in for it: the others connect to this one as they do to the laptop, and it passes on. Only devices that the laptop has introduced to each other are let in. */
final class Stand {
    static final int PORT = 47814; static volatile Stand now; private static volatile SSLContext tls; private static volatile byte[] pin;
    private static final class Dev { final String id, name, what; final Line line; volatile long delay = -1; volatile JSONObject state = new JSONObject(); Dev(String id, String name, String what, Line line) { this.id = id; this.name = name; this.what = what; this.line = line; } }
    /** What an order brought back. */
    private static final class Back { final boolean ok; final String say; final Object d; Back(boolean ok, String say, Object d) { this.ok = ok; this.say = say; this.d = d; } }
    /** The other end of a stream, which stays open until over. */
    private static final class End { final Line line; final CountDownLatch over; End(Line line, CountDownLatch over) { this.line = line; this.over = over; } void end() { line.closeNow(); over.countDown(); } }
    private static final class Wire { final String[] from, to; final String text, kind, name; volatile End a, b; Wire(String[] from, String[] to, String kind, String name, String text) { this.from = from; this.to = to; this.kind = kind; this.name = name; this.text = text; } String key() { return String.join(">", from[0], from[1], to[0], to[1]); } void end() { if (a != null) a.end(); if (b != null) b.end(); } }
    private static final class Haul { final JSONObject job; volatile boolean stop; volatile long base; volatile Line line; volatile CompletableFuture<Back> file; Haul(JSONObject job) { this.job = job; } void stop() { stop = true; Line l = line; if (l != null) l.closeNow(); CompletableFuture<Back> f = file; if (f != null) f.complete(new Back(false, "Stopped.", null)); } }
    private static final class No extends Exception { No(String s) { super(s); } }
    private static final String GONE = "That device is not connected right now.", LAPTOP = "The laptop is not connected right now.";
    private final Knit k; private final ServerSocket door; private DatagramSocket calls; private android.net.wifi.WifiManager.MulticastLock lock; private final byte[] own = new byte[16]; private volatile boolean shut; private final AtomicInteger n = new AtomicInteger();
    private final Map<String, Dev> on = new ConcurrentHashMap<>(); private final Map<Integer, CompletableFuture<Back>> waits = new ConcurrentHashMap<>(); private final Map<String, CompletableFuture<End>> ends = new ConcurrentHashMap<>(); private final Map<String, JSONObject> jobs = new ConcurrentHashMap<>(), live = new ConcurrentHashMap<>(); private final Map<String, Line> lines = new ConcurrentHashMap<>(); private final Map<String, Haul> hauls = new ConcurrentHashMap<>(); private final Map<String, Wire> wires = new ConcurrentHashMap<>();

    // the certificate of this device
    static synchronized byte[] pin() throws IOException {
        if (pin != null) return pin; try { KeyStore s = KeyStore.getInstance("AndroidKeyStore"); s.load(null); if (!s.containsAlias("knit-stand")) { KeyPairGenerator g = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore"); g.initialize(new KeyGenParameterSpec.Builder("knit-stand", KeyProperties.PURPOSE_SIGN).setDigests(KeyProperties.DIGEST_NONE, KeyProperties.DIGEST_SHA256, KeyProperties.DIGEST_SHA384, KeyProperties.DIGEST_SHA512).setCertificateSubject(new X500Principal("CN=Knit")).setCertificateSerialNumber(BigInteger.ONE).build()); g.generateKeyPair(); }
            KeyManagerFactory f = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm()); f.init(s, null); SSLContext c = SSLContext.getInstance("TLS"); c.init(f.getKeyManagers(), null, null); tls = c; return pin = Knit.sha(s.getCertificate("knit-stand").getEncoded()); } catch (java.security.GeneralSecurityException | RuntimeException e) { throw new IOException("no certificate", e); }
    }
    static List<String> addresses() { List<String> l = new ArrayList<>(); try { for (java.net.NetworkInterface i : java.util.Collections.list(java.net.NetworkInterface.getNetworkInterfaces())) if (i.isUp() && !i.isLoopback() && !i.isPointToPoint() && !i.getName().startsWith("rmnet")) for (java.net.InetAddress a : java.util.Collections.list(i.getInetAddresses())) if (a instanceof java.net.Inet4Address) l.add(a.getHostAddress()); } catch (IOException | RuntimeException e) { /* none */ } return l; }
    /** What the laptop tells the others about this device. */
    static JSONObject about(Knit k) { try { return Knit.o("t", "kin", "v", Knit.o("pin", Base64.encodeToString(pin(), Base64.NO_WRAP), "port", PORT, "hosts", new JSONArray(addresses()), "away", k.p.getBoolean("standaway", false) ? k.p.getString("standway", "") : "")); } catch (IOException e) { Log.w("Knit", "stand", e); return null; } }

    static synchronized Stand open(Knit k) throws IOException { if (now == null) now = new Stand(k); return now; }
    static synchronized void close() { Stand s = now; now = null; if (s != null) s.end(); }
    boolean busy() { return !lines.isEmpty() || !wires.isEmpty() || !hauls.isEmpty(); }
    String key() { return Knit.hex(own); }
    private Stand(Knit k) throws IOException {
        this.k = k; pin(); new java.security.SecureRandom().nextBytes(own); door = new ServerSocket(); door.setReuseAddress(true); door.bind(new java.net.InetSocketAddress(PORT)); run("knit-stand", () -> { while (!shut) { Socket s = door.accept(); run("knit-stand-line", () -> serve(s)); } });
        try { lock = k.c.getSystemService(android.net.wifi.WifiManager.class).createMulticastLock("knit-stand"); lock.acquire(); calls = new DatagramSocket(PORT + 1); byte[] me = name16(pin()); run("knit-stand-call", () -> { while (!shut) { DatagramPacket p = new DatagramPacket(new byte[64], 64); calls.receive(p); if (new String(p.getData(), 0, p.getLength(), StandardCharsets.ISO_8859_1).equals("knit?" + new String(me, StandardCharsets.US_ASCII))) { byte[] a = ("knit!" + new String(me, StandardCharsets.US_ASCII)).getBytes(StandardCharsets.US_ASCII); calls.send(new DatagramPacket(a, a.length, p.getSocketAddress())); } } }); } catch (IOException | RuntimeException e) { Log.i("Knit", "stand call: " + e); }
        run("knit-stand-beat", () -> { while (!shut) { Thread.sleep(8000); for (Dev d : on.values()) d.line.put(Knit.o("t", "ping", "v", System.nanoTime() / 1000000)); } });
        if (k.p.getBoolean("standaway", false)) Away.home(k, PORT); Log.i("Knit", "stands in");
    }
    static byte[] name16(byte[] pin) { return Base64.encodeToString(pin, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP).substring(0, 16).getBytes(StandardCharsets.US_ASCII); }
    private void end() { shut = true; try { door.close(); } catch (IOException e) { /* closed */ } if (calls != null) calls.close(); if (lock != null && lock.isHeld()) lock.release(); Away.homeOff(); for (Haul h : hauls.values()) h.stop(); for (Wire w : wires.values()) w.end(); for (Line l : lines.values()) l.closeNow(); for (Dev d : on.values()) d.line.closeNow(); Log.i("Knit", "stands in no more"); }
    private interface Work { void go() throws Exception; }
    private static void run(String name, Work w) { Thread t = new Thread(() -> { try { w.go(); } catch (Exception e) { if (!(e instanceof IOException)) Log.w("Knit", name, e); } }, name); t.setDaemon(true); t.start(); }

    // who comes in
    private void serve(Socket raw) throws Exception {
        Line l; try { raw.setSoTimeout(8000); raw.setTcpNoDelay(true); l = new Line(raw, tls); } catch (IOException e) { raw.close(); return; }
        try { l.patience(8000); JSONObject h = l.answer(); String id = h.optString("id"), key = h.optString("key"), want = id.equals(k.me()) ? key() : k.kin(id) == null ? "" : k.kin(id).optString("key");
            if (want.isEmpty() || !MessageDigest.isEqual(want.getBytes(StandardCharsets.UTF_8), key.getBytes(StandardCharsets.UTF_8))) { l.put(Knit.o("ok", false, "say", "These two do not know each other yet. Connect both to the laptop once.")); l.close(); Thread.sleep(500); return; }
            l.patience(0); String name = id.equals(k.me()) ? k.name() : k.kin(id).optString("name"), sid = h.optString("sid"); switch (h.optString("ch")) {
                case "main": main(l, id, name, h.optString("what")); break;
                case "file": file(l, id, name, h); break;
                case "get": give(l, id, name, h); break;
                case "screen": screen(l, id, name, h); break;
                case "cast": case "wire": case "take": { CompletableFuture<End> f = ends.remove(sid); CountDownLatch over = new CountDownLatch(1); if (f != null && f.complete(new End(l, over))) over.await(); break; }
                default: l.put(Knit.o("ok", false, "say", LAPTOP)); l.close(); Thread.sleep(300); } } finally { l.closeNow(); }
    }
    private void main(Line l, String id, String name, String what) throws Exception {
        Dev d = new Dev(id, name, what, l), old = on.put(id, d); if (old != null) old.line.closeNow(); l.put(Knit.o("ok", true, "name", k.laptop(), "me", id)); l.patience(30000); all();
        try { while (true) { Line.Frame f = l.get(); JSONObject m = f.o; if (m == null) continue; switch (m.optString("t")) {
            case "state": { JSONObject v = m.optJSONObject("v"), was = d.state; if (v == null) break; d.state = v; if (!short_(v).equals(short_(was))) all(); break; }
            case "do": run("knit-stand-do", () -> { Back b = order(d, m); if (m.has("n")) l.put(Knit.o("t", "done", "n", m.optInt("n"), "ok", b.ok, "say", b.say, "d", b.d == null ? JSONObject.NULL : b.d)); }); break;
            case "done": { CompletableFuture<Back> w = waits.remove(m.optInt("n")); if (w != null) w.complete(new Back(m.optBoolean("ok"), m.optString("say"), m.isNull("d") ? null : m.opt("d"))); break; }
            case "ping": l.put(Knit.o("t", "pong", "v", m.has("v") ? m.opt("v") : JSONObject.NULL)); break;
            case "pong": d.delay = Math.max(0, System.nanoTime() / 1000000 - m.optLong("v")); break;
            case "handsoff": for (Wire w : wires.values()) if (w.from[0].equals(id) && w.from[1].equals(m.optString("port"))) w.end(); break;
            case "end": { String x = m.optString("key"); if (x.startsWith("w")) unplug(x.substring(1)); else { Line y = lines.get(x); if (y != null) y.closeNow(); } break; }
            case "stop": { Haul h = hauls.get(m.optString("id")); if (h != null) h.stop(); else { Line y = lines.get(m.optString("id")); if (y != null) y.closeNow(); } break; }
            default: } } } finally { if (on.remove(id, d)) { for (Wire w : wires.values()) if (w.from[0].equals(id) || w.to[0].equals(id)) w.end(); all(); } }
    }
    /** What must be told at once; how full the memory is can wait. */
    private static String short_(JSONObject s) { return s.optInt("battery") + s.optString("charging") + s.optString("hands") + s.optString("reach") + s.optString("volume") + s.optString("ports") + s.optString("folders") + s.optString("disk"); }
    private String called(String id) { Dev d = on.get(id); if (d != null) return d.name; JSONObject x = k.kin(id); return id.equals(k.me()) ? k.name() : id.equals("laptop") ? k.laptop() : x == null ? "A device that is gone" : x.optString("name"); }
    private JSONObject row(String id, String name, String what) { Dev d = on.get(id); JSONObject s = new JSONObject(); if (d != null) for (java.util.Iterator<String> i = d.state.keys(); i.hasNext(); ) { String x = i.next(); if (!x.equals("ports")) Ports.put(s, x, d.state.opt(x)); } return Knit.o("id", id, "name", name, "what", what, "on", d != null, "state", s, "way", d == null ? "" : "without the laptop", "delay", d == null || d.delay < 0 ? JSONObject.NULL : d.delay); }
    /** Everybody hears who is there, what is on its way and what goes on. */
    private synchronized void all() {
        JSONArray l = new JSONArray().put(row("laptop", k.laptop(), "laptop")).put(row(k.me(), k.name(), k.tablet() ? "tablet" : "phone")); JSONArray kin = k.kin(); for (int i = 0; i < kin.length(); i++) l.put(row(kin.optJSONObject(i).optString("id"), kin.optJSONObject(i).optString("name"), kin.optJSONObject(i).optString("what")));
        JSONArray lv = new JSONArray(live.values()); JSONObject m = Knit.o("t", "all", "devices", l, "jobs", new JSONArray(jobs.values()), "live", lv, "scenes", new JSONArray(), "stand", k.me()), b = Knit.o("t", "board", "v", board()); for (Dev d : on.values()) if (d.line.waiting() < 1 << 20) { d.line.put(m); d.line.put(b); }
    }
    private void shows(String key, String text, String kind, String who, Line line) { live.put(key, Knit.o("key", key, "text", text, "kind", kind, "who", who)); if (line != null) lines.put(key, line); all(); }
    private void hides(String key) { live.remove(key); lines.remove(key); all(); }

    // orders
    private Back pass(String from, String name, String to, JSONObject m, int seconds) {
        Dev d = on.get(to); if (d == null) return new Back(false, to.equals("laptop") ? LAPTOP : GONE, null); int me = n.incrementAndGet(); CompletableFuture<Back> f = new CompletableFuture<>(); waits.put(me, f); try { d.line.put(new JSONObject(m.toString()).put("t", "do").put("from", from).put("who", name).put("n", me)); return f.get(seconds, TimeUnit.SECONDS); } catch (TimeoutException e) { return new Back(false, "No answer from the other device.", null); } catch (Exception e) { return new Back(false, "That did not work.", null); } finally { waits.remove(me); }
    }
    private Back order(Dev d, JSONObject m) {
        String to = m.optString("to"), act = m.optString("act"); JSONObject v = m.optJSONObject("v"); if (!to.equals("laptop")) return pass(d.id, d.name, to, m, act.equals("cast") || act.equals("view") ? 45 : 20);
        if (act.equals("copy") && v != null) return copy(d, v); if (act.equals("plug") && v != null) return plug(d, v); if (act.equals("unplug")) { String x = m.optString("v"); if (x.startsWith("brief:")) { for (Wire w : wires.values()) if (w.from[0].equals(x.substring(6)) && w.to[0].equals(d.id)) w.end(); } else unplug(x); return new Back(true, "", null); }
        return new Back(false, LAPTOP, null);
    }
    /** Another device opens its end of a stream; its owner may have to allow it first. */
    private End end(String dev, String act, JSONObject m, int seconds, String no) throws No {
        Dev d = on.get(dev); if (d == null) throw new No(GONE); int me = n.incrementAndGet(); String sid = "s" + me; CompletableFuture<End> got = new CompletableFuture<>(); CompletableFuture<Back> said = new CompletableFuture<>(); ends.put(sid, got); waits.put(me, said); JSONObject v = m.optJSONObject("v") == null ? new JSONObject() : m.optJSONObject("v"); Ports.put(v, "sid", sid); Ports.put(m, "v", v); Ports.put(m, "t", "do"); Ports.put(m, "act", act); Ports.put(m, "sid", sid); Ports.put(m, "n", me);
        said.thenAccept(b -> { if (!b.ok) got.completeExceptionally(new No(b.say.isEmpty() ? "It was not allowed." : b.say)); }); d.line.put(m); try { return got.get(seconds, TimeUnit.SECONDS); } catch (java.util.concurrent.ExecutionException e) { throw e.getCause() instanceof No ? (No) e.getCause() : new No("It was interrupted."); } catch (TimeoutException | InterruptedException e) { throw new No(no); } finally { ends.remove(sid); waits.remove(me); }
    }
    private static void to(Line l, Line.Frame f, long most) throws IOException { while (l.waiting() > most) { if (l.shut()) throw new IOException("closed"); try { Thread.sleep(2); } catch (InterruptedException e) { throw new IOException(e); } } if (l.shut()) throw new IOException("closed"); if (f.d != null) l.data(f.d, f.d.length); else if (f.o != null) l.put(f.o); else l.put(f.l); }
    /** Both ways, until one side has had enough. */
    private static void join(Line a, Line b) { CountDownLatch c = new CountDownLatch(1); for (Line[] x : new Line[][] {{a, b}, {b, a}}) run("knit-stand-pipe", () -> { try { while (true) to(x[1], x[0].get(), 400000); } finally { c.countDown(); } }); try { c.await(); } catch (InterruptedException e) { /* over */ } a.closeNow(); b.closeNow(); }
    private void refuse(Line l, String why) throws InterruptedException { l.put(Knit.o("ok", false, "say", why)); l.close(); Thread.sleep(400); }
    private void screen(Line l, String id, String name, JSONObject h) throws Exception {
        String of = h.optString("of", "laptop"), port = h.optString("port"); if (of.equals("laptop")) { refuse(l, LAPTOP); return; } End e; Line.Frame first; try { e = port.isEmpty() ? end(of, "cast", Knit.o("from", id, "who", name, "w", h.optInt("w", 1080), "fps", h.optInt("fps", 60), "rate", h.optInt("rate", 8000)), 90, "Nobody allowed it on the device.") : end(of, "lend", Knit.o("from", id, "who", name, "port", port, "to", id, "v", Knit.o("port", port)), 90, "Nobody allowed it on the device."); } catch (No x) { refuse(l, x.getMessage()); return; }
        String key = "e" + n.incrementAndGet(); try { first = e.line.get(); if (first.o != null && first.o.has("no")) { refuse(l, first.o.optString("no")); return; } shows(key, name + (port.isEmpty() ? " sees " : " sees a camera of ") + called(of), port.isEmpty() ? "screen" : "cam", id, l); l.put(Knit.o("ok", true)); to(l, first, 1 << 20); join(l, e.line); } finally { e.end(); hides(key); }
    }

    // files
    private JSONObject job(String name, long size, String from, String to) { JSONObject j = Knit.o("id", "j" + n.incrementAndGet(), "name", name, "size", size, "done", 0L, "from", from, "to", to, "state", "on"); jobs.put(j.optString("id"), j); return j; }
    private void done(JSONObject j, boolean ok, String say) { Ports.put(j, "state", ok ? "ok" : "bad"); Ports.put(j, "say", say); String id = j.optString("id"); k.main.postDelayed(() -> jobs.remove(id), ok ? 120000 : 600000); }
    private void file(Line l, String id, String name, JSONObject h) throws Exception {
        Haul w = h.has("haul") ? hauls.get(h.optString("haul")) : null; if (h.has("haul")) { if (w == null || w.stop || w.file == null) { refuse(l, "Stopped."); return; } if (h.has("bad")) { w.file.complete(new Back(false, h.optString("bad"), null)); return; } w.line = l; }
        JSONObject j = w != null ? w.job : job(h.optString("name"), h.optLong("size"), id, h.optString("to")); long base = w == null ? 0 : w.base; if (w == null) { lines.put(j.optString("id"), l); all(); } Back b = new Back(false, "It was interrupted.", null); End e = null;
        try { String to = h.optString("to"); if (to.equals("laptop")) throw new No(LAPTOP); JSONObject m = Knit.o("who", w == null ? name : called(j.optString("from")), "name", h.optString("name"), "size", h.optLong("size")); for (String x : new String[] {"mime", "left", "count", "folder", "clip", "extra", "quiet", "over"}) if (h.has(x)) Ports.put(m, x, h.opt(x)); if (w != null) Ports.put(m, "quiet", 1); e = end(to, "take", m, 25, "The other device did not answer.");
            l.put(Knit.o("ok", true, "go", true)); long last = 0, at = 0; Line back = e.line; CompletableFuture<Back> said = new CompletableFuture<>(); run("knit-stand-said", () -> { try { JSONObject a = back.answer(); said.complete(new Back(a.optBoolean("ok"), a.optString("say"), null)); } catch (IOException x) { said.complete(new Back(false, "The other device stopped it.", null)); } });
            while (true) { Line.Frame f = l.get(); if (said.isDone()) { b = said.get(); break; } to(back, f, 4 << 20); if (f.d != null) { at += f.d.length; Ports.put(j, "done", base + at); if (System.currentTimeMillis() - last > 500) { last = System.currentTimeMillis(); all(); } } else if (f.o != null && f.o.has("end")) { b = said.get(60, TimeUnit.SECONDS); break; } }
        } catch (No x) { b = new Back(false, x.getMessage(), null); } catch (IOException | TimeoutException x) { /* interrupted */ } finally { if (e != null) e.end(); if (w != null) w.line = null; else { done(j, b.ok, b.say); lines.remove(j.optString("id")); } l.put(Knit.o("ok", b.ok, "say", b.say)); l.close(); if (w != null && w.file != null) w.file.complete(b); all(); Thread.sleep(300); }
    }
    private void give(Line l, String id, String name, JSONObject h) throws Exception {
        String of = h.optString("of", "laptop"); if (of.equals("laptop")) { refuse(l, LAPTOP); return; } End e; try { e = end(of, "read", Knit.o("who", name, "from", id, "v", Knit.o("path", h.optString("path"), "from", h.optLong("from"))), 25, "The other device did not answer."); } catch (No x) { refuse(l, x.getMessage()); return; }
        String key = "g" + n.incrementAndGet(); lines.put(key, l); try { while (true) { Line.Frame f = e.line.get(); to(l, f, 4 << 20); if (f.o != null && (f.o.has("end") || !f.o.optBoolean("ok", true))) { l.patience(120000); try { l.get(); } catch (IOException x) { /* closed after the last piece */ } break; } } } finally { e.end(); lines.remove(key); }
    }
    private Object ask(String dev, String act, JSONObject v) throws No { Back b = pass(k.me(), "Knit", dev, Knit.o("act", act, "v", v), 30); if (!b.ok) throw new No(b.say.isEmpty() ? "That did not work." : b.say); return b.d; }
    private Back copy(Dev d, JSONObject v) {
        String src = v.optString("from"), dst = v.optString("to"), folder = v.optString("folder"); JSONArray l = v.optJSONArray("items"); if (l == null || l.length() == 0) return new Back(false, "Nothing was chosen.", null); if (src.equals("laptop") || dst.equals("laptop")) return new Back(false, LAPTOP, null); if (!on.containsKey(src) || !on.containsKey(dst)) return new Back(false, GONE, null);
        for (int i = 0; src.equals(dst) && i < l.length(); i++) if ((folder + "/").startsWith(l.optJSONObject(i).optString("path") + "/")) return new Back(false, "A folder cannot go into itself.", null);
        boolean move = v.optBoolean("move"); try { if (move && src.equals(dst)) { for (int i = 0; i < l.length(); i++) ask(src, "move", Knit.o("path", l.optJSONObject(i).optString("path"), "to", folder)); return new Back(true, "Moved", null); } } catch (No e) { return new Back(false, e.getMessage(), null); }
        JSONObject j = job(l.length() == 1 ? l.optJSONObject(0).optString("name") : l.length() + " things", 0, src, dst); String id = j.optString("id"); Haul h = new Haul(j); hauls.put(id, h); all();
        run("knit-stand-haul", () -> { boolean ok = false; String say = "It was interrupted."; try { List<JSONObject> todo = new ArrayList<>(); List<String> where = new ArrayList<>(); long[] size = {0}; for (int i = 0; i < l.length(); i++) walk(h, src, dst, l.optJSONObject(i), folder, todo, where, size); Ports.put(j, "files", todo.size());
            for (int i = 0; i < todo.size(); i++) { if (h.stop) throw new No("Stopped."); JSONObject x = todo.get(i); h.file = new CompletableFuture<>(); JSONObject q = Knit.o("path", x.optString("path"), "for", dst, "haul", id); if (!where.get(i).isEmpty()) Ports.put(q, "folder", where.get(i)); ask(src, "fetch", q); Back b = null; long seen = -1; while (b == null) try { b = h.file.get(30, TimeUnit.SECONDS); } catch (TimeoutException e) { long now = j.optLong("done"); if (now == seen || !on.containsKey(src)) { h.stop(); throw new No("The other device did not answer any more."); } seen = now; } if (!b.ok) throw new No(b.say.isEmpty() ? "It did not arrive whole." : b.say); h.base += x.optLong("size"); Ports.put(j, "done", h.base); Ports.put(j, "gone", i + 1); }
            if (move) for (int i = 0; i < l.length(); i++) ask(src, "trash", Knit.o("path", l.optJSONObject(i).optString("path"))); ok = true; say = (l.length() == 1 ? j.optString("name") : todo.size() + " files") + " arrived"; } catch (No e) { say = e.getMessage(); } finally { hauls.remove(id); done(j, ok, say); all(); } }); return new Back(true, "Copying to " + called(dst), null);
    }
    private void walk(Haul h, String src, String dst, JSONObject x, String folder, List<JSONObject> todo, List<String> where, long[] size) throws No {
        if (h.stop) throw new No("Stopped."); if (todo.size() > 50000) throw new No("These are too many files at once."); if (!x.optBoolean("dir")) { todo.add(x); where.add(folder); size[0] += x.optLong("size"); Ports.put(h.job, "size", size[0]); return; } if (folder.isEmpty()) throw new No("Choose a folder for that.");
        JSONArray l = (JSONArray) ask(src, "ls", Knit.o("path", x.optString("path"))); String me = String.valueOf(ask(dst, "mkdir", Knit.o("path", folder, "name", x.optString("name"), "other", 1))); for (int i = 0; l != null && i < l.length(); i++) walk(h, src, dst, l.optJSONObject(i), me, todo, where, size);
    }

    // microphones, sound and cameras of one, for another
    private JSONArray ports(String dev) { Dev d = on.get(dev); JSONArray a = d == null ? null : d.state.optJSONArray("ports"); return a == null ? new JSONArray() : a; }
    private JSONObject port(String dev, String id) { JSONArray a = ports(dev); JSONObject first = null; for (int i = 0; i < a.length(); i++) { JSONObject p = a.optJSONObject(i); if (p.optString("id").equals(id)) return p; if (id.equals("main") && p.optString("kind").equals("speaker") && (first == null || p.optBoolean("main"))) first = p; } return first; }
    private static boolean fits(String a, String b) { return b.equals("speaker") && (a.equals("mic") || a.equals("sound")) || b.equals("show") && (a.equals("cam") || a.equals("screen")); }
    private JSONArray board() {
        JSONArray out = new JSONArray(); for (Dev d : on.values()) { JSONArray l = ports(d.id); for (int i = 0; i < l.length(); i++) { JSONObject p = l.optJSONObject(i); String kind = p.optString("kind"); if (!kind.matches("mic|sound|cam|screen")) continue; JSONArray can = new JSONArray(), is = new JSONArray(); for (Dev t : on.values()) { if (t == d) continue; JSONArray q = ports(t.id); for (int x = 0; x < q.length(); x++) { JSONObject y = q.optJSONObject(x); if (!fits(kind, y.optString("kind"))) continue; String text = y.optString("kind").equals("show") ? "Shown on the screen of " + t.name : y.optString("name") + " of " + t.name; Wire w = wires.get(String.join(">", d.id, p.optString("id"), t.id, y.optString("id"))); JSONArray to = new JSONArray().put(t.id).put(y.optString("id")); if (w != null) is.put(Knit.o("to", to, "key", w.key(), "text", text, "on", w.b != null, "say", w.b != null ? "" : "Starting…")); else can.put(Knit.o("to", to, "text", text, "kind", y.optString("kind"))); } }
            out.put(Knit.o("from", new JSONArray().put(d.id).put(p.optString("id")), "kind", kind, "name", p.optString("name"), "main", p.optBoolean("main"), "of", d.name, "now", is, "can", can)); } } return out;
    }
    private void unplug(String key) { Wire w = wires.get(key); if (w != null) w.end(); }
    private Back plug(Dev d, JSONObject v) {
        JSONArray a = v.optJSONArray("from"), b = v.optJSONArray("to"); if (a == null || b == null) return new Back(false, "One of the two is not there any more.", null); JSONObject f = port(a.optString(0), a.optString(1)), t = port(b.optString(0), b.optString(1)); if (a.optString(0).equals("laptop") || b.optString(0).equals("laptop")) return new Back(false, LAPTOP, null); if (f == null || t == null) return new Back(false, "One of the two is not there any more.", null);
        String from = a.optString(0), to = b.optString(0), kind = f.optString("kind"); if (from.equals(to) || !fits(kind, t.optString("kind"))) return new Back(false, "These two do not fit together without the laptop.", null); if (t.optString("kind").equals("show")) return pass(d.id, d.name, to, Knit.o("act", "view", "v", Knit.o("of", from, "port", kind.equals("screen") ? "" : f.optString("id"), "name", f.optString("name") + " of " + called(from))), 45);
        Wire w = new Wire(new String[] {from, f.optString("id")}, new String[] {to, t.optString("id")}, kind, f.optString("name"), (kind.equals("sound") ? "What " + called(from) + " plays" : f.optString("name") + " of " + called(from)) + " is heard on " + called(to)); String key = w.key(); if (wires.putIfAbsent(key, w) != null) return new Back(true, "Connected", null); all(); CompletableFuture<Back> up = new CompletableFuture<>();
        run("knit-stand-wire", () -> { try { w.a = end(from, "lend", Knit.o("from", d.id, "who", called(to), "port", w.from[1], "to", to, "v", Knit.o("port", w.from[1])), 90, "Nobody allowed it on " + called(from) + "."); Line.Frame head = w.a.line.get(); if (head.o == null || head.o.has("no")) throw new No(head.o == null ? "It was interrupted." : head.o.optString("no")); w.b = end(to, "borrow", Knit.o("from", d.id, "who", w.name + " (" + called(from) + ")", "port", w.to[1], "v", Knit.o("port", w.to[1])), 30, "No answer from the other device."); Line x = w.a.line, y = w.b.line; y.put(head.o); up.complete(new Back(true, "Connected", null)); shows("w" + key, w.text, kind, from, null); run("knit-stand-wire-back", () -> { try { while (true) to(x, y.get(), 1 << 20); } finally { w.end(); } });
            while (true) { Line.Frame g = x.get(); if (y.shut()) break; if (g.d != null) { if (y.waiting() < 40000) y.data(g.d, g.d.length); } else if (g.o != null) y.put(g.o); } } catch (No e) { up.complete(new Back(false, e.getMessage(), null)); } catch (IOException e) { /* ended */ } finally { w.end(); wires.remove(key, w); up.complete(new Back(false, "It was interrupted.", null)); hides("w" + key); } });
        try { return up.get(1500, TimeUnit.MILLISECONDS); } catch (Exception e) { return new Back(true, "Allow it on " + called(from), null); }
    }
}

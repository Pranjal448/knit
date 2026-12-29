package io.github.knit;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** One encrypted connection to the laptop. Frames: length (4), kind (1: 0 JSON, 1 data), content. */
final class Line {
    static final class Frame { final JSONObject o; final JSONArray l; final byte[] d; Frame(JSONObject o, JSONArray l, byte[] d) { this.o = o; this.l = l; this.d = d; } }
    static final class Stranger extends IOException { Stranger() { super("This is not the laptop that was paired."); } }
    private final SSLSocket s; private final DataInputStream in; private final OutputStream out; private final LinkedBlockingDeque<byte[]> queue = new LinkedBlockingDeque<>(); private volatile boolean shut; private final java.util.concurrent.atomic.AtomicLong waiting = new java.util.concurrent.atomic.AtomicLong();
    /** The certificate that was seen; asked for only when the laptop is not known yet. */
    byte[] seen; JSONObject first; final boolean far;
    /** @param pin SHA-256 of the laptop's certificate; whoever has another one is refused. null: pairing by six digits, which are made from it. */
    Line(String host, int port, byte[] pin, int patience) throws IOException {
        far = "127.0.0.1".equals(host); Socket raw = new Socket(); try { raw.setTcpNoDelay(true); raw.connect(new InetSocketAddress(host, port), patience); raw.setSoTimeout("127.0.0.1".equals(host) ? 20000 : 8000); SSLContext c = SSLContext.getInstance("TLS"); boolean[] wrong = {false};
            c.init(null, new TrustManager[] {new X509TrustManager() { @Override public void checkClientTrusted(X509Certificate[] a, String b) throws CertificateException { throw new CertificateException(); } @Override public void checkServerTrusted(X509Certificate[] a, String b) throws CertificateException { try { if (a.length > 0) seen = MessageDigest.getInstance("SHA-256").digest(a[0].getEncoded()); if (a.length == 0 || pin != null && !MessageDigest.isEqual(pin, seen)) { wrong[0] = true; throw new CertificateException("wrong laptop"); } } catch (java.security.NoSuchAlgorithmException e) { throw new CertificateException(e); } } @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; } }}, null);
            s = (SSLSocket) c.getSocketFactory().createSocket(raw, host, port, true); try { s.startHandshake(); } catch (IOException e) { if (wrong[0]) throw new Stranger(); throw e; } } catch (IOException | java.security.GeneralSecurityException e) { raw.close(); throw e instanceof IOException ? (IOException) e : new IOException(e); }
        s.setSoTimeout(0); in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 1 << 16)); out = s.getOutputStream(); Thread t = new Thread(this::pour, "knit-out"); t.setDaemon(true); t.start();
    }
    /** The other side: somebody has connected to this device. */
    Line(Socket raw, SSLContext c) throws IOException { far = false; s = (SSLSocket) c.getSocketFactory().createSocket(raw, null, raw.getPort(), true); s.setUseClientMode(false); s.startHandshake(); s.setSoTimeout(0); in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 1 << 16)); out = s.getOutputStream(); Thread t = new Thread(this::pour, "knit-out"); t.setDaemon(true); t.start(); }
    void put(JSONArray l) { byte[] d = l.toString().getBytes(StandardCharsets.UTF_8); add(frame(0, d, 0, d.length)); }
    private void pour() { try { while (!shut) { byte[] d = queue.poll(30, TimeUnit.SECONDS); if (d == null) continue; if (d.length == 0) break; out.write(d); waiting.addAndGet(-d.length); } } catch (IOException | InterruptedException e) { /* the reader notices */ } finally { closeNow(); } }
    private static byte[] frame(int kind, byte[] d, int from, int n) { ByteBuffer b = ByteBuffer.allocate(5 + n); b.putInt(n).put((byte) kind).put(d, from, n); return b.array(); }
    private void add(byte[] f) { if (!shut) { waiting.addAndGet(f.length); queue.add(f); } }
    void put(JSONObject o) { byte[] d = o.toString().getBytes(StandardCharsets.UTF_8); add(frame(0, d, 0, d.length)); }
    void put(Object... list) { byte[] d = new JSONArray(java.util.Arrays.asList(list)).toString().getBytes(StandardCharsets.UTF_8); add(frame(0, d, 0, d.length)); }
    void data(byte[] d, int n) { add(frame(1, d, 0, n)); }
    /** Data that waits when much is on the way, for files. */
    void slowly(byte[] d, int n) throws IOException { while (waiting.get() > 4 << 20) { if (shut) throw new IOException("closed"); try { Thread.sleep(4); } catch (InterruptedException e) { throw new IOException(e); } } if (shut) throw new IOException("closed"); data(d, n); }
    long waiting() { return waiting.get(); }
    boolean shut() { return shut; }
    void patience(int ms) throws IOException { s.setSoTimeout(ms); }
    Frame get() throws IOException {
        int n = in.readInt(), k = in.readUnsignedByte(); if (n < 0 || n > 16 << 20 || k > 1) throw new IOException("nonsense"); byte[] d = new byte[n]; in.readFully(d); if (k == 1) return new Frame(null, null, d); String t = new String(d, StandardCharsets.UTF_8); try { return t.startsWith("[") ? new Frame(null, new JSONArray(t), null) : new Frame(new JSONObject(t), null, null); } catch (JSONException e) { throw new IOException(e); }
    }
    JSONObject answer() throws IOException { while (true) { Frame f = get(); if (f.o != null) return f.o; } }
    /** Closes after what is still waiting has been sent. */
    void close() { if (!shut) queue.add(new byte[0]); }
    /** From anywhere; the goodbye goes over the network, which Android forbids in the main thread. */
    void closeNow() { shut = true; queue.clear(); if (android.os.Looper.myLooper() == android.os.Looper.getMainLooper()) new Thread(this::end, "knit-end").start(); else end(); }
    private void end() { try { s.close(); } catch (IOException | RuntimeException e) { /* gone anyway */ } }
}

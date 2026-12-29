package io.github.knit;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.util.Log;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The connection to the laptop, and through it to all other devices. One for the whole app. */
final class Knit {
    interface Answer { void now(boolean ok, String say); }
    interface Order { void put(Object... o); }
    interface Data { void now(boolean ok, String say, Object d); }
    private static Knit self; static synchronized Knit of(Context c) { if (self == null) self = new Knit(c.getApplicationContext()); return self; }
    final Context c; final SharedPreferences p; final Handler main = new Handler(Looper.getMainLooper()); final ExecutorService work = Executors.newCachedThreadPool(); final List<Runnable> watchers = new CopyOnWriteArrayList<>();
    volatile Line line; volatile JSONArray devices = new JSONArray(), jobs = new JSONArray(); volatile JSONArray live = new JSONArray(), scenes = new JSONArray(); volatile String trouble = "", cover = ""; volatile boolean pause, filming; volatile JSONArray board = new JSONArray(); /** Pages of this app that are in front. */ static volatile int seen; volatile String echo = ""; /** Files that were lifted in one place, to be put down in another. */ JSONObject carry; private final Map<Integer, Data> asks = new ConcurrentHashMap<>(); private int n; private Thread loop; private volatile boolean want; private final Object nap = new Object(); private volatile Way now; /** Who stands in for the laptop; empty while the laptop is there. */ volatile String stand = "";
    private Knit(Context c) {
        if (c instanceof android.app.Application) ((android.app.Application) c).registerActivityLifecycleCallbacks(new android.app.Application.ActivityLifecycleCallbacks() { @Override public void onActivityStarted(android.app.Activity a) { seen++; } @Override public void onActivityStopped(android.app.Activity a) { seen = Math.max(0, seen - 1); } @Override public void onActivityCreated(android.app.Activity a, android.os.Bundle b) { } @Override public void onActivityResumed(android.app.Activity a) { } @Override public void onActivityPaused(android.app.Activity a) { } @Override public void onActivitySaveInstanceState(android.app.Activity a, android.os.Bundle b) { } @Override public void onActivityDestroyed(android.app.Activity a) { } });
        this.c = c; p = c.getSharedPreferences("knit", Context.MODE_PRIVATE); if (!p.contains("id")) p.edit().putString("id", UUID.randomUUID().toString()).apply();
        c.getSystemService(ConnectivityManager.class).registerDefaultNetworkCallback(new ConnectivityManager.NetworkCallback() { private Network old; @Override public void onAvailable(Network n) { if (old != null && !old.equals(n)) { Away.stop(); if (line != null) line.closeNow(); } old = n; hurry(); } });
    }
    String name() { String s = p.getString("name", null); if (s != null) return s; s = android.provider.Settings.Global.getString(c.getContentResolver(), "device_name"); return s == null || s.isEmpty() ? Build.MODEL : s; }
    boolean paired() { return p.contains("key"); }
    boolean on() { return line != null; }
    boolean tablet() { return c.getResources().getConfiguration().smallestScreenWidthDp >= 600; }
    String laptop() { return p.getString("laptop", "Laptop"); }
    void changed() { Docs.tell(this); main.post(() -> { for (Runnable r : watchers) r.run(); Keep.fresh(); }); }
    void say(String s) { main.post(() -> android.widget.Toast.makeText(c, s, android.widget.Toast.LENGTH_LONG).show()); }

    // pairing
    static final class Code { List<String> hosts = new ArrayList<>(); int port; byte[] pin; String token, name, away; }
    /** What the QR code on the laptop says; null if it is another code. */
    static Code read(String s) {
        try { Uri u = Uri.parse(s); if (!"knit".equals(u.getScheme()) || !"pair".equals(u.getHost())) return null; Code k = new Code(); for (String h : u.getQueryParameter("a").split(",")) if (h.matches("[0-9a-zA-Z.:-]{3,60}")) k.hosts.add(h); k.port = Integer.parseInt(u.getQueryParameter("p")); k.pin = Base64.decode(u.getQueryParameter("f"), Base64.URL_SAFE); k.token = u.getQueryParameter("t"); k.name = u.getQueryParameter("n"); k.away = Away.good(u.getQueryParameter("w")) ? u.getQueryParameter("w") : ""; return k.pin.length == 32 && k.token != null && !k.hosts.isEmpty() ? k : null; } catch (RuntimeException e) { return null; }
    }
    void pair(Code k, Answer a) {
        work.execute(() -> { String why = "The laptop was not found. Are both in the same Wi-Fi?"; List<String> ways = new ArrayList<>(k.hosts); if (!k.away.isEmpty()) ways.add(k.away); for (String h : ways) try { Line l = h.equals(k.away) ? Away.line(c, h, k.pin) : new Line(h, k.port, k.pin, 4000); l.put(hello().put("pair", k.token)); l.patience(8000); JSONObject r = l.answer(); l.closeNow(); if (!r.optBoolean("ok")) { why = r.optString("say"); break; }
                p.edit().putString("key", r.getString("key")).putString("pin", Base64.encodeToString(k.pin, Base64.NO_WRAP)).putString("hosts", String.join(",", k.hosts)).putString("away", k.away).putInt("port", k.port).putString("laptop", r.optString("name", k.name)).commit(); main.post(() -> { a.now(true, ""); }); start(); return; } catch (Line.Stranger e) { why = e.getMessage(); } catch (IOException | JSONException e) { Log.i("Knit", h + ": " + e); }
            String w = why; main.post(() -> a.now(false, w)); });
    }
    /** A laptop that shows itself because "Add a device" is open there. */
    static final class Near { String name, host; int port; }
    List<Near> around() {
        List<Near> out = new ArrayList<>(); Set<String> had = new LinkedHashSet<>(); int port = p.getInt("port", 47810); try (DatagramSocket s = new DatagramSocket()) { s.setBroadcast(true); s.setSoTimeout(500); byte[] q = "knit*".getBytes(StandardCharsets.US_ASCII); Set<InetAddress> to = new LinkedHashSet<>(); to.add(InetAddress.getByName("255.255.255.255")); for (java.net.NetworkInterface i : java.util.Collections.list(java.net.NetworkInterface.getNetworkInterfaces())) if (i.isUp() && !i.isLoopback()) for (java.net.InterfaceAddress a : i.getInterfaceAddresses()) if (a.getBroadcast() != null) to.add(a.getBroadcast()); for (InetAddress a : to) try { s.send(new DatagramPacket(q, q.length, a, port + 1)); } catch (IOException e) { /* that way is closed */ }
            long end = System.currentTimeMillis() + 1200; while (System.currentTimeMillis() < end) try { DatagramPacket a = new DatagramPacket(new byte[128], 128); s.receive(a); byte[] d = a.getData(); int n = a.getLength(); if (n < 8 || !new String(d, 0, 5, StandardCharsets.US_ASCII).equals("knit*")) continue; Near x = new Near(); x.host = a.getAddress().getHostAddress(); x.port = (d[5] & 255) << 8 | d[6] & 255; x.name = new String(d, 7, n - 7, StandardCharsets.UTF_8); if (had.add(x.host)) out.add(x); } catch (java.net.SocketTimeoutException e) { /* nobody more */ } } catch (IOException e) { Log.i("Knit", "around: " + e); } return out;
    }
    interface Same { void show(String digits, String laptop, java.util.function.Consumer<Boolean> yes); }
    /** Pairing without a code: both show six digits that only agree if nobody sits between them. */
    void near(String host, int port, Same ui, Answer a) {
        work.execute(() -> { Line l = null; String why = "The laptop was not found at this address."; try { byte[] mine = new byte[32]; new java.security.SecureRandom().nextBytes(mine); l = new Line(host, port, null, 5000); l.put(hello().put("near", hex(sha(mine)))); l.patience(15000); JSONObject r = l.answer(); if (!r.optBoolean("ok")) throw new IOException(r.optString("say")); byte[] other = unhex(r.getString("nonce")), pin = l.seen; if (other.length != 32) throw new IOException("That did not fit together."); String name = r.optString("name", "Laptop"); l.put(o("nonce", hex(mine)));
                java.security.MessageDigest m = java.security.MessageDigest.getInstance("SHA-256"); m.update("knit".getBytes(StandardCharsets.US_ASCII)); m.update(pin); m.update(mine); m.update(other); m.update(p.getString("id", "").getBytes(StandardCharsets.UTF_8)); long v = 0; byte[] h = m.digest(); for (int i = 0; i < 8; i++) v = v << 8 | h[i] & 255; String digits = String.format(java.util.Locale.ROOT, "%06d", Long.remainderUnsigned(v, 1000000)); Line q = l; main.post(() -> ui.show(digits, name, yes -> { if (yes) q.put(o("yes", true)); else q.closeNow(); }));
                l.patience(150000); r = l.answer(); if (!r.optBoolean("ok")) throw new IOException(r.optString("say")); Set<String> all = new LinkedHashSet<>(); all.add(host); JSONArray hs = r.optJSONArray("hosts"); for (int i = 0; hs != null && i < hs.length(); i++) all.add(hs.getString(i)); p.edit().putString("key", r.getString("key")).putString("pin", Base64.encodeToString(pin, Base64.NO_WRAP)).putString("hosts", String.join(",", all)).putInt("port", port).putString("laptop", name).commit(); main.post(() -> a.now(true, "")); start(); return; } catch (IOException e) { if (e.getMessage() != null && e.getMessage().contains(" ") && !(e instanceof java.net.SocketException) && !(e instanceof java.net.SocketTimeoutException) && !(e instanceof java.net.UnknownHostException)) why = e.getMessage(); Log.i("Knit", "near: " + e); } catch (JSONException | java.security.GeneralSecurityException | RuntimeException e) { Log.w("Knit", "near", e); } finally { if (l != null) l.closeNow(); } String w = why; main.post(() -> a.now(false, w)); });
    }
    static byte[] sha(byte[] d) { try { return java.security.MessageDigest.getInstance("SHA-256").digest(d); } catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); } }
    static String hex(byte[] b) { StringBuilder s = new StringBuilder(); for (byte x : b) s.append(String.format("%02x", x)); return s.toString(); }
    static byte[] unhex(String s) { byte[] b = new byte[s.length() / 2]; for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16); return b; }
    /** Wakes the laptop, if its network card listens while it sleeps. */
    void wake(Answer a) {
        String l = p.getString("macs", ""); if (l.isEmpty()) { a.now(false, "The laptop's network card is not known yet. Connect once."); return; }
        work.execute(() -> { boolean ok = false; try (DatagramSocket s = new DatagramSocket()) { s.setBroadcast(true); for (String mac : l.split(",")) { byte[] m = unhex(mac.replace(":", "")); if (m.length != 6) continue; java.nio.ByteBuffer b = java.nio.ByteBuffer.allocate(102); for (int i = 0; i < 6; i++) b.put((byte) 255); for (int i = 0; i < 16; i++) b.put(m); for (int n = 0; n < 3; n++) { s.send(new DatagramPacket(b.array(), 102, InetAddress.getByName("255.255.255.255"), 9)); ok = true; } } } catch (IOException | RuntimeException e) { Log.w("Knit", "wake", e); } boolean y = ok; main.post(() -> a.now(y, y ? "The call is out. If the laptop allows waking by network, it is back in a moment." : "The call could not be sent.")); });
    }
    void leave() { stop(); p.edit().remove("kin").remove("key").remove("pin").remove("hosts").remove("away").apply(); devices = new JSONArray(); changed(); }
    private JSONObject hello() throws JSONException { return new JSONObject().put("id", p.getString("id", "")).put("name", name()).put("what", tablet() ? "tablet" : "phone").put("can", 2); }

    // the connection that stays
    synchronized void start() { want = true; if (paired() && loop == null) { loop = new Thread(this::live, "knit-main"); loop.setDaemon(true); loop.start(); } hurry(); }
    synchronized void stop() { want = false; Stand.close(); if (line != null) line.closeNow(); hurry(); }
    /** Starts the search anew. */
    void drop() { Line l = line; if (l != null) l.closeNow(); hurry(); }
    void introduce() { work.execute(() -> { Line l = line; JSONObject a = Stand.about(this); if (l != null && a != null && stand.isEmpty()) l.put(a); }); }
    void hurry() { synchronized (nap) { nap.notifyAll(); } }
    private void live() {
        int wait = 1; while (want && paired()) { Line l = null; try { l = reach(6000); Way w = now; boolean lap = w == null || w.id.isEmpty(); JSONObject h = hello().put("key", lap ? p.getString("key", "") : w.key).put("ch", "main"); l.put(h); l.patience(20000); JSONObject r = l.answer(); if (!r.optBoolean("ok")) { trouble = r.optString("say"); if (lap && r.optBoolean("forgotten")) { p.edit().remove("key").apply(); say(trouble); break; } throw new IOException(trouble); } stand = lap ? "" : w.id; line = l; wait = 1; trouble = ""; if (!w0(w)) Stand.close(); if (lap) { p.edit().putString("laptop", r.optString("name", laptop())).apply(); if (r.has("me")) p.edit().putString("self", r.optString("me")).apply(); far(r.optString("away")); JSONObject a = Stand.about(this); if (a != null) l.put(a); } else watch(l); state(); changed(); while (true) take(l.get()); } catch (IOException | JSONException e) { if (line == null) trouble = e instanceof Line.Stranger ? e.getMessage() : "Looking for " + laptop() + "…"; Log.i("Knit", "main: " + e); }
            line = null; stand = ""; now = null; if (l != null) l.closeNow(); for (Map.Entry<Integer, Data> x : asks.entrySet()) { asks.remove(x.getKey()); main.post(() -> x.getValue().now(false, "The connection was lost.", null)); } changed(); if (!want) break; synchronized (nap) { try { nap.wait(wait * 1000L); } catch (InterruptedException e) { break; } } wait = Math.min(20, wait * 2); }
        synchronized (this) { loop = null; } changed(); if (want && paired()) start();
    }
    private byte[] pin() { return Base64.decode(p.getString("pin", ""), Base64.NO_WRAP); }
    /** Where the laptop was before, else a question to the whole network. */
    /** The laptop says how it is found from elsewhere; nothing, if that is switched off there. */
    /** Connected over the internet. */
    boolean away() { Line l = line; return l != null && l.far; }
    private void far(String v) { String x = Away.good(v) ? v : ""; if (!x.equals(p.getString("away", ""))) p.edit().putString("away", x).apply(); }
    /** One place where the laptop, or a device that stands in for it, may be. */
    private final class Way { final String id, host, key; final int port, after; final byte[] pin; Way(String id, String host, int port, byte[] pin, String key, int after) { this.id = id; this.host = host; this.port = port; this.pin = pin; this.key = key; this.after = after; }
        Line line(int patience) throws IOException { if (host.equals("open")) { Stand.open(Knit.this); throw new IOException("open now"); } if (host.isEmpty()) { String f = seek(port, pin); if (f == null) throw new IOException("nobody answers"); Way x = new Way(id, f, port, pin, key, 0); Line l = x.line(patience); found = x; return l; } if (id.equals(me()) && key.isEmpty()) { Way x = new Way(id, host, port, Stand.pin(), Stand.open(Knit.this).key(), 0); Line l = x.line(patience); found = x; return l; } Line l = Away.good(host) ? Away.line(c, host, pin) : new Line(host, port, pin, patience); found = this; return l; } Way found = this; }
    /** The others that the laptop has introduced: {id, name, what, key, pin, port, hosts, away}. */
    JSONArray kin() { try { return new JSONArray(p.getString("kin", "[]")); } catch (JSONException e) { return new JSONArray(); } }
    JSONObject kin(String id) { JSONArray a = kin(); for (int i = 0; i < a.length(); i++) if (id.equals(a.optJSONObject(i).optString("id"))) return a.optJSONObject(i); return null; }
    private boolean w0(Way w) { return w != null && w.id.equals(me()); }
    private List<Way> laptops() { List<Way> l = new ArrayList<>(); int port = p.getInt("port", 47810); Set<String> all = new LinkedHashSet<>(); String last = p.getString("last", null), away = p.getString("away", ""); if (last != null && !Away.good(last)) all.add(last); for (String h : p.getString("hosts", "").split(",")) if (!h.isEmpty()) all.add(h); for (String h : all) l.add(new Way("", h, port, pin(), "", 0)); l.add(new Way("", "", port, pin(), "", l.isEmpty() ? 0 : 1500)); if (!away.isEmpty()) l.add(new Way("", away, port, pin(), "", 1200)); return l; }
    /** Only those whose name comes first stand in for me, so that all choose the same one. */
    private List<Way> stands() { List<Way> l = new ArrayList<>(); if (!p.getBoolean("stand", true)) return l; JSONArray a = kin(); for (int i = 0; i < a.length(); i++) { JSONObject x = a.optJSONObject(i); String id = x.optString("id"), away = x.optString("away"), key = x.optString("key"); byte[] pin; try { pin = Base64.decode(x.optString("pin"), Base64.NO_WRAP); } catch (RuntimeException e) { continue; } if (id.compareTo(me()) >= 0 || pin.length != 32) continue; int port = x.optInt("port", Stand.PORT); JSONArray h = x.optJSONArray("hosts"); for (int n = 0; h != null && n < h.length() && n < 6; n++) for (int after : new int[] {3000, 5000, 7000}) l.add(new Way(id, h.optString(n), port, pin, key, after)); l.add(new Way(id, "", port, pin, key, 4500)); if (Away.good(away)) l.add(new Way(id, away, port, pin, key, 5000)); } return l; }
    /** All known ways at once; the first that answers is taken. The laptop is asked first, at home before the internet; if it stays silent, somebody stands in for it. */
    private Line reach(int patience) throws IOException {
        Way w = now; if (w != null) return w.line(patience); List<Way> all = laptops(); if (p.getBoolean("stand", true) && kin().length() > 0) { all.addAll(stands()); all.add(new Way(me(), "open", 0, null, "", 1800)); all.add(new Way(me(), "127.0.0.1", Stand.PORT, null, "", 8500)); }
        Object[] r = race(all); now = (Way) r[0]; if (now.id.isEmpty()) p.edit().putString("last", now.host).apply(); return (Line) r[1];
    }
    private Object[] race(List<Way> all) throws IOException {
        IOException why = new IOException("no address"); java.util.concurrent.LinkedBlockingQueue<Object> came = new java.util.concurrent.LinkedBlockingQueue<>(); boolean[] over = {false}; for (Way h : all) work.execute(() -> { Object r; try { synchronized (over) { long end = System.nanoTime() + h.after * 1000000L; while (!over[0]) { long t = (end - System.nanoTime()) / 1000000; if (t <= 0) break; over.wait(t); } if (over[0]) return; } Line l = h.line(2500); synchronized (over) { if (over[0]) { l.closeNow(); return; } over[0] = true; over.notifyAll(); } r = new Object[] {h.found, l}; } catch (IOException | RuntimeException e) { r = e; } catch (InterruptedException e) { return; } came.add(r); });
        for (int i = 0; i < all.size(); i++) { Object r; try { r = came.poll(30, java.util.concurrent.TimeUnit.SECONDS); } catch (InterruptedException e) { synchronized (over) { over[0] = true; over.notifyAll(); } throw new IOException(e); } if (r == null) { synchronized (over) { if (over[0]) continue; over[0] = true; over.notifyAll(); } break; } if (r instanceof Object[]) return (Object[]) r; if (r instanceof IOException && !(why instanceof Line.Stranger)) why = (IOException) r; } throw why;
    }
    /** While somebody stands in, the laptop is looked for now and then; as soon as nothing is under way, it takes over again. */
    private void watch(Line l) {
        Thread t = new Thread(() -> { int s = 10; while (line == l || line == null && !l.shut()) { synchronized (nap) { try { nap.wait(s * 1000L); } catch (InterruptedException e) { return; } } if (l.shut()) return; s = 20; Stand me = Stand.now; if (Streams.any() || Cast.on != null || ViewActivity.open > 0 || !Lend.on.isEmpty() || me != null && me.busy()) continue; List<Way> all = laptops(); for (Way w : stands()) if (!w.id.equals(stand) && stand.compareTo(w.id) > 0) all.add(w); try { Object[] r = race(all); ((Line) r[1]).closeNow(); if (line == l) { l.closeNow(); return; } } catch (IOException e) { /* still away */ } } }, "knit-watch"); t.setDaemon(true); t.start();
    }
    private String seek(int port, byte[] pin) {
        byte[] me = Stand.name16(pin), q = ("knit?" + new String(me, StandardCharsets.US_ASCII)).getBytes(StandardCharsets.US_ASCII); android.net.wifi.WifiManager.MulticastLock lock = c.getSystemService(android.net.wifi.WifiManager.class).createMulticastLock("knit"); try (DatagramSocket s = new DatagramSocket()) { lock.acquire(); s.setBroadcast(true); s.setSoTimeout(700); for (int i = 0; i < 2; i++) { s.send(new DatagramPacket(q, q.length, InetAddress.getByName("255.255.255.255"), port + 1)); DatagramPacket a = new DatagramPacket(new byte[64], 64); try { s.receive(a); if (new String(a.getData(), 0, a.getLength(), StandardCharsets.ISO_8859_1).startsWith("knit!" + new String(me, StandardCharsets.US_ASCII))) return a.getAddress().getHostAddress(); } catch (java.net.SocketTimeoutException e) { /* once more */ } } } catch (IOException e) { Log.i("Knit", "seek: " + e); } finally { if (lock.isHeld()) lock.release(); } return null;
    }
    /** Another connection for something that streams. The first answer has been read; throws what the laptop said against it. */
    Line open(JSONObject h, int patience) throws IOException { try { Line l = reach(5000); Way w = now; JSONObject me = hello().put("key", w == null || w.id.isEmpty() ? p.getString("key", "") : w.key); java.util.Iterator<String> k = h.keys(); while (k.hasNext()) { String x = k.next(); me.put(x, h.get(x)); } l.put(me); l.patience(patience); if (h.has("sid")) return l; JSONObject r = l.answer(); if (!r.optBoolean("ok")) { l.closeNow(); throw new IOException(r.optString("say")); } l.first = r; l.patience(0); return l; } catch (JSONException e) { throw new IOException(e); } }
    static JSONObject o(Object... kv) { JSONObject o = new JSONObject(); try { for (int i = 0; i < kv.length; i += 2) o.put((String) kv[i], kv[i + 1]); } catch (JSONException e) { throw new IllegalArgumentException(e); } return o; }
    /** An order to another device. */
    void ask(String to, String act, Object v, Answer a) { get(to, act, v, a == null ? null : (ok, s, d) -> a.now(ok, s)); }
    /** An order that brings something back: a list, a page, a text. */
    void get(String to, String act, Object v, Data a) { Line l = line; if (l == null) { if (a != null) a.now(false, "Not connected right now.", null); return; } JSONObject m = o("t", "do", "to", to, "act", act); try { if (v != null) m.put("v", v); if (a != null) { int k; synchronized (this) { k = ++n; } asks.put(k, a); m.put("n", k); } } catch (JSONException e) { return; } l.put(m); }
    void ask(String to, String act, Object v) { ask(to, act, v, (ok, s) -> { if (!s.isEmpty()) say(s); }); }
    void hands(Object... order) { Line l = line; if (l != null) l.put(o("t", "do", "to", "laptop", "act", "hands", "v", new JSONArray().put(new JSONArray(java.util.Arrays.asList(order))))); }
    JSONObject device(String id) { JSONArray d = devices; for (int i = 0; i < d.length(); i++) if (id.equals(d.optJSONObject(i).optString("id"))) return d.optJSONObject(i); return null; }
    String me() { return p.getString("id", ""); }
    /** How the others call this device on the board. */
    String id() { return p.getString("self", me()); }
    private volatile java.util.function.LongConsumer pong; private volatile long pinged;
    void ping(java.util.function.LongConsumer c) { Line l = line; if (l != null) { pong = c; pinged = System.nanoTime(); l.put(o("t", "ping")); } }
    void state() { Line l = line; if (l != null) l.put(o("t", "state", "v", Phone.state(c))); }
    private void macs() { JSONObject d = device("laptop"), s = d == null ? null : d.optJSONObject("state"); JSONArray n = s == null ? null : s.optJSONArray("net"); if (n == null) return; List<String> l = new ArrayList<>(); for (int i = 0; i < n.length(); i++) l.add(n.optJSONObject(i).optString("mac")); String x = String.join(",", l); if (!x.equals(p.getString("macs", ""))) p.edit().putString("macs", x).apply(); }
    private void take(Line.Frame f) throws JSONException {
        JSONObject m = f.o; if (m == null) return; switch (m.optString("t")) { case "away": far(m.optString("v")); break; case "kin": if (stand.isEmpty() && m.optJSONArray("v") != null) p.edit().putString("kin", m.optJSONArray("v").toString()).apply(); break; case "pong": { java.util.function.LongConsumer c = pong; if (c != null) c.accept((System.nanoTime() - pinged) / 1000000); break; } case "ping": { Line l = line; if (l != null) l.put(o("t", "pong", "v", m.opt("v"))); break; } case "mouse": { JSONArray v = m.optJSONArray("v"); if (v != null) main.post(() -> { Hands h = Hands.on(); if (h != null) h.pointer(v); }); break; } case "board": board = m.optJSONArray("v") == null ? new JSONArray() : m.optJSONArray("v"); changed(); break; case "all": cover = m.optString("cover"); pause = m.optBoolean("pause"); filming = m.optBoolean("filming"); scenes = m.optJSONArray("scenes") == null ? new JSONArray() : m.optJSONArray("scenes"); live = m.optJSONArray("live") == null ? new JSONArray() : m.optJSONArray("live"); devices = m.getJSONArray("devices"); jobs = m.optJSONArray("jobs") == null ? new JSONArray() : m.getJSONArray("jobs"); macs(); state(); changed(); break; case "done": { Data a = asks.remove(m.optInt("n")); if (a != null) main.post(() -> a.now(m.optBoolean("ok"), m.optString("say"), m.opt("d"))); break; }
            case "do": { int k = m.optInt("n"); main.post(() -> Phone.act(this, m, (ok, s, d) -> { Line l = line; if (l == null || k == 0) return; JSONObject x = o("t", "done", "n", k, "ok", ok, "say", s); if (d != null) try { x.put("d", d); } catch (JSONException e) { return; } l.put(x); })); break; } default: }
    }
}

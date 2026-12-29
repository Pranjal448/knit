package io.github.knit;

import android.annotation.SuppressLint;
import android.content.AttributionSource;
import android.content.Context;
import android.content.ContextWrapper;
import android.graphics.Rect;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.Surface;
import java.io.FileOutputStream;
import java.io.IOException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONException;

/**
 * Not a part of the running app: the laptop starts this once over Android's own "Wireless debugging" (or a cable), after the owner switched that on and typed a code.
 * It runs with the rights of that developer option until the phone is restarted, hands itself to the app of Knit and obeys only that: show the screen, touch, type, hear.
 */
@SuppressLint({"PrivateApi", "DiscouragedPrivateApi", "BlockedPrivateApi", "SoonBlockedPrivateApi"}) public final class Helper extends Binder {
    static final int SHOW = 1, HIDE = 2, ORDER = 3, SOUND = 4, END = 5, AGAIN = 6; static final String NAME = "io.github.knit.Helper"; private static final String P = "io.github.knit";
    private final Context c; private final int owner; private final Handler h; private Object display; private volatile Thread sound;

    public static void main(String[] a) {
        try { out(); Looper.prepareMainLooper(); Class<?> t = Class.forName("android.app.ActivityThread"); Object x = t.getMethod("systemMain").invoke(null); Context c = new Shell((Context) t.getMethod("getSystemContext").invoke(x)); new Helper(c).offer(); Looper.loop(); } catch (Throwable e) { System.err.println("Knit helper: " + e + (e.getCause() == null ? "" : " / " + e.getCause())); System.exit(1); }
    }
    /** Out of the group of the debugging service, so that it goes on when that is switched off again. */
    private static void out() { for (String f : new String[] {"/sys/fs/cgroup/cgroup.procs", "/acct/cgroup.procs", "/dev/cg2_bpf/cgroup.procs"}) try (FileOutputStream o = new FileOutputStream(f)) { o.write(String.valueOf(android.os.Process.myPid()).getBytes()); } catch (IOException e) { /* not on this version */ } }
    /** Android wants to know in whose name this asks: that of the shell, which it is. */
    private static final class Shell extends ContextWrapper {
        Shell(Context c) { super(c); } @Override public String getPackageName() { return "com.android.shell"; } @Override public String getOpPackageName() { return "com.android.shell"; } @Override public Context getApplicationContext() { return this; } @Override public Context createPackageContext(String n, int f) { return this; }
        @SuppressLint("NewApi") @Override public AttributionSource getAttributionSource() { return new AttributionSource.Builder(android.os.Process.myUid()).setPackageName("com.android.shell").build(); }
    }
    private Helper(Context c) throws Exception { this.c = c; owner = c.getPackageManager().getApplicationInfo(P, 0).uid; HandlerThread t = new HandlerThread("hands", android.os.Process.THREAD_PRIORITY_URGENT_DISPLAY); t.start(); h = new Handler(t.getLooper()); }

    // to the app and back
    private Object am() throws Exception { return Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null); }
    /** Gives itself to the app. The app must be the one that was there at the start: Android lets no other take its name. */
    private void offer() throws Exception {
        Object am = am(); IBinder me = new Binder(); Object holder = null; Bundle b = new Bundle(); b.putBinder("helper", this); b.putInt("version", BuildConfigs.version(c)); b.putInt("pid", android.os.Process.myPid());
        for (Method m : am.getClass().getMethods()) if (m.getName().equals("getContentProviderExternal")) holder = m.getParameterCount() == 4 ? m.invoke(am, P + ".reach", 0, me, "knit") : m.invoke(am, P + ".reach", 0, me);
        if (holder == null) throw new IOException("the app does not answer"); Object pr = holder.getClass().getField("provider").get(holder); if (pr == null) throw new IOException("no provider"); Bundle r = null;
        try { Method m = null; for (Method x : pr.getClass().getMethods()) if (x.getName().equals("call") && (m == null || x.getParameterCount() > m.getParameterCount())) m = x; if (m != null) { Class<?>[] t = m.getParameterTypes(); int n = t.length; Object[] v = n == 5 && t[0] != String.class ? new Object[] {new Shell(c).getAttributionSource(), P + ".reach", "hello", null, b} : n == 6 ? new Object[] {"com.android.shell", null, P + ".reach", "hello", null, b} : n == 5 ? new Object[] {"com.android.shell", P + ".reach", "hello", null, b} : new Object[] {"com.android.shell", "hello", null, b}; r = (Bundle) m.invoke(pr, v); } }
        finally { for (Method m : am.getClass().getMethods()) if (m.getName().equals("removeContentProviderExternal")) try { m.invoke(am, P + ".reach", me); } catch (Exception e) { /* it lets go by itself */ } }
        if (r == null || r.getBinder("app") == null) throw new IOException("the app did not want it"); r.getBinder("app").linkToDeath(() -> h.post(this::lost), 0);
    }
    /** The app has ended or was renewed. It gets this back when it runs again; if it was stopped by hand or taken off, this ends too. */
    private void lost() {
        hide(); sound = null; SystemClock.sleep(1500); for (int i = 0; ; i++) try { android.content.pm.ApplicationInfo a = c.getPackageManager().getApplicationInfo(P, 0); if (a.uid != owner || (a.flags & android.content.pm.ApplicationInfo.FLAG_STOPPED) != 0) break; offer(); return; } catch (android.content.pm.PackageManager.NameNotFoundException e) { if (i > 20) break; SystemClock.sleep(1000); } catch (Exception e) { if (i > 20) break; SystemClock.sleep(3000); }
        System.exit(0);
    }
    @Override protected boolean onTransact(int code, Parcel d, Parcel r, int f) {
        if (code < 1 || code > AGAIN) return false; if (Binder.getCallingUid() != owner) throw new SecurityException("not Knit"); long id = Binder.clearCallingIdentity();
        try { switch (code) {
            case SHOW: { Surface s = d.readInt() == 0 ? null : Surface.CREATOR.createFromParcel(d); int w = d.readInt(), y = d.readInt(); String no; synchronized (this) { no = s == null ? "no picture" : show(s, w, y); } answer(r, no == null, no); return true; }
            case HIDE: synchronized (this) { hide(); } answer(r, true, null); return true;
            case ORDER: { String s = d.readString(); int w = d.readInt(), y = d.readInt(); boolean[] ok = {true}; Object done = new Object(); boolean[] over = {false}; h.post(() -> { try { ok[0] = order(new JSONArray(s), w, y); } catch (JSONException | RuntimeException e) { ok[0] = false; System.err.println("Knit: " + e); } synchronized (done) { over[0] = true; done.notify(); } }); if (d.readInt() == 1) synchronized (done) { for (int i = 0; i < 20 && !over[0]; i++) try { done.wait(100); } catch (InterruptedException e) { break; } } answer(r, ok[0], null); return true; }
            case SOUND: { ParcelFileDescriptor p = d.readInt() == 0 ? null : ParcelFileDescriptor.CREATOR.createFromParcel(d); sound = null; if (p != null) { Thread[] t = {null}; t[0] = sound = new Thread(() -> hear(p, t), "ear"); t[0].start(); } answer(r, true, null); return true; }
            case AGAIN: answer(r, true, null); again(); return true;
            default: answer(r, true, null); hide(); new Handler(Looper.getMainLooper()).postDelayed(() -> System.exit(0), 100); return true; } } finally { Binder.restoreCallingIdentity(id); }
    }
    private static void answer(Parcel r, boolean ok, String no) { if (r != null) { r.writeInt(ok ? 1 : 0); r.writeString(no); } }
    /** After an update of the app the new one starts in place of this. */
    private void again() { h.post(() -> { try { String apk = c.getPackageManager().getApplicationInfo(P, 0).sourceDir; ProcessBuilder b = new ProcessBuilder("/system/bin/sh", "-c", "sleep 1; exec app_process /system/bin --nice-name=knit_helper " + NAME + " >/dev/null 2>&1"); b.environment().put("CLASSPATH", apk); b.start(); } catch (Exception e) { return; } SystemClock.sleep(200); System.exit(0); }); }

    // the picture: a second display that shows what the first one shows
    private String show(Surface s, int w, int y) {
        hide(); Throwable why; try { Method m = android.hardware.display.DisplayManager.class.getMethod("createVirtualDisplay", String.class, int.class, int.class, int.class, Surface.class); display = m.invoke(null, "Knit", w, y, 0, s); if (display != null) return null; why = new IOException("nothing came"); } catch (Throwable e) { why = e.getCause() == null ? e : e.getCause(); }
        try { Class<?> q = Class.forName("android.view.SurfaceControl"); IBinder t = (IBinder) q.getMethod("createDisplay", String.class, boolean.class).invoke(null, "Knit", Build.VERSION.SDK_INT < 30 || Build.VERSION.SDK_INT == 30 && !"S".equals(Build.VERSION.CODENAME)); android.graphics.Point z = new android.graphics.Point(); real(z); q.getMethod("openTransaction").invoke(null); try { q.getMethod("setDisplaySurface", IBinder.class, Surface.class).invoke(null, t, s); q.getMethod("setDisplayProjection", IBinder.class, int.class, Rect.class, Rect.class).invoke(null, t, 0, new Rect(0, 0, z.x, z.y), new Rect(0, 0, w, y)); q.getMethod("setDisplayLayerStack", IBinder.class, int.class).invoke(null, t, 0); } finally { q.getMethod("closeTransaction").invoke(null); } display = t; return null; } catch (Throwable e) { return why + " / " + (e.getCause() == null ? e : e.getCause()); }
    }
    private void real(android.graphics.Point z) { c.getSystemService(android.hardware.display.DisplayManager.class).getDisplay(0).getRealSize(z); }
    private void hide() { Object x = display; display = null; if (x == null) return; try { if (x instanceof IBinder) Class.forName("android.view.SurfaceControl").getMethod("destroyDisplay", IBinder.class).invoke(null, x); else ((android.hardware.display.VirtualDisplay) x).release(); } catch (Exception e) { System.err.println("Knit: " + e); } }

    // fingers and keys, as if they came from the glass itself
    private static final class Finger { final int id; float x, y; Finger(int id) { this.id = id; } }
    private final List<Finger> down = new ArrayList<>(); private long since; private Object im; private Method put; private float lx = .5f, ly = .5f; private final Pinch pinch = new Pinch();
    private boolean send(InputEvent e) { try { if (put == null) { Class<?> k; try { k = Class.forName("android.hardware.input.InputManagerGlobal"); im = k.getMethod("getInstance").invoke(null); } catch (ClassNotFoundException x) { k = android.hardware.input.InputManager.class; im = k.getMethod("getInstance").invoke(null); } put = im.getClass().getMethod("injectInputEvent", InputEvent.class, int.class); } return (boolean) put.invoke(im, e, 0); } catch (Exception x) { System.err.println("Knit: " + x + " " + x.getCause()); return false; } }
    private boolean fingers(int action, int index) {
        int n = down.size(); MotionEvent.PointerProperties[] p = new MotionEvent.PointerProperties[n]; MotionEvent.PointerCoords[] q = new MotionEvent.PointerCoords[n]; for (int i = 0; i < n; i++) { Finger f = down.get(i); p[i] = new MotionEvent.PointerProperties(); p[i].id = f.id; p[i].toolType = MotionEvent.TOOL_TYPE_FINGER; q[i] = new MotionEvent.PointerCoords(); q[i].x = f.x; q[i].y = f.y; q[i].pressure = 1; q[i].size = 1; }
        if (n > 1 && action != MotionEvent.ACTION_MOVE) action = (action == MotionEvent.ACTION_DOWN ? MotionEvent.ACTION_POINTER_DOWN : MotionEvent.ACTION_POINTER_UP) | index << MotionEvent.ACTION_POINTER_INDEX_SHIFT; MotionEvent e = MotionEvent.obtain(since, SystemClock.uptimeMillis(), action, n, p, q, 0, 0, 1, 1, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0); boolean ok = send(e); e.recycle(); return ok;
    }
    private boolean key(int code) { long t = SystemClock.uptimeMillis(); return send(new KeyEvent(t, t, KeyEvent.ACTION_DOWN, code, 0, 0, KeyCharacterMap.VIRTUAL_KEYBOARD, 0, 0, InputDevice.SOURCE_KEYBOARD)) & send(new KeyEvent(t, t, KeyEvent.ACTION_UP, code, 0, 0, KeyCharacterMap.VIRTUAL_KEYBOARD, 0, 0, InputDevice.SOURCE_KEYBOARD)); }
    private boolean order(JSONArray m, int w, int y) throws JSONException {
        switch (m.getString(0)) {
            case "t": { int id = Math.floorMod(m.getInt(1), 32), at = -1; for (int i = 0; i < down.size(); i++) if (down.get(i).id == id) at = i; String how = m.getString(2);
                if (how.equals("u")) { if (at < 0) return true; boolean ok = fingers(MotionEvent.ACTION_UP, at); down.remove(at); return ok; } float a = place(m.getDouble(3), w), b = place(m.getDouble(4), y); lx = (float) m.getDouble(3); ly = (float) m.getDouble(4);
                if (how.equals("d")) { if (at >= 0) { fingers(MotionEvent.ACTION_UP, at); down.remove(at); } if (down.size() > 9) return false; Finger f = new Finger(id); f.x = a; f.y = b; if (down.isEmpty()) since = SystemClock.uptimeMillis(); down.add(f); return fingers(MotionEvent.ACTION_DOWN, down.size() - 1); } if (at < 0) return true; down.get(at).x = a; down.get(at).y = b; return fingers(MotionEvent.ACTION_MOVE, 0); }
            case "free": while (!down.isEmpty()) { fingers(MotionEvent.ACTION_UP, down.size() - 1); down.remove(down.size() - 1); } return true;
            case "zoom": pinch.by((float) m.getDouble(1), (float) m.optDouble(2, .5), (float) m.optDouble(3, .5), h, o -> { try { order(new JSONArray(java.util.Arrays.asList(o)), w, y); } catch (JSONException e) { /* cannot be */ } }); return true;
            case "s": { float dx = (float) m.getDouble(1), dy = (float) m.getDouble(2); if (dx == 0 && dy == 0) return true; MotionEvent.PointerProperties p = new MotionEvent.PointerProperties(); p.id = 0; p.toolType = MotionEvent.TOOL_TYPE_MOUSE; MotionEvent.PointerCoords q = new MotionEvent.PointerCoords(); q.x = place(m.optDouble(4, lx), w); q.y = place(m.optDouble(5, ly), y); q.setAxisValue(MotionEvent.AXIS_HSCROLL, dx / 45); q.setAxisValue(MotionEvent.AXIS_VSCROLL, -dy / 45); long t = SystemClock.uptimeMillis(); MotionEvent e = MotionEvent.obtain(t, t, MotionEvent.ACTION_SCROLL, 1, new MotionEvent.PointerProperties[] {p}, new MotionEvent.PointerCoords[] {q}, 0, 0, 1, 1, 0, 0, InputDevice.SOURCE_MOUSE, 0); boolean ok = send(e); e.recycle(); return ok; }
            case "g": switch (m.getString(1)) { case "back": return key(KeyEvent.KEYCODE_BACK); case "home": return key(KeyEvent.KEYCODE_HOME); case "recents": return key(KeyEvent.KEYCODE_APP_SWITCH); case "notes": return key(KeyEvent.KEYCODE_NOTIFICATION); case "lock": return key(KeyEvent.KEYCODE_SLEEP); case "wake": return key(KeyEvent.KEYCODE_WAKEUP); case "paste": return key(KeyEvent.KEYCODE_PASTE); case "unlock": /* only brings up the page for the PIN */ try { new ProcessBuilder("/system/bin/wm", "dismiss-keyguard").start(); return true; } catch (IOException e) { return false; } default: return false; }
            case "x": { KeyEvent[] l = KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD).getEvents(m.getString(1).toCharArray()); if (l == null) return false; boolean ok = true; for (KeyEvent e : l) ok &= send(KeyEvent.changeTimeRepeat(e, SystemClock.uptimeMillis(), 0)); return ok; }
            case "k": { int code = code(m.getInt(1)); return code != 0 && key(code); }
            default: return false; }
    }
    private static float place(double v, int size) { return (float) Math.max(0, Math.min(size - 1, v * size)); }
    /** Names of keys as the laptop's keyboard sends them. */
    static int code(int sym) { switch (sym) { case 0xff08: return KeyEvent.KEYCODE_DEL; case 0xffff: return KeyEvent.KEYCODE_FORWARD_DEL; case 0xff0d: case 0xff8d: return KeyEvent.KEYCODE_ENTER; case 0xff09: return KeyEvent.KEYCODE_TAB; case 0xff51: return KeyEvent.KEYCODE_DPAD_LEFT; case 0xff52: return KeyEvent.KEYCODE_DPAD_UP; case 0xff53: return KeyEvent.KEYCODE_DPAD_RIGHT; case 0xff54: return KeyEvent.KEYCODE_DPAD_DOWN; case 0xff50: return KeyEvent.KEYCODE_MOVE_HOME; case 0xff57: return KeyEvent.KEYCODE_MOVE_END; case 0xff1b: return KeyEvent.KEYCODE_BACK; default: return 0; } }

    /** What this device plays; it is silent itself meanwhile, like with headphones that are elsewhere. */
    @SuppressLint({"MissingPermission", "NewApi"}) private void hear(ParcelFileDescriptor p, Thread[] me) {
        AudioRecord r = null; try (FileOutputStream o = new ParcelFileDescriptor.AutoCloseOutputStream(p)) { AudioRecord.Builder b = new AudioRecord.Builder().setAudioSource(MediaRecorder.AudioSource.REMOTE_SUBMIX).setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(48000).setChannelMask(AudioFormat.CHANNEL_IN_STEREO).build()).setBufferSizeInBytes(15360); if (Build.VERSION.SDK_INT >= 31) b.setContext(c); r = b.build(); r.startRecording(); new Thread(() -> loud(() -> sound == me[0]), "knit-loud").start(); byte[] d = new byte[3840]; while (sound == me[0]) { int n = r.read(d, 0, d.length); if (n < 0) break; o.write(d, 0, n); } } catch (IOException | RuntimeException e) { System.err.println("Knit sound: " + e); } finally { if (r != null) r.release(); }
    }
    private static final class BuildConfigs { static int version(Context c) { try { return (int) c.getPackageManager().getPackageInfo(P, 0).getLongVersionCode(); } catch (Exception | NoSuchMethodError e) { return 0; } } }
    /** Android keeps a volume of its own for sound that goes elsewhere; the phone's own loudspeaker is not touched. Full, so that nothing of the sound is lost on the way; the volume keys change it from there. */
    private static void loud(java.util.function.BooleanSupplier on) {
        try { for (int i = 0; i < 12 && on.getAsBoolean(); i++) { String s = said("dumpsys", "audio"); int a = s.indexOf("- STREAM_MUSIC:"), e = a < 0 ? -1 : s.indexOf("- STREAM_", a + 9); String m = a < 0 ? "" : s.substring(a, e < 0 ? s.length() : e); java.util.regex.Matcher to = java.util.regex.Pattern.compile("Devices: ([^\\n]*)").matcher(m), max = java.util.regex.Pattern.compile("Max: (\\d+)").matcher(m); if (to.find() && to.group(1).contains("remote_submix")) { if (max.find() && !said("cmd", "audio", "set-volume", "3", max.group(1)).contains("setStreamVolume")) said("cmd", "media_session", "volume", "--stream", "3", "--set", max.group(1)); return; } Thread.sleep(200); } } catch (IOException | InterruptedException | RuntimeException e) { System.err.println("Knit volume: " + e); }
    }
    private static String said(String... c) throws IOException { Process p = new ProcessBuilder(c).redirectErrorStream(true).start(); java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream(); byte[] b = new byte[1 << 15]; int n; try (java.io.InputStream i = p.getInputStream()) { while ((n = i.read(b)) > 0) o.write(b, 0, n); } return o.toString(); }
}

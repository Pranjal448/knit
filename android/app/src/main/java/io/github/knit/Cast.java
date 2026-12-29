package io.github.knit;

import android.content.Context;
import android.content.Intent;
import android.graphics.Point;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.MediaCodec;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.util.Log;
import android.view.Display;
import java.io.IOException;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Shows this phone's screen on another device, which may also touch it if that is switched on. */
final class Cast {
    static volatile boolean wanted; static volatile Cast on; private final Context c; private final MediaProjection p; private final Line l; private volatile MediaCodec m; private volatile boolean over, turned; private int rate;
    static void stop() { Cast x = on; if (x != null) x.end(); }
    static void start(Context c0, JSONObject o, int r, Intent d) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); stop(); wanted = true; Keep.start(c); if (Keep.self != null) Keep.self.front();
        try { MediaProjection p = c.getSystemService(MediaProjectionManager.class).getMediaProjection(r, d); k.work.execute(() -> { try { Line l = k.open(Knit.o("ch", "cast", "sid", o.optString("sid")), 8000); l.patience(0); Cast x = new Cast(c, p, l, Math.max(1000, o.optInt("rate", 8000))); on = x; k.changed(); x.run(Math.max(480, Math.min(1440, o.optInt("w", 1080))), Math.max(10, Math.min(60, o.optInt("fps", 60)))); } catch (IOException e) { Log.w("Knit", "cast", e); k.say("The other device did not wait."); p.stop(); done(k); } }); } catch (RuntimeException e) { Log.w("Knit", "cast", e); done(k); }
    }
    /** Without a question here, over the helper that the owner has set up, for a device that the owner has chosen. */
    static void reach(Context c0, JSONObject o) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); stop(); Keep.start(c); k.work.execute(() -> { try { Line l = k.open(Knit.o("ch", "cast", "sid", o.optString("sid")), 8000); l.patience(0); Cast x = new Cast(c, null, l, Math.max(1000, o.optInt("rate", 8000))); on = x; k.changed(); k.main.post(() -> { if (Keep.self != null) Keep.self.front(); }); x.run(Math.max(480, Math.min(1440, o.optInt("w", 1080))), Math.max(10, Math.min(60, o.optInt("fps", 60)))); } catch (IOException e) { Log.w("Knit", "reach", e); done(k); } });
    }
    private static void done(Knit k) { on = null; wanted = false; k.main.post(() -> { if (Keep.self != null) Keep.self.front(); }); k.changed(); }
    private Cast(Context c, MediaProjection p, Line l, int rate) { this.c = c; this.p = p; this.l = l; this.rate = rate; }
    private void end() { over = true; l.closeNow(); }
    private Point size() { Point s = new Point(); c.getSystemService(DisplayManager.class).getDisplay(Display.DEFAULT_DISPLAY).getRealSize(s); return s; }
    private void run(int side, int fps) {
        Knit k = Knit.of(c); boolean dark = !c.getSystemService(android.os.PowerManager.class).isInteractive(); android.os.PowerManager.WakeLock light = p != null ? null : c.getSystemService(android.os.PowerManager.class).newWakeLock(android.os.PowerManager.SCREEN_DIM_WAKE_LOCK | android.os.PowerManager.ACQUIRE_CAUSES_WAKEUP, "knit:reach"); if (light != null) { light.acquire(12 * 3600000L); Reach.order(k, new JSONArray().put("g").put("wake"), 1, 1); if (c.getSystemService(android.app.KeyguardManager.class).isKeyguardLocked()) Reach.order(k, new JSONArray().put("g").put("unlock"), 1, 1); } if (p != null) p.registerCallback(new MediaProjection.Callback() { @Override public void onStop() { end(); } }, k.main); DisplayManager dm = c.getSystemService(DisplayManager.class); Point[] full = {size()}; DisplayManager.DisplayListener turn = new DisplayManager.DisplayListener() { @Override public void onDisplayAdded(int i) { } @Override public void onDisplayRemoved(int i) { } @Override public void onDisplayChanged(int i) { if (i == 0 && !size().equals(full[0])) turned = true; } }; dm.registerDisplayListener(turn, k.main); VirtualDisplay v = null;
        Thread hears = new Thread(() -> { try { while (!over) { Line.Frame f = l.get(); if (f.l == null) continue; String a = f.l.optString(0); if (a.equals("idr")) { if (m != null) Streams.whole(m); } else if (a.equals("rate")) { rate = f.l.optInt(1, rate); if (m != null) Streams.rate(m, rate); } else if (!a.equals("ack")) { JSONArray o = f.l; if (p == null) Reach.order(k, o, full[0].x, full[0].y); else k.main.post(() -> { Hands h = Hands.on(); if (h != null) try { h.order(o, full[0].x, full[0].y); } catch (JSONException e) { /* nonsense */ } }); } } } catch (IOException e) { end(); } }, "knit-cast-in"); hears.start();
        try { while (!over && !l.shut()) { turned = false; Point s = full[0] = size(); double z = Math.min(1, (double) side / Math.min(s.x, s.y)); int w = (int) (s.x * z) / 8 * 8, h = (int) (s.y * z) / 8 * 8; m = Streams.encoder(w, h, fps, rate, 20); android.view.Surface in = m.createInputSurface(); m.start(); if (p == null) try { Reach.show(in, w, h); } catch (IOException e) { l.put(Knit.o("no", e.getMessage())); l.close(); Thread.sleep(300); throw e; } JSONObject say = new JSONObject().put("size", new JSONArray().put(w).put(h)).put("hands", p == null || Hands.on() != null); if (p == null) say.put("reach", true).put("locked", c.getSystemService(android.app.KeyguardManager.class).isDeviceLocked()); l.put(say); if (p == null) { /* the helper does it */ } else if (v == null) v = p.createVirtualDisplay("Knit", w, h, c.getResources().getDisplayMetrics().densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, in, null, k.main); else { v.resize(w, h, c.getResources().getDisplayMetrics().densityDpi); v.setSurface(in); } Streams.pour(m, l, () -> !over && !turned && (p != null || Reach.on())); if (p == null && !Reach.on()) over = true; if (v != null) v.setSurface(null); else Reach.hide(); MediaCodec x = m; m = null; x.release(); in.release(); } } catch (IOException | JSONException | RuntimeException | InterruptedException e) { Log.w("Knit", "cast", e); if (!over) k.say("The screen could not be shown."); }
        over = true; dm.unregisterDisplayListener(turn); if (v != null) v.release(); if (p != null) p.stop(); else { Reach.order(k, new JSONArray().put("free"), 1, 1); if (dark) Reach.order(k, new JSONArray().put("g").put("lock"), 1, 1); light.release(); } l.closeNow(); if (on == this) done(k);
    }
}

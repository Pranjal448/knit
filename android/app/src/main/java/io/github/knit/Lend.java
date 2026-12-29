package io.github.knit;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.AudioTrack;
import android.media.MediaCodec;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Process;
import android.util.Log;
import android.view.Surface;
import android.widget.LinearLayout;
import java.io.IOException;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.json.JSONObject;

/** The ends of wires on this device: a microphone or camera that goes out, a loudspeaker that plays what comes. */
final class Lend {
    static final class One { final String port, who, name; final boolean gives; volatile Line line; volatile boolean over; volatile CameraCaptureSession shoot; volatile CaptureRequest.Builder ask; CameraCharacteristics knows; Handler hand; One(Context c, JSONObject m, boolean gives) { port = m.optString("port"); who = m.optString("who"); this.gives = gives; JSONObject p = Ports.find(c, port); name = p == null ? "Something" : p.optString("name"); } void end() { over = true; Line l = line; if (l != null) l.closeNow(); } }
    static final Map<String, One> on = new ConcurrentHashMap<>();
    static boolean mic() { for (One o : on.values()) if (o.gives && o.port.startsWith("mic:")) return true; return false; }
    static boolean films() { for (One o : on.values()) if (o.port.startsWith("cam:")) return true; return false; }
    static void dress(Context c) { for (One o : on.values()) { Handler h = o.hand; if (h != null) h.post(() -> Streams.dress(c, o.shoot, o.ask, o.knows, h)); } }
    /** The owner of this device pulls everything out; it does not come back by itself then. */
    static void stopHere(Context c) { Knit k = Knit.of(c); Line l = k.line; for (One o : on.values()) { if (l != null && o.gives) l.put(Knit.o("t", "handsoff", "port", o.port)); if (!o.gives) for (int i = 0; i < k.board.length(); i++) { org.json.JSONArray w = k.board.optJSONObject(i).optJSONArray("now"); for (int n = 0; w != null && n < w.length(); n++) { org.json.JSONArray to = w.optJSONObject(n).optJSONArray("to"); if (to != null && to.optString(0).equals(k.id()) && to.optString(1).equals(o.port)) k.ask("laptop", "unplug", w.optJSONObject(n).optString("key"), null); } } o.end(); } }
    static void stop() { for (One o : on.values()) o.end(); }
    static String words() { StringBuilder s = new StringBuilder(); for (One o : on.values()) s.append(s.length() > 0 ? ", " : "").append(o.name).append(o.gives ? " is used by " : " plays ").append(o.who); return s.toString(); }
    private static void turned(Context c) { Knit k = Knit.of(c); k.main.post(() -> { if (Keep.self != null) Keep.self.front(); }); k.changed(); }
    /** Tells the other side why there will be nothing. */
    static void refuse(Context c, String sid, String why) { Knit k = Knit.of(c); k.work.execute(() -> { try { Line l = k.open(Knit.o("ch", "wire", "sid", sid), 8000); l.put(Knit.o("no", why)); l.close(); } catch (IOException e) { /* gone */ } }); }

    /** Somebody wants to use something of this device. */
    static void order(Knit k, JSONObject m, Knit.Data done) {
        Context c = k.c; String port = m.optString("port"), sid = m.optString("sid"); JSONObject p = Ports.find(c, port); if (p == null) { done.now(false, "It is not plugged in any more.", null); return; } String kind = p.optString("kind");
        if (kind.equals("keys") || kind.equals("mouse") || kind.equals("pad")) { GiveActivity.ports.add(port); Keep.front(c, new Intent(c, GiveActivity.class).putExtra("port", port).putExtra("who", m.optString("who")), p.optString("name") + " for " + m.optString("who") + "?", "Tap to begin"); done.now(true, "", null); return; }
        done.now(true, "", null); if (kind.equals("sound")) { if (Build.VERSION.SDK_INT >= 31 && Reach.may(k, m.optString("to"))) Streams.play(c, 0, null, m); else CastActivity.sound(c, m); return; }
        String right = kind.equals("cam") ? Manifest.permission.CAMERA : Manifest.permission.RECORD_AUDIO; boolean seen = Knit.seen > 0 || Build.VERSION.SDK_INT < 30 || (kind.equals("cam") ? Streams.cam != null || films() : mic() || Streams.mic != null);
        if (Ports.allowed(c, kind, port) && Streams.may(c, right) && seen) begin(c, m, kind); else Keep.front(c, AskActivity.about(c, m, p, kind), m.optString("who") + " wants to use: " + p.optString("name"), "Tap, then allow it");
    }
    static void begin(Context c, JSONObject m, String kind) { if (kind.equals("cam")) cam(c, m); else mic(c, m); }

    @SuppressLint("MissingPermission") private static void mic(Context c0, JSONObject m) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); String sid = m.optString("sid"); One me = new One(c, m, true); on.put(sid, me); if (Keep.self != null) Keep.self.front(); k.changed();
        new Thread(() -> { Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO); AudioRecord r = null; Line l = null; java.util.List<android.media.audiofx.AudioEffect> fx = new java.util.ArrayList<>(); AudioManager a = c.getSystemService(AudioManager.class); boolean call = false; try {
            l = me.line = k.open(Knit.o("ch", "wire", "sid", sid), 8000); l.patience(0); boolean plain = k.p.getInt("micway", 0) == 1; AudioDeviceInfo d = Ports.sound(c, me.port, true); if (d != null && d.getType() == AudioDeviceInfo.TYPE_BLUETOOTH_SCO && Build.VERSION.SDK_INT >= 31) for (AudioDeviceInfo x : a.getAvailableCommunicationDevices()) if (x.getType() == AudioDeviceInfo.TYPE_BLUETOOTH_SCO) call = a.setCommunicationDevice(x);
            r = new AudioRecord(plain ? MediaRecorder.AudioSource.MIC : MediaRecorder.AudioSource.VOICE_COMMUNICATION, 48000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(AudioRecord.getMinBufferSize(48000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT), 7680)); if (r.getState() != AudioRecord.STATE_INITIALIZED) throw new IOException("The microphone is used by another app."); if (d != null) r.setPreferredDevice(d); Streams.effects(k.p, plain, r.getAudioSessionId(), fx); r.startRecording(); l.put(Knit.o("audio", 48000, "ch", 1)); Line w = l; new Thread(() -> { try { while (true) w.get(); } catch (IOException e) { me.end(); } }, "knit-lend-ear").start();
            byte[] b = new byte[960]; while (!me.over && !l.shut()) { int n = r.read(b, 0, b.length); if (n < 0) throw new IOException("The microphone was pulled out."); Streams.louder(b, n, k.p.getInt("micgain", 100)); if (l.waiting() < 40000) l.data(b, n); }
        } catch (IOException | RuntimeException e) { Log.w("Knit", "lend", e); if (l != null && !me.over) { String s = e.getMessage(); l.put(Knit.o("no", s != null && s.contains(" ") ? s : "The microphone does not start.")); l.close(); } } finally { for (android.media.audiofx.AudioEffect e : fx) e.release(); if (r != null) r.release(); if (call && Build.VERSION.SDK_INT >= 31) a.clearCommunicationDevice(); if (l != null) l.closeNow(); on.remove(sid, me); turned(c); } }, "knit-lend").start();
    }
    /** One lens into one wire; as many at once as the phone can open. */
    @SuppressLint("MissingPermission") private static void cam(Context c0, JSONObject m) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); String sid = m.optString("sid"), id = m.optString("port").substring(4); One me = new One(c, m, true); on.put(sid, me); if (Keep.self != null) Keep.self.front(); k.changed(); if (Streams.cam != null) Streams.cam(c, false, false);
        new Thread(() -> { Line l = null; MediaCodec x = null; HandlerThread h = new HandlerThread("knit-lens"); h.start(); Handler hand = new Handler(h.getLooper()); CameraDevice[] dev = {null}; String[] bad = {null}; try {
            l = me.line = k.open(Knit.o("ch", "wire", "sid", sid), 8000); l.patience(0); CameraManager cm = c.getSystemService(CameraManager.class); CameraCharacteristics can = me.knows = cm.getCameraCharacteristics(id); Integer o = can.get(CameraCharacteristics.SENSOR_ORIENTATION), f = can.get(CameraCharacteristics.LENS_FACING); int sensor = o == null ? 0 : o, held = Streams.turn(c), turn = f != null && f == CameraCharacteristics.LENS_FACING_EXTERNAL ? 0 : f != null && f == CameraCharacteristics.LENS_FACING_FRONT ? (sensor + held) % 360 : (sensor - held + 360) % 360, fps = k.p.getInt("camfps", 30); int[] wh = Streams.fits(can, Math.max(0, Math.min(2, k.p.getInt("camsize", 1))));
            x = Streams.encoder(wh[0], wh[1], fps, Math.max(2500, wh[0] * wh[1] / 180), 2); Surface s = x.createInputSurface(); x.start(); l.put(Knit.o("size", new org.json.JSONArray().put(wh[0]).put(wh[1]), "turn", turn, "mirror", k.p.getBoolean("cammirror", false))); String no = "The camera does not start.";
            cm.openCamera(id, new CameraDevice.StateCallback() { @Override public void onOpened(CameraDevice d) { dev[0] = d; try { d.createCaptureSession(java.util.List.of(s), new CameraCaptureSession.StateCallback() { @Override public void onConfigured(CameraCaptureSession y) { try { CaptureRequest.Builder b = d.createCaptureRequest(CameraDevice.TEMPLATE_RECORD); b.addTarget(s); me.ask = b; me.shoot = y; me.hand = hand; Streams.dress(c, y, b, can, hand); } catch (Exception e) { bad[0] = no; } } @Override public void onConfigureFailed(CameraCaptureSession y) { bad[0] = no; } }, hand); } catch (Exception e) { bad[0] = no; } } @Override public void onDisconnected(CameraDevice d) { bad[0] = "Another app took the camera."; d.close(); } @Override public void onError(CameraDevice d, int e) { bad[0] = e == ERROR_MAX_CAMERAS_IN_USE ? "This device cannot film with two cameras at once." : "The camera is not available now."; d.close(); } }, hand);
            Line w = l; MediaCodec y = x; new Thread(() -> { try { while (true) { Line.Frame q = w.get(); if (q.l != null && q.l.optString(0).equals("idr")) Streams.whole(y); } } catch (IOException e) { me.end(); } catch (RuntimeException e) { Log.i("Knit", "lens ear: " + e); } }, "knit-lens-ear").start(); Streams.pour(x, l, () -> !me.over && bad[0] == null);
        } catch (Exception e) { Log.w("Knit", "lens", e); String s = e.getMessage(); bad[0] = e instanceof android.hardware.camera2.CameraAccessException && ((android.hardware.camera2.CameraAccessException) e).getReason() == android.hardware.camera2.CameraAccessException.MAX_CAMERAS_IN_USE ? "This device cannot film with two cameras at once." : e instanceof IOException && s != null && s.contains(" ") ? s : "The camera does not start."; } finally { if (dev[0] != null) dev[0].close(); if (x != null) try { x.release(); } catch (RuntimeException e) { /* gone */ } if (l != null) { if (bad[0] != null && !me.over) { k.say(bad[0]); l.put(Knit.o("no", bad[0])); l.close(); } else l.closeNow(); } h.quitSafely(); on.remove(sid, me); turned(c); } }, "knit-lens").start();
    }
    /** Plays what comes, from the loudspeaker or headphones that were chosen. */
    static void play(Context c0, JSONObject m) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); String sid = m.optString("sid"); One me = new One(c, m, false); on.put(sid, me); k.changed();
        new Thread(() -> { Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO); AudioTrack t = null; Line l = null; try { l = me.line = k.open(Knit.o("ch", "wire", "sid", sid), 8000); l.patience(0); while (!me.over) { Line.Frame f = l.get();
            if (f.o != null && f.o.has("audio")) { int hz = f.o.optInt("audio", 48000), ch = f.o.optInt("ch", 1) == 2 ? AudioFormat.CHANNEL_OUT_STEREO : AudioFormat.CHANNEL_OUT_MONO, lag = k.p.getInt("lag", 1); if (t != null) t.release(); t = new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build()).setAudioFormat(new AudioFormat.Builder().setSampleRate(hz).setChannelMask(ch).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()).setBufferSizeInBytes(Math.max(AudioTrack.getMinBufferSize(hz, ch, AudioFormat.ENCODING_PCM_16BIT), hz * (ch == AudioFormat.CHANNEL_OUT_STEREO ? 4 : 2) * (lag == 0 ? 40 : lag == 1 ? 80 : 400) / 1000)).setPerformanceMode(lag == 2 ? AudioTrack.PERFORMANCE_MODE_NONE : AudioTrack.PERFORMANCE_MODE_LOW_LATENCY).build(); AudioDeviceInfo d = Ports.sound(c, me.port, false); if (d != null) t.setPreferredDevice(d); t.play(); }
            else if (f.d != null && t != null && t.write(f.d, 0, f.d.length, AudioTrack.WRITE_NON_BLOCKING) < 0) break; } } catch (IOException | RuntimeException e) { Log.i("Knit", "plays: " + e); } finally { if (t != null) t.release(); if (l != null) l.closeNow(); on.remove(sid, me); turned(c); } }, "knit-plays").start();
    }

    /** The question to the owner of this device, and Android's own one. It is in front, so the microphone or camera may start. */
    public static final class AskActivity extends Activity {
        private static JSONObject next; private JSONObject m; private String kind = "", name = ""; private boolean said;
        static Intent about(Context c, JSONObject m, JSONObject p, String kind) { next = m; Ports.put(m, "kind", kind); Ports.put(m, "name", p.optString("name")); return new Intent(c, AskActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION).putExtra("m", m.toString()); }
        @Override protected void onCreate(Bundle b) {
            super.onCreate(b); try { m = new JSONObject(String.valueOf(getIntent().getStringExtra("m"))); } catch (org.json.JSONException e) { finish(); return; } if (b != null) { finish(); return; } kind = m.optString("kind"); name = m.optString("name"); if (Ports.allowed(this, kind, m.optString("port"))) { rights(); return; }
            Ui ui = new Ui(this); LinearLayout l = ui.column(); l.addView(ui.text(m.optString("who") + " wants to use it. You see a notification as long as it does, and can stop it there.", 15, ui.colour(R.color.soft), false)); android.app.Dialog[] d = {null}; l.addView(ui.pill("Allow", ui.colour(R.color.main), ui.colour(R.color.onmain), () -> { said = true; Ports.mine(m.optString("port")); d[0].dismiss(); rights(); }), ui.gap(-1, -2, 0, 14, 0, 0));
            l.addView(ui.pill(kind.equals("cam") ? "Always allow my devices the cameras" : "Always allow my devices the microphones", ui.colour(R.color.tint), ui.colour(R.color.main), () -> { said = true; Knit.of(this).p.edit().putBoolean("lend-" + kind, true).apply(); d[0].dismiss(); rights(); }), ui.gap(-1, -2, 0, 8, 0, 0)); l.addView(ui.pill("No", ui.colour(R.color.back), ui.colour(R.color.ink), () -> d[0].dismiss()), ui.gap(-1, -2, 0, 8, 0, 0)); d[0] = ui.sheet(name, l); d[0].setOnDismissListener(x -> { if (!said) no(); });
        }
        private String right() { return kind.equals("cam") ? Manifest.permission.CAMERA : Manifest.permission.RECORD_AUDIO; }
        private void rights() { if (Streams.may(this, right())) go(); else requestPermissions(new String[] {right()}, 1); }
        @Override public void onRequestPermissionsResult(int n, String[] p, int[] r) { super.onRequestPermissionsResult(n, p, r); if (Streams.may(this, right())) go(); else no(); }
        private void go() { getWindow().getDecorView().post(() -> { begin(getApplicationContext(), m, kind); getWindow().getDecorView().postDelayed(this::finish, 400); }); }
        private void no() { refuse(this, m.optString("sid"), "It was not allowed on " + Knit.of(this).name() + "."); finish(); }
    }
}

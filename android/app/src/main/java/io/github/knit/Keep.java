package io.github.knit;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.MediaMetadata;
import android.media.VolumeProvider;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;
import org.json.JSONObject;

/** Keeps the connection while the app is not in front, and shows that it does. */
public final class Keep extends Service {
    static Keep self; private PowerManager.WakeLock wake; private WifiManager.WifiLock fast; private MediaSession media; private int kinds = -1; private String shown = "";
    static void start(Context c) { if (self != null) { self.fresh2(); return; } try { c.startForegroundService(new Intent(c, Keep.class)); } catch (RuntimeException e) { Log.w("Knit", "service", e); Knit.of(c).start(); } }
    static void stop(Context c) { c.stopService(new Intent(c, Keep.class)); }
    static void fresh() { if (self != null) self.fresh2(); }
    @Override public IBinder onBind(Intent i) { return null; }
    static void channels(Context c) { NotificationManager m = c.getSystemService(NotificationManager.class); m.createNotificationChannel(new NotificationChannel("on", "Connection", NotificationManager.IMPORTANCE_LOW)); m.createNotificationChannel(new NotificationChannel("knock", "From my other devices", NotificationManager.IMPORTANCE_HIGH)); }
    @Override public void onCreate() { super.onCreate(); self = this; channels(this); wake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "knit:stream"); wake.setReferenceCounted(false); fast = getApplicationContext().getSystemService(WifiManager.class).createWifiLock(Build.VERSION.SDK_INT >= 29 ? WifiManager.WIFI_MODE_FULL_LOW_LATENCY : WifiManager.WIFI_MODE_FULL_HIGH_PERF, "knit:stream"); fast.setReferenceCounted(false); front(); Knit.of(this).start(); fresh2(); }
    @Override public int onStartCommand(Intent i, int flags, int id) { front(); String a = i == null ? null : i.getAction(); if ("mic".equals(a)) Streams.mic(this, false); else if ("cam".equals(a)) Streams.cam(this, false, false); else if ("sound".equals(a)) Streams.sound(this, false); else if ("cast".equals(a)) Cast.stop(); else if ("lend".equals(a)) Lend.stopHere(this); else if ("play".equals(a)) Streams.playOff(); else if ("send".equals(a) && i.getClipData() != null) { java.util.ArrayList<android.net.Uri> l = new java.util.ArrayList<>(); for (int n = 0; n < i.getClipData().getItemCount(); n++) l.add(i.getClipData().getItemAt(n).getUri()); Files.send(this, i.getStringExtra("to"), l); } return START_STICKY; }
    /** The notification, with the rights that are needed at this moment only. */
    void front() {
        int k = 0; if (Build.VERSION.SDK_INT >= 29) { k = ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE; if (Cast.wanted || Streams.playing) k |= ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION; if (Build.VERSION.SDK_INT >= 30) { if (Streams.mic != null || Lend.mic()) k |= ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE; if (Streams.cam != null || Lend.films()) k |= ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA; } }
        try { if (Build.VERSION.SDK_INT >= 29) startForeground(1, note(), k); else startForeground(1, note()); kinds = k; } catch (RuntimeException e) { Log.w("Knit", "front", e); }
    }
    private PendingIntent to(String act) { return PendingIntent.getService(this, act.hashCode(), new Intent(this, Keep.class).setAction(act), PendingIntent.FLAG_IMMUTABLE); }
    private Notification note() {
        Knit k = Knit.of(this); String live = Streams.words() + (Cast.on != null ? (Streams.words().isEmpty() ? "" : ", ") + "This screen is being shown" : ""); Notification.Builder b = new Notification.Builder(this, "on").setSmallIcon(R.drawable.i_knit).setColor(getColor(R.color.main)).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false).setContentTitle(k.on() ? "Connected to " + k.laptop() : k.paired() ? "Not connected" : "Not paired yet").setContentText(live.isEmpty() ? k.on() ? "" : k.trouble : live).setContentIntent(PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE));
        if (Streams.mic != null) b.addAction(new Notification.Action.Builder(null, "Microphone off", to("mic")).build()); if (Streams.cam != null) b.addAction(new Notification.Action.Builder(null, "Camera off", to("cam")).build()); if (Streams.sound != null) b.addAction(new Notification.Action.Builder(null, "Sound off", to("sound")).build()); if (Cast.on != null) b.addAction(new Notification.Action.Builder(null, "Stop showing", to("cast")).build()); if (Streams.play != null) b.addAction(new Notification.Action.Builder(null, "Stop playing there", to("play")).build()); if (!Lend.on.isEmpty()) b.addAction(new Notification.Action.Builder(null, "Unplug", to("lend")).build()); if (k.on() && live.isEmpty()) b.addAction(new Notification.Action.Builder(null, "Send clipboard", PendingIntent.getActivity(this, 7, new Intent(this, ClipActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE)).build()); shown = k.on() + live + k.trouble; return b.build();
    }
    private void fresh2() {
        Knit k = Knit.of(this); if (!k.paired()) { stopSelf(); return; } String live = Streams.words() + (Cast.on != null ? (Streams.words().isEmpty() ? "" : ", ") + "This screen is being shown" : ""); if (!shown.equals(k.on() + live + k.trouble)) getSystemService(NotificationManager.class).notify(1, note()); boolean busy = Streams.any() || Cast.on != null || ViewActivity.open > 0; try { if (busy && !wake.isHeld()) { wake.acquire(); fast.acquire(); } else if (!busy && wake.isHeld()) { wake.release(); fast.release(); } } catch (RuntimeException e) { Log.w("Knit", "lock", e); } volume();
    }
    // the volume buttons, also while another app is in front
    private VolumeProvider knob; private String told = "";
    private void volume() {
        Knit k = Knit.of(this); JSONObject d = k.device("laptop"), s = d == null ? null : d.optJSONObject("state"); boolean want = k.on() && k.p.getBoolean("knob", false) && s != null; if (!want) { if (media != null) { media.release(); media = null; knob = null; told = ""; } return; } int level = Math.round(s.optInt("volume", 50) / 5f); JSONObject m = s.optJSONObject("media"); boolean plays = m != null && m.optBoolean("playing");
        if (media == null) { media = new MediaSession(this, "Knit"); media.setCallback(new MediaSession.Callback() { @Override public void onPlay() { k.ask("laptop", "media", "play", null); } @Override public void onPause() { k.ask("laptop", "media", "play", null); } @Override public void onSkipToNext() { k.ask("laptop", "media", "next", null); } @Override public void onSkipToPrevious() { k.ask("laptop", "media", "previous", null); } }); knob = new VolumeProvider(VolumeProvider.VOLUME_CONTROL_ABSOLUTE, 20, level) { @Override public void onAdjustVolume(int way) { if (way != 0) { setCurrentVolume(Math.max(0, Math.min(20, getCurrentVolume() + way))); k.ask("laptop", "volume", getCurrentVolume() * 5, null); } } @Override public void onSetVolumeTo(int v) { setCurrentVolume(v); k.ask("laptop", "volume", v * 5, null); } }; media.setPlaybackToRemote(knob); media.setActive(true); }
        if (Math.abs(knob.getCurrentVolume() - level) > 0) knob.setCurrentVolume(level); String t = (m == null ? "" : m.optString("title") + m.optString("by")) + plays; if (!t.equals(told)) { told = t; media.setMetadata(new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, m == null || m.optString("title").isEmpty() ? k.laptop() : m.optString("title")).putString(MediaMetadata.METADATA_KEY_ARTIST, m == null ? "Volume buttons set the laptop" : m.optString("by")).build()); media.setPlaybackState(new PlaybackState.Builder().setActions(PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_SKIP_TO_NEXT | PlaybackState.ACTION_SKIP_TO_PREVIOUS).setState(PlaybackState.STATE_PLAYING, 0, plays ? 1 : 0).build()); }
    }
    @Override public void onDestroy() { self = null; Streams.stop(); Cast.stop(); if (media != null) media.release(); if (wake.isHeld()) wake.release(); if (fast.isHeld()) fast.release(); Knit.of(this).stop(); super.onDestroy(); }

    /** A notification of the laptop itself. */
    static void laptop(Context c, String app, String title, String text) { NotificationManager m = c.getSystemService(NotificationManager.class); m.createNotificationChannel(new NotificationChannel("laptop", "Notifications of the laptop", NotificationManager.IMPORTANCE_DEFAULT)); try { m.notify((app + title).hashCode() | 1, new Notification.Builder(c, "laptop").setSmallIcon(R.drawable.i_laptop).setColor(c.getColor(R.color.main)).setSubText(app).setContentTitle(title).setContentText(text).setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true).setGroup("laptop").build()); } catch (RuntimeException e) { Log.w("Knit", "laptop", e); } }
    static void knock(Context c, String title, String text, Intent tap) { channels(c); Notification.Builder b = new Notification.Builder(c, "knock").setSmallIcon(R.drawable.i_knit).setColor(c.getColor(R.color.main)).setContentTitle(title).setContentText(text).setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true); if (tap != null) b.setContentIntent(PendingIntent.getActivity(c, title.hashCode(), tap.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT)); try { c.getSystemService(NotificationManager.class).notify(title.hashCode() | 16, b.build()); } catch (RuntimeException e) { Log.w("Knit", "knock", e); } }
    /** Opens something at once if the app is in front (or may do so), else a notification asks for a tap. */
    static void front(Context c, Intent i, String title, String text) { if (Knit.seen > 0 || Hands.on() != null) try { (Hands.on() != null ? Hands.on() : c).startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return; } catch (RuntimeException e) { Log.w("Knit", "front", e); } knock(c, title, text, i); }

    /** After the phone was switched on. */
    public static final class Boot extends BroadcastReceiver { @Override public void onReceive(Context c, Intent i) { if (Knit.of(c).paired() && Knit.of(c).p.getBoolean("stay", true)) Keep.start(c); } }
}

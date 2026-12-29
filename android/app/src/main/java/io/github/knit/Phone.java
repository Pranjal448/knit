package io.github.knit;

import android.app.ActivityManager;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.MediaMetadata;
import android.media.Ringtone;
import android.media.RingtoneManager;
import android.media.session.MediaController;
import android.media.session.MediaSessionManager;
import android.media.session.PlaybackState;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.StatFs;
import android.util.DisplayMetrics;
import android.view.KeyEvent;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** What this phone tells about itself, and what it does when another device asks. */
final class Phone {
    private static Ringtone ring; private static int before = -1;
    static JSONObject state(Context c) {
        Intent b = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED)); AudioManager a = c.getSystemService(AudioManager.class); StatFs f = new StatFs(c.getFilesDir().getPath()); ActivityManager.MemoryInfo m = new ActivityManager.MemoryInfo(); c.getSystemService(ActivityManager.class).getMemoryInfo(m); int level = b == null ? -1 : 100 * b.getIntExtra(BatteryManager.EXTRA_LEVEL, 0) / Math.max(1, b.getIntExtra(BatteryManager.EXTRA_SCALE, 100)); int st = b == null ? 0 : b.getIntExtra(BatteryManager.EXTRA_STATUS, 0); DisplayMetrics d = c.getResources().getDisplayMetrics();
        JSONObject o = Knit.o("battery", level, "charging", st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL, "heat", b == null ? 0 : b.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0) / 10, "free", f.getAvailableBytes(), "space", f.getTotalBytes(), "memory", Math.round(100 * (1 - (double) m.availMem / m.totalMem)), "volume", Math.round(100f * a.getStreamVolume(AudioManager.STREAM_MUSIC) / a.getStreamMaxVolume(AudioManager.STREAM_MUSIC)), "hands", Hands.on() != null, "reach", Reach.on() ? Reach.chosen(Knit.of(c)).isEmpty() ? 1 : 2 : 0, "reached", Knit.of(c).p.getBoolean("reached", false), "debug", Reach.offered(c), "usb", Reach.setting(c, "adb_enabled"), "music", a.isMusicActive(), "model", android.os.Build.MODEL, "w", Math.round(d.widthPixels / d.density), "h", Math.round(d.heightPixels / d.density), "folders", Shared.roots(c).size(), "ports", Ports.list(c));
        JSONObject p = media(c); if (p != null) try { o.put("media", p); } catch (org.json.JSONException e) { /* without it */ } return o;
    }
    /** What plays here; Android tells it only to apps that may read notifications. */
    private static MediaController player(Context c) { try { List<MediaController> l = c.getSystemService(MediaSessionManager.class).getActiveSessions(new ComponentName(c, Notes.class)); MediaController first = null; for (MediaController x : l) { if (x.getPackageName().equals(c.getPackageName())) continue; if (first == null) first = x; PlaybackState s = x.getPlaybackState(); if (s != null && s.getState() == PlaybackState.STATE_PLAYING) return x; } return first; } catch (SecurityException e) { return null; } }
    private static JSONObject media(Context c) { MediaController p = player(c); if (p == null) return null; MediaMetadata m = p.getMetadata(); PlaybackState s = p.getPlaybackState(); if (m == null) return null; CharSequence t = m.getText(MediaMetadata.METADATA_KEY_TITLE), by = m.getText(MediaMetadata.METADATA_KEY_ARTIST); boolean on = s != null && s.getState() == PlaybackState.STATE_PLAYING; long pos = s == null ? 0 : s.getPosition(); if (on) pos += (long) ((android.os.SystemClock.elapsedRealtime() - s.getLastPositionUpdateTime()) * s.getPlaybackSpeed()); return Knit.o("title", t == null ? "" : t.toString(), "by", by == null ? "" : by.toString(), "playing", on, "pos", pos / 1000, "len", Math.max(0, m.getLong(MediaMetadata.METADATA_KEY_DURATION)) / 1000); }
    static void act(Knit k, JSONObject m, Knit.Data done) {
        Context c = k.c; String who = m.optString("who", "Another device"), v = m.optString("v"); JSONObject o = m.optJSONObject("v"); Hands h = Hands.on(); AudioManager a = c.getSystemService(AudioManager.class);
        try { switch (m.optString("act")) {
            case "ring": ring(c, who); done.now(true, "It rings", null); break;
            case "quiet": quiet(c); done.now(true, "", null); break;
            case "say": Keep.knock(c, who, v, null); done.now(true, "", null); break;
            case "link": if (!v.matches("(?i)https?://\\S+")) { done.now(false, "Only web links can be opened.", null); break; } Keep.front(c, new Intent(Intent.ACTION_VIEW, Uri.parse(v)), who + " sent a link", v); done.now(true, "Sent", null); break;
            case "clip": { ClipData x = o != null && o.has("html") ? ClipData.newHtmlText("Knit", o.optString("text"), o.optString("html")) : ClipData.newPlainText("Knit", o != null ? o.optString("text") : v); String t = o != null ? o.optString("text") : v; k.echo = t; c.getSystemService(ClipboardManager.class).setPrimaryClip(x); if (!m.optBoolean("quiet")) Keep.knock(c, "In your clipboard", t.length() > 200 ? t.substring(0, 200) + "…" : t, null); done.now(true, "In the clipboard of " + k.name(), null); break; }
            case "clipget": { ClipData x = c.getSystemService(ClipboardManager.class).getPrimaryClip(); CharSequence t = x == null || x.getItemCount() == 0 ? null : x.getItemAt(0).coerceToText(c); done.now(t != null, t == null ? "Android gives the clipboard only to the app in front. Open Knit there." : t.toString(), null); break; }
            case "volume": if (v.equals("up") || v.equals("down")) a.adjustStreamVolume(AudioManager.STREAM_MUSIC, v.equals("up") ? 1 : -1, 0); else a.setStreamVolume(AudioManager.STREAM_MUSIC, Math.round(Integer.parseInt(v) * a.getStreamMaxVolume(AudioManager.STREAM_MUSIC) / 100f), 0); k.state(); done.now(true, "", null); break;
            case "media": { String w = o == null ? v : o.optString("do"); MediaController p = player(c); if (p != null && w.equals("seek")) p.getTransportControls().seekTo(o.optLong("v") * 1000); else if (p != null && w.equals("jump")) { PlaybackState s = p.getPlaybackState(); if (s != null) p.getTransportControls().seekTo(Math.max(0, s.getPosition() + o.optLong("v") * 1000)); } else { int key = w.equals("next") ? KeyEvent.KEYCODE_MEDIA_NEXT : w.equals("previous") ? KeyEvent.KEYCODE_MEDIA_PREVIOUS : w.equals("pause") ? KeyEvent.KEYCODE_MEDIA_PAUSE : KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE; a.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, key)); a.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, key)); } k.main.postDelayed(k::state, 300); done.now(true, "", null); break; }
            case "keys": { if (h == null) { done.now(false, Hands.HOW, null); break; } JSONArray l = m.optJSONArray("v"); for (int i = 0; l != null && i < l.length(); i++) h.order(l.getJSONArray(i), 1, 1); done.now(true, "", null); break; }
            case "lock": if (Reach.may(k, m.optString("from"))) { Reach.order(k, new JSONArray().put("g").put("lock"), 1, 1); done.now(true, "Locked", null); } else if (h == null || !h.global("lock")) done.now(false, Hands.HOW, null); else done.now(true, "Locked", null); break;
            case "cast": if (Reach.may(k, m.optString("from"))) Cast.reach(c, m); else CastActivity.ask(c, m); done.now(true, "", null); break;
            case "lend": Lend.order(k, m, done); break;
            case "borrow": if (Ports.find(c, m.optString("port")) == null) done.now(false, "It is not plugged in any more.", null); else { done.now(true, "", null); Lend.play(c, m); } break;
            case "pad": Keep.front(c, new Intent(c, PadActivity.class), "Be the mouse of the laptop?", "Tap to start"); done.now(true, "Look at the device", null); break;
            case "sceneoff": ViewActivity.end(v); PadActivity.end(); done.now(true, "", null); break;
            case "lendoff": GiveActivity.off(m.optString("port")); done.now(true, "", null); break;
            case "view": if (o != null) { Keep.front(c, new Intent(c, ViewActivity.class).putExtra("of", o.optString("of")).putExtra("port", o.optString("port")).putExtra("name", o.optString("name")), o.optString("name"), "Tap to see it here"); done.now(true, "Look at the device", null); break; }
                { boolean x = v.equals("extra"); Keep.front(c, new Intent(c, ViewActivity.class).putExtra("of", "laptop").putExtra("mode", x ? "extra" : "screen").putExtra("side", m.optString("side", "")), x ? "Become an extra screen?" : "See the laptop?", "Tap to start"); done.now(true, "Look at the device", null); break; }
            case "take": Files.take(k, m); done.now(true, "", null); break;
            case "ls": case "find": case "mkdir": case "rename": case "move": case "trash": case "small": case "fetch": case "read": Shared.act(k, m.optString("act"), o == null ? new JSONObject() : o, done); break;
            case "note": if (o != null) Notes.act(o); done.now(true, "", null); break;
            case "lapnote": if (o != null && k.p.getBoolean("lapnotes", true)) Keep.laptop(c, o.optString("app"), o.optString("title"), o.optString("text")); done.now(true, "", null); break;
            case "snap": Keep.front(c, new Intent(c, SnapActivity.class).putExtra("sid", o == null ? "" : o.optString("sid")), "Scan for the laptop?", "Tap to use this camera as its scanner"); done.now(true, "Take the device in your hand", null); break;
            case "camset": if (o != null) Streams.set(c, o); done.now(Streams.cam != null || Lend.films(), Streams.cam != null || Lend.films() ? "" : "The camera is not on.", null); break;
            default: done.now(false, "This app is too old for that.", null); } } catch (Exception e) { android.util.Log.w("Knit", "act", e); done.now(false, "That did not work on " + k.name() + ".", null); }
    }
    /** The clipboard of this phone for the laptop: text, formatted text, or a picture. Only while this app is in front. */
    static void give(android.app.Activity a, Knit k, String to, Knit.Answer done) {
        ClipData c = a.getSystemService(ClipboardManager.class).getPrimaryClip(); if (c == null || c.getItemCount() == 0) { done.now(false, "The clipboard is empty."); return; } ClipData.Item i = c.getItemAt(0); ClipDescription d = c.getDescription(); if (i.getUri() != null && (d.hasMimeType("image/*") || i.getText() == null)) { java.util.List<Uri> l = new java.util.ArrayList<>(); for (int n = 0; n < c.getItemCount(); n++) if (c.getItemAt(n).getUri() != null) l.add(c.getItemAt(n).getUri()); Files.send(a, to, l, null, to.equals("laptop") && l.size() == 1 ? Knit.o("clip", true) : null); done.now(true, "Sending…"); return; }
        CharSequence t = i.coerceToText(a); if (t == null || t.length() == 0) { done.now(false, "The clipboard is empty."); return; } k.echo = t.toString(); k.ask(to, "clip", i.getHtmlText() != null && to.equals("laptop") ? Knit.o("text", t.toString(), "html", i.getHtmlText()) : t.toString(), done);
    }
    private static void ring(Context c, String who) { quiet(c); AudioManager a = c.getSystemService(AudioManager.class); before = a.getStreamVolume(AudioManager.STREAM_ALARM); a.setStreamVolume(AudioManager.STREAM_ALARM, a.getStreamMaxVolume(AudioManager.STREAM_ALARM), 0); Uri u = RingtoneManager.getActualDefaultRingtoneUri(c, RingtoneManager.TYPE_RINGTONE); ring = RingtoneManager.getRingtone(c, u != null ? u : RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)); if (ring != null) { ring.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build()); ring.play(); } Keep.knock(c, "Here I am", who + " is looking for this device. Tap to stop.", new Intent(c, MainActivity.class).putExtra("quiet", true)); Knit.of(c).main.postDelayed(() -> quiet(c), 30000); }
    static void quiet(Context c) { if (ring != null) { ring.stop(); ring = null; if (before >= 0) c.getSystemService(AudioManager.class).setStreamVolume(AudioManager.STREAM_ALARM, before, 0); before = -1; c.getSystemService(NotificationManager.class).cancel("Here I am".hashCode() | 16); } }
}

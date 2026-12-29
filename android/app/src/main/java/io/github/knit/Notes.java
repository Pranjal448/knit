package io.github.knit;

import android.app.Notification;
import android.app.PendingIntent;
import android.app.RemoteInput;
import android.content.Intent;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import android.util.Log;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/** Shows this phone's notifications on the laptop, if its owner has allowed that in the settings, and carries answers back. */
public final class Notes extends NotificationListenerService {
    private static Notes self; private final Map<String, String> told = new LinkedHashMap<>() { @Override protected boolean removeEldestEntry(Map.Entry<String, String> e) { return size() > 100; } };
    @Override public void onListenerConnected() { self = this; }
    @Override public void onListenerDisconnected() { self = null; }
    @Override public void onNotificationPosted(StatusBarNotification s) {
        Knit k = Knit.of(this); Line l = k.line; Notification n = s.getNotification(); if (l == null || !k.p.getBoolean("notes", true) || s.getPackageName().equals(getPackageName()) || s.isOngoing() || (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0) return; if (n.visibility == Notification.VISIBILITY_SECRET) return; Bundle x = n.extras; String title = String.valueOf(x.getCharSequence(Notification.EXTRA_TITLE, "")), text = String.valueOf(x.getCharSequence(Notification.EXTRA_BIG_TEXT, x.getCharSequence(Notification.EXTRA_TEXT, ""))); if (title.isEmpty() && text.isEmpty()) return; String app; try { app = getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(s.getPackageName(), 0)).toString(); } catch (android.content.pm.PackageManager.NameNotFoundException e) { app = "Phone"; } if ((title + text).equals(told.put(s.getKey(), title + text))) return;
        if (k.p.getBoolean("notehide", false)) { title = ""; text = "New notification"; } JSONArray acts = new JSONArray(); Integer reply = null; if (n.actions != null) for (int i = 0; i < n.actions.length; i++) { acts.put(String.valueOf(n.actions[i].title)); if (reply == null && input(n.actions[i]) != null) reply = i; } JSONObject o = Knit.o("t", "note", "key", s.getKey(), "pkg", s.getPackageName(), "app", app, "title", title, "text", text.length() > 2000 ? text.substring(0, 2000) : text, "acts", acts); try { if (reply != null) o.put("reply", (int) reply); } catch (org.json.JSONException e) { /* without it */ } l.put(o);
    }
    @Override public void onNotificationRemoved(StatusBarNotification s) { Line l = Knit.of(this).line; if (l != null && told.remove(s.getKey()) != null) l.put(Knit.o("t", "noteoff", "key", s.getKey())); }
    private static RemoteInput input(Notification.Action a) { if (a.getRemoteInputs() != null) for (RemoteInput r : a.getRemoteInputs()) if (r.getAllowFreeFormInput()) return r; return null; }
    /** Dismiss, press a button, or answer. */
    static void act(JSONObject o) {
        Notes me = self; if (me == null) return; String key = o.optString("key"); if (o.optString("do").equals("gone")) { me.cancelNotification(key); return; } for (StatusBarNotification s : me.getActiveNotifications(new String[] {key})) { Notification.Action[] a = s.getNotification().actions; int i = o.optInt("i"); if (a == null || i < 0 || i >= a.length) return; try { RemoteInput r = input(a[i]); if (o.optString("do").equals("reply") && r != null) { Bundle b = new Bundle(); b.putCharSequence(r.getResultKey(), o.optString("text")); Intent x = new Intent().addFlags(Intent.FLAG_RECEIVER_FOREGROUND); RemoteInput.addResultsToIntent(a[i].getRemoteInputs(), x, b); a[i].actionIntent.send(me, 0, x); } else a[i].actionIntent.send(); } catch (PendingIntent.CanceledException e) { Log.w("Knit", "note", e); } }
    }
}

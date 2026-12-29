package io.github.knit;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Parcel;
import android.os.ParcelFileDescriptor;
import android.os.RemoteException;
import android.view.Surface;
import java.io.IOException;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import org.json.JSONArray;

/** The app's side of {@link Helper}: with it, the devices that the owner chose may use this one while nobody is near it to tap "Start now". */
public final class Reach extends ContentProvider {
    private static volatile IBinder helper; private static volatile int version; private static Handler hand; private static final Binder ME = new Binder();
    static boolean on() { IBinder x = helper; return x != null && x.isBinderAlive(); }
    static Set<String> chosen(Knit k) { return k.p.getStringSet("reach", Collections.emptySet()); }
    static void choose(Knit k, String id, boolean yes) { Set<String> s = new HashSet<>(chosen(k)); if (yes) s.add(id); else s.remove(id); k.p.edit().putStringSet("reach", s).apply(); }
    /** @param id of the device that asks, as the laptop knows it */
    static boolean may(Knit k, String id) { /* who stands in for the laptop could name anybody, so it must be chosen too */ return on() && !id.isEmpty() && chosen(k).contains(id) && (k.stand.isEmpty() || k.stand.equals(k.me()) || chosen(k).contains(k.stand)); }
    /** Only the shell itself may come here; no other app has its number. */
    @Override public Bundle call(String method, String arg, Bundle b) {
        int who = Binder.getCallingUid(); if (who != 2000 && who != 0 || !"hello".equals(method) || b == null) throw new SecurityException("not for you"); IBinder x = b.getBinder("helper"); if (x == null || getContext() == null) return null; Knit k = Knit.of(getContext()); if (!k.paired()) return null; long id = Binder.clearCallingIdentity();
        try { IBinder old = helper; helper = x; version = b.getInt("version"); if (old != null && old != x && old.isBinderAlive()) tell(old, Helper.END, null, null); x.linkToDeath(() -> { if (helper == x) { helper = null; k.state(); k.changed(); } }, 0); k.p.edit().putBoolean("reached", true).apply(); if (version != mine(getContext())) k.main.postDelayed(() -> tell(x, Helper.AGAIN, null, null), 500); k.state(); k.changed(); } catch (RemoteException e) { helper = null; return null; } finally { Binder.restoreCallingIdentity(id); }
        Bundle r = new Bundle(); r.putBinder("app", ME); return r;
    }
    private static int mine(Context c) { try { return (int) c.getPackageManager().getPackageInfo(c.getPackageName(), 0).getLongVersionCode(); } catch (Exception | NoSuchMethodError e) { return 0; } }
    private interface Fill { void in(Parcel p); }
    private static boolean tell(IBinder x, int code, Fill f, String[] no) { if (x == null) return false; Parcel d = Parcel.obtain(), r = Parcel.obtain(); try { if (f != null) f.in(d); if (!x.transact(code, d, r, 0)) return false; boolean ok = r.readInt() == 1; if (no != null) no[0] = r.readString(); return ok; } catch (RemoteException | RuntimeException e) { android.util.Log.w("Knit", "helper", e); if (no != null) no[0] = String.valueOf(e); return false; } finally { d.recycle(); r.recycle(); } }
    static void end(Knit k) { IBinder x = helper; helper = null; k.p.edit().remove("reach").remove("reached").apply(); k.work.execute(() -> { tell(x, Helper.END, null, null); k.state(); k.changed(); }); }
    static void show(Surface s, int w, int h) throws IOException { String[] no = {null}; if (!tell(helper, Helper.SHOW, p -> { p.writeInt(1); s.writeToParcel(p, 0); p.writeInt(w); p.writeInt(h); }, no)) throw new IOException("The helper cannot show the screen: " + no[0]); }
    static void hide() { tell(helper, Helper.HIDE, null, null); }
    static ParcelFileDescriptor.AutoCloseInputStream hear() throws IOException { ParcelFileDescriptor[] q = ParcelFileDescriptor.createPipe(); boolean ok = tell(helper, Helper.SOUND, p -> { p.writeInt(1); q[1].writeToParcel(p, 0); }, null); q[1].close(); if (!ok) { q[0].close(); throw new IOException("The helper cannot hear."); } return new ParcelFileDescriptor.AutoCloseInputStream(q[0]); }
    static void deaf() { tell(helper, Helper.SOUND, p -> p.writeInt(0), null); }
    /** One after the other and not in the main thread. What the keyboard of Android cannot say goes in over the clipboard. */
    static synchronized void order(Knit k, JSONArray m, int w, int h) {
        if (hand == null) { HandlerThread t = new HandlerThread("knit-reach"); t.start(); hand = new Handler(t.getLooper()); } boolean text = "x".equals(m.optString(0));
        hand.post(() -> { boolean ok = say(m.toString(), w, h, text); if (text && !ok) { k.echo = m.optString(1); k.c.getSystemService(android.content.ClipboardManager.class).setPrimaryClip(android.content.ClipData.newPlainText("Knit", m.optString(1))); say("[\"g\",\"paste\"]", w, h, false); } });
    }
    private static boolean say(String s, int w, int h, boolean wait) { return tell(helper, Helper.ORDER, p -> { p.writeString(s); p.writeInt(w); p.writeInt(h); p.writeInt(wait ? 1 : 0); }, null); }

    static boolean setting(Context c, String s) { try { return android.provider.Settings.Global.getInt(c.getContentResolver(), s, 0) == 1; } catch (SecurityException e) { return false; } }
    /** "Wireless debugging" is on, so the laptop can start the helper again after a restart of this device. */
    static boolean offered(Context c) { return setting(c, "adb_wifi_enabled"); }
    @Override public boolean onCreate() { try { getContext().getContentResolver().registerContentObserver(android.provider.Settings.Global.getUriFor("adb_wifi_enabled"), false, new android.database.ContentObserver(new Handler(android.os.Looper.getMainLooper())) { @Override public void onChange(boolean me) { Knit k = Knit.of(getContext()); if (k.on()) k.main.postDelayed(k::state, 1500); } }); } catch (RuntimeException e) { android.util.Log.i("Knit", "no news of debugging: " + e); } return true; }
    @Override public Cursor query(Uri u, String[] a, String b, String[] c, String d) { return null; }
    @Override public String getType(Uri u) { return null; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String a, String[] b) { return 0; }
    @Override public int update(Uri u, ContentValues v, String a, String[] b) { return 0; }
}

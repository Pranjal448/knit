package io.github.knit;

import android.content.res.AssetFileDescriptor;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.graphics.Point;
import android.os.CancellationSignal;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.ParcelFileDescriptor;
import android.os.ProxyFileDescriptorCallback;
import android.os.storage.StorageManager;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.provider.DocumentsContract.Root;
import android.provider.DocumentsProvider;
import android.system.ErrnoException;
import android.system.OsConstants;
import android.util.Base64;
import android.util.Log;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.json.JSONArray;
import org.json.JSONObject;

/** The storage of the other devices as a place in Android itself: every app that opens or saves files can use the laptop, its pendrives, and the other phones. */
public final class Docs extends DocumentsProvider {
    static final String NAME = "io.github.knit.files";
    private static final String[] ROOT = {Root.COLUMN_ROOT_ID, Root.COLUMN_DOCUMENT_ID, Root.COLUMN_TITLE, Root.COLUMN_SUMMARY, Root.COLUMN_ICON, Root.COLUMN_FLAGS}, DOC = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE, Document.COLUMN_SIZE, Document.COLUMN_LAST_MODIFIED, Document.COLUMN_FLAGS};
    private final Map<String, JSONObject> had = new ConcurrentHashMap<>();
    static List<JSONObject> places(Knit k) { List<JSONObject> l = new ArrayList<>(); for (int i = 0; i < k.devices.length(); i++) { JSONObject d = k.devices.optJSONObject(i); if (d != null && d.optBoolean("on") && !d.optString("id").equals(k.me()) && !d.optString("what").equals("browser")) l.add(d); } return l; }
    private static String told = "";
    /** Tells Android when a device comes or goes. */
    static void tell(Knit k) { StringBuilder s = new StringBuilder(); for (JSONObject d : places(k)) s.append(d.optString("id")).append(d.optString("name")); if (!told.equals(s.toString())) { told = s.toString(); k.c.getContentResolver().notifyChange(DocumentsContract.buildRootsUri(NAME), null); } }
    private static String of(String id) { return id.substring(0, id.indexOf('|')); }
    private static String path(String id) { return id.substring(id.indexOf('|') + 1); }
    private Knit k() { Knit k = Knit.of(getContext()); if (k.paired() && !k.on()) k.start(); return k; }
    @Override public boolean onCreate() { return true; }
    private Object ask(String of, String act, Object... v) throws FileNotFoundException {
        CountDownLatch w = new CountDownLatch(1); Object[] r = {null, "No answer."}; boolean[] ok = {false}; k().get(of, act, Knit.o(v), (y, s, d) -> { ok[0] = y; r[0] = d; r[1] = s; w.countDown(); }); try { if (!w.await(25, TimeUnit.SECONDS) || !ok[0]) throw new FileNotFoundException(String.valueOf(r[1])); } catch (InterruptedException e) { throw new FileNotFoundException("stopped"); } return r[0];
    }
    @Override public Cursor queryRoots(String[] p) { MatrixCursor c = new MatrixCursor(p == null ? ROOT : p); c.setNotificationUri(getContext().getContentResolver(), DocumentsContract.buildRootsUri(NAME)); for (JSONObject d : places(k())) c.newRow().add(Root.COLUMN_ROOT_ID, d.optString("id")).add(Root.COLUMN_DOCUMENT_ID, d.optString("id") + "|").add(Root.COLUMN_TITLE, d.optString("name")).add(Root.COLUMN_SUMMARY, "Through Knit").add(Root.COLUMN_ICON, R.mipmap.icon).add(Root.COLUMN_FLAGS, Root.FLAG_SUPPORTS_CREATE | Root.FLAG_SUPPORTS_IS_CHILD); return c; }
    private void row(MatrixCursor c, String of, JSONObject o) {
        String p = o.optString("path"); boolean dir = o.optBoolean("dir"), root = o.optBoolean("root"), plain = p.startsWith("/"); String m = o.optString("mime"); had.put(of + "|" + p, o); int f = root ? 0 : Document.FLAG_SUPPORTS_DELETE | Document.FLAG_SUPPORTS_RENAME; if (dir && plain && !o.optBoolean("locked")) f |= Document.FLAG_DIR_SUPPORTS_CREATE; if (!dir && plain) f |= Document.FLAG_SUPPORTS_WRITE; if (m.startsWith("image/") || m.startsWith("video/")) f |= Document.FLAG_SUPPORTS_THUMBNAIL;
        c.newRow().add(Document.COLUMN_DOCUMENT_ID, of + "|" + p).add(Document.COLUMN_DISPLAY_NAME, o.optString("name")).add(Document.COLUMN_MIME_TYPE, dir ? Document.MIME_TYPE_DIR : Files.mime(o.optString("name"), m)).add(Document.COLUMN_SIZE, dir ? null : o.optLong("size")).add(Document.COLUMN_LAST_MODIFIED, o.optLong("when") * 1000).add(Document.COLUMN_FLAGS, f);
    }
    private JSONObject about(String id) throws FileNotFoundException {
        JSONObject o = had.get(id); if (o != null) return o; String of = of(id), p = path(id); int cut = p.lastIndexOf('/'); for (String in : new String[] {"", p.startsWith("/") && cut > 0 ? p.substring(0, cut) : ""}) try { list(of, in); if ((o = had.get(id)) != null) return o; } catch (FileNotFoundException e) { /* the other way */ } throw new FileNotFoundException(id);
    }
    private JSONArray list(String of, String p) throws FileNotFoundException { Object d = ask(of, "ls", "path", p); JSONArray a = d instanceof JSONArray ? (JSONArray) d : new JSONArray(); for (int i = 0; i < a.length(); i++) had.put(of + "|" + a.optJSONObject(i).optString("path"), a.optJSONObject(i)); return a; }
    @Override public Cursor queryDocument(String id, String[] p) throws FileNotFoundException { MatrixCursor c = new MatrixCursor(p == null ? DOC : p); if (path(id).isEmpty()) { JSONObject d = k().device(of(id)); c.newRow().add(Document.COLUMN_DOCUMENT_ID, id).add(Document.COLUMN_DISPLAY_NAME, d == null ? "Knit" : d.optString("name")).add(Document.COLUMN_MIME_TYPE, Document.MIME_TYPE_DIR).add(Document.COLUMN_FLAGS, 0); } else row(c, of(id), about(id)); return c; }
    @Override public Cursor queryChildDocuments(String id, String[] p, String order) throws FileNotFoundException { MatrixCursor c = new MatrixCursor(p == null ? DOC : p); JSONArray a = list(of(id), path(id)); for (int i = 0; i < a.length(); i++) row(c, of(id), a.optJSONObject(i)); c.setNotificationUri(getContext().getContentResolver(), DocumentsContract.buildChildDocumentsUri(NAME, id)); return c; }
    @Override public boolean isChildDocument(String a, String b) { return of(a).equals(of(b)) && (path(a).isEmpty() || path(b).startsWith(path(a) + "/")); }
    private void fresh(String folder) { getContext().getContentResolver().notifyChange(DocumentsContract.buildChildDocumentsUri(NAME, folder), null); }
    private static String up(String id) { int c = id.lastIndexOf('/'); return c < 0 ? id : id.substring(0, c); }
    @Override public String createDocument(String in, String mime, String name) throws FileNotFoundException {
        String of = of(in), p; if (Document.MIME_TYPE_DIR.equals(mime)) p = String.valueOf(ask(of, "mkdir", "path", path(in), "name", name, "other", 1)); else { if (!path(in).startsWith("/")) throw new FileNotFoundException("not there"); try { Line l = k().open(Knit.o("ch", "file", "to", of, "name", name, "size", 0, "mime", mime, "folder", path(in), "left", 1), 25000); try { l.put(Knit.o("end", 1, "sha", Knit.hex(MessageDigest.getInstance("SHA-256").digest()))); l.patience(20000); JSONObject a = l.answer(); if (!a.optBoolean("ok")) throw new IOException(a.optString("say")); p = path(in) + "/" + a.optString("say"); } finally { l.closeNow(); } } catch (IOException | java.security.NoSuchAlgorithmException e) { throw new FileNotFoundException(e.getMessage()); } }
        had.put(of + "|" + p, Knit.o("path", p, "name", new File(p).getName(), "dir", Document.MIME_TYPE_DIR.equals(mime), "size", 0, "when", System.currentTimeMillis() / 1000, "mime", mime)); fresh(in); return of + "|" + p;
    }
    @Override public void deleteDocument(String id) throws FileNotFoundException { ask(of(id), "trash", "path", path(id)); had.remove(id); fresh(up(id)); }
    @Override public String renameDocument(String id, String name) throws FileNotFoundException { Object p = ask(of(id), "rename", "path", path(id), "name", name); had.remove(id); fresh(up(id)); return of(id) + "|" + (p instanceof String ? p : path(id)); }
    @Override public AssetFileDescriptor openDocumentThumbnail(String id, Point s, CancellationSignal x) throws FileNotFoundException { byte[] b = Base64.decode(String.valueOf(ask(of(id), "small", "path", path(id))), Base64.DEFAULT); try { ParcelFileDescriptor[] p = ParcelFileDescriptor.createPipe(); k().work.execute(() -> { try (ParcelFileDescriptor.AutoCloseOutputStream o = new ParcelFileDescriptor.AutoCloseOutputStream(p[1])) { o.write(b); } catch (IOException e) { /* nobody looks any more */ } }); return new AssetFileDescriptor(p[0], 0, AssetFileDescriptor.UNKNOWN_LENGTH); } catch (IOException e) { throw new FileNotFoundException(); } }
    @Override public ParcelFileDescriptor openDocument(String id, String mode, CancellationSignal x) throws FileNotFoundException {
        JSONObject o = about(id); if (mode.contains("w")) return write(id, o); HandlerThread t = new HandlerThread("knit-read"); t.start(); Read r = new Read(id, o.optLong("size"), t); try { r.at(0); return getContext().getSystemService(StorageManager.class).openProxyFileDescriptor(ParcelFileDescriptor.MODE_READ_ONLY, r, new Handler(t.getLooper())); } catch (IOException e) { r.onRelease(); throw new FileNotFoundException(e.getMessage()); }
    }
    /** What the app writes goes over the network at once; it is in place when the app closes the file. */
    private ParcelFileDescriptor write(String id, JSONObject o) throws FileNotFoundException {
        try { ParcelFileDescriptor[] p = ParcelFileDescriptor.createReliablePipe(); Knit k = k(); k.work.execute(() -> { Line l = null; try (FileInputStream in = new ParcelFileDescriptor.AutoCloseInputStream(p[0])) { l = k.open(Knit.o("ch", "file", "to", of(id), "name", o.optString("name"), "size", 0, "folder", path(up(id)), "left", 1, "over", 1), 25000); MessageDigest h = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[1 << 17]; int n; long all = 0; while ((n = in.read(b)) >= 0) { h.update(b, 0, n); l.slowly(b.clone(), n); all += n; } p[0].checkError(); l.put(Knit.o("end", 1, "sha", Knit.hex(h.digest()))); l.patience(120000); JSONObject a = l.answer(); if (!a.optBoolean("ok")) throw new IOException(a.optString("say")); o.put("size", all); fresh(up(id)); } catch (Exception e) { Log.w("Knit", "save", e); k.say(o.optString("name") + " could not be saved there."); } finally { if (l != null) l.closeNow(); } }); return p[1]; } catch (IOException e) { throw new FileNotFoundException(); }
    }
    /** A file that lies elsewhere, read from any place in it. */
    private final class Read extends ProxyFileDescriptorCallback {
        private final String id; private final HandlerThread t; private long size, at; private Line l; private byte[] b = new byte[0]; private int used;
        Read(String id, long size, HandlerThread t) { this.id = id; this.size = size; this.t = t; }
        void at(long from) throws IOException { if (l != null) l.closeNow(); l = null; l = k().open(Knit.o("ch", "get", "of", of(id), "path", path(id), "from", from), 25000); size = l.first.optLong("size", size); l.patience(30000); at = from; b = new byte[0]; used = 0; }
        @Override public long onGetSize() { return size; }
        @Override public int onRead(long from, int n, byte[] d) throws ErrnoException {
            for (int go = 0; ; go++) try {
                if (from >= size) return 0; if (l == null || from < at - used || from > at + (2 << 20)) at(from); else if (from < at) { used -= (int) (at - from); at = from; } n = (int) Math.min(n, size - from); int have = 0;
                while (have < n) { if (used == b.length) { Line.Frame f = l.get(); if (f.d == null) throw new IOException("ended"); b = f.d; used = 0; } int left = b.length - used; if (at < from) { int s = (int) Math.min(left, from - at); used += s; at += s; continue; } int m = Math.min(left, n - have); System.arraycopy(b, used, d, have, m); used += m; at += m; have += m; } return have;
            } catch (IOException e) { if (l != null) l.closeNow(); l = null; if (go == 1) { Log.w("Knit", "read", e); throw new ErrnoException("read", OsConstants.EIO); } }
        }
        @Override public void onRelease() { if (l != null) l.closeNow(); t.quitSafely(); }
    }
}

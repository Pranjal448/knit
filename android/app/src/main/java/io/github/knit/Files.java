package io.github.knit;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.DocumentsContract;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** Sends files to other devices, fetches them, and receives them into Downloads/Knit or a folder that this phone shares. */
final class Files {
    private static final java.util.concurrent.ExecutorService one = java.util.concurrent.Executors.newSingleThreadExecutor();
    static void send(Context c0, String to, List<Uri> l) { send(c0, to, l, null, null); }
    /** @param folder a shared folder there, or null for its Downloads; more: other words for the laptop, like clip or scan */
    static void send(Context c0, String to, List<Uri> l, String folder, JSONObject more) {
        Context c = c0.getApplicationContext(); Knit k = Knit.of(c); JSONObject d = k.device(to); String name = d == null ? "the device" : d.optString("name"); int[] good = {0}; for (int i = 0; i < l.size(); i++) { Uri u = l.get(i); int left = l.size() - 1 - i; one.execute(() -> { String why = null; try { if (one(k, c.getContentResolver(), to, u, left, l.size(), folder, more)) good[0]++; } catch (Exception e) { Log.w("Knit", "send", e); why = e.getMessage() != null && e.getMessage().contains(" ") && !(e instanceof java.net.SocketException) ? e.getMessage() : "A file could not be sent."; } if (why != null && more != null && more.has("haul")) { try { k.open(Knit.o("ch", "file", "haul", more.optString("haul"), "bad", why), 8000).closeNow(); } catch (IOException e) { /* it was heard */ } return; } if (why != null) k.say(why); if (left == 0 && good[0] > 0 && (more == null || !more.has("scan") && !more.has("haul"))) k.say(good[0] == 1 ? "Sent to " + name : good[0] + " files sent to " + name); }); }
    }
    /** One file at once, in the caller's own thread. */
    static void now(Knit k, String to, Uri u, JSONObject more) throws Exception { one(k, k.c.getContentResolver(), to, u, 0, 1, null, more); }
    private static boolean one(Knit k, ContentResolver r, String to, Uri u, int left, int count, String folder, JSONObject more) throws Exception {
        String name = null; long size = "file".equals(u.getScheme()) ? new File(u.getPath()).length() : -1; if ("file".equals(u.getScheme())) name = new File(u.getPath()).getName(); else try (Cursor q = r.query(u, new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}, null, null, null)) { if (q != null && q.moveToFirst()) { name = q.getString(0); if (!q.isNull(1)) size = q.getLong(1); } } catch (RuntimeException e) { /* some apps do not tell */ } String mime = name != null && "file".equals(u.getScheme()) ? mime(name, null) : r.getType(u); if (name == null) { name = u.getLastPathSegment() == null ? "file" : new File(u.getLastPathSegment()).getName(); String x = android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(mime); if (x != null && !name.contains(".")) name += "." + x; }
        JSONObject h = Knit.o("ch", "file", "to", to, "name", name, "size", Math.max(0, size), "mime", mime == null ? "" : mime, "left", left, "count", count); if (folder != null) h.put("folder", folder); if (more != null) for (java.util.Iterator<String> i = more.keys(); i.hasNext(); ) { String x = i.next(); h.put(x, more.get(x)); }
        try (InputStream in = r.openInputStream(u)) { if (in == null) throw new IOException("This file cannot be read."); Line l = k.open(h, 25000); try { MessageDigest m = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[1 << 17]; int n; while ((n = in.read(b)) >= 0) { if (n == 0) continue; m.update(b, 0, n); l.slowly(b.clone(), n); } l.put(Knit.o("end", 1, "sha", Knit.hex(m.digest()))); l.patience(120000); JSONObject a = l.answer(); if (!a.optBoolean("ok")) throw new IOException(a.optString("say", "It did not arrive.")); return true; } finally { l.closeNow(); } }
    }
    static String mime(String name, String given) { if (given != null && !given.isEmpty()) return given; int dot = name.lastIndexOf('.'); String x = dot < 0 ? null : android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substring(dot + 1).toLowerCase(Locale.ROOT)); return x == null ? "application/octet-stream" : x; }

    /** Where a file goes on this phone. It is only visible once it has arrived whole. */
    private static final class Place {
        final Context c; final String name, mime; Uri u; File f, last; private OutputStream o; private final MessageDigest h = MessageDigest.getInstance("SHA-256");
        Place(Context c, String name0, String mime0, String folder, boolean over, long size) throws Exception {
            this.c = c; ContentResolver r = c.getContentResolver(); String n = name0.replaceAll("[/\\\\\\x00-\\x1f]", "_").replaceFirst("^\\.+", ""); name = n.isEmpty() ? "file" : n; mime = mime(name, mime0);
            if (folder != null && folder.startsWith("/")) { File d = Disk.ok(c, folder), g = new File(d, name); last = over && g.isFile() ? g : Disk.free(d, name); if (d.getUsableSpace() < size) throw new IOException("space"); f = new File(d, last.getName() + ".part"); o = new FileOutputStream(f); }
            else if (folder != null && !folder.isEmpty()) { u = DocumentsContract.createDocument(r, Shared.allowed(c, folder), mime, name); if (u == null) throw new IOException("no place"); o = r.openOutputStream(u); }
            else if (Build.VERSION.SDK_INT >= 29) { ContentValues v = new ContentValues(); v.put(MediaStore.MediaColumns.DISPLAY_NAME, name); v.put(MediaStore.MediaColumns.MIME_TYPE, mime); v.put(MediaStore.MediaColumns.RELATIVE_PATH, "Download/Knit"); v.put(MediaStore.MediaColumns.IS_PENDING, 1); u = r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v); if (u == null) throw new IOException("no place"); o = r.openOutputStream(u); }
            else { File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "Knit"); if (!dir.isDirectory() && !dir.mkdirs()) dir = c.getExternalFilesDir(null); f = new File(dir, name); for (int i = 2; f.exists(); i++) { int d = name.lastIndexOf('.'); f = new File(dir, d < 0 ? name + " (" + i + ")" : name.substring(0, d) + " (" + i + ")" + name.substring(d)); } o = new FileOutputStream(f); }
        }
        void add(byte[] d) throws IOException { o.write(d); h.update(d); }
        /** False if it is damaged; then nothing is left of it. */
        boolean end(String sha, boolean store) throws IOException { o.close(); o = null; if (!Knit.hex(h.digest()).equals(sha)) { gone(); return false; } if (last != null) { if (!f.renameTo(last)) { gone(); return false; } f = last; } if (f != null) android.media.MediaScannerConnection.scanFile(c, new String[] {f.getPath()}, null, null); else if (store) { ContentValues v = new ContentValues(); v.put(MediaStore.MediaColumns.IS_PENDING, 0); try { c.getContentResolver().update(u, v, null, null); }
                catch (IllegalStateException | android.database.sqlite.SQLiteException e) { int d = name.lastIndexOf('.'); String t = " " + new java.text.SimpleDateFormat("yyyy-MM-dd HH.mm.ss.SSS", Locale.ROOT).format(new java.util.Date()); v.put(MediaStore.MediaColumns.DISPLAY_NAME, d < 1 ? name + t : name.substring(0, d) + t + name.substring(d)); c.getContentResolver().update(u, v, null, null); /* Android allows 32 of one name */ } } return true; }
        void gone() { try { if (o != null) o.close(); if (f != null) f.delete(); else if (u != null && DocumentsContract.isDocumentUri(c, u)) DocumentsContract.deleteDocument(c.getContentResolver(), u); else if (u != null) c.getContentResolver().delete(u, null, null); } catch (IOException | RuntimeException e) { Log.w("Knit", "gone", e); } }
    }
    private static boolean space(Context c, long size) { return new android.os.StatFs(c.getFilesDir().getPath()).getAvailableBytes() > size + (100 << 20); }
    static Intent open(Uri u, String mime, String app, JSONObject extra) {
        Intent i = u == null ? new Intent(android.app.DownloadManager.ACTION_VIEW_DOWNLOADS) : new Intent(Intent.ACTION_VIEW).setDataAndType(u, mime).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); if (app != null && !app.isEmpty()) i.setPackage(app); if (extra != null) for (java.util.Iterator<String> x = extra.keys(); x.hasNext(); ) { String n = x.next(); Object v = extra.opt(n); if (v instanceof Integer || v instanceof Long) i.putExtra(n, ((Number) v).intValue()); else if (v instanceof Number) i.putExtra(n, ((Number) v).doubleValue()); else i.putExtra(n, String.valueOf(v)); } return i;
    }

    /** The last sixty, for the inbox. */
    private static synchronized void kept(Knit k, String name, String mime, Uri u, String from) { try { org.json.JSONArray a = new org.json.JSONArray(k.p.getString("got", "[]")), b = new org.json.JSONArray().put(Knit.o("name", name, "mime", mime, "uri", u.toString(), "from", from, "at", System.currentTimeMillis() / 1000)); for (int i = 0; i < Math.min(59, a.length()); i++) b.put(a.get(i)); k.p.edit().putString("got", b.toString()).apply(); k.changed(); } catch (org.json.JSONException e) { k.p.edit().remove("got").apply(); } }
    /** Another device sends one file here. */
    static void take(Knit k, JSONObject m) {
        k.work.execute(() -> { Context c = k.c; Line l = null; Place p = null; try { l = k.open(Knit.o("ch", "take", "sid", m.getString("sid")), 60000); if (!m.optString("folder").startsWith("/") && !space(c, m.optLong("size"))) { l.put(Knit.o("ok", false, "say", "There is not enough space on " + k.name() + ".")); l.close(); l = null; return; } String folder = m.optString("folder"); p = new Place(c, m.optString("name", "file"), m.optString("mime"), folder, m.has("over"), m.optLong("size")); boolean good = false; while (true) { Line.Frame x = l.get(); if (x.d != null) p.add(x.d); else if (x.o != null && x.o.has("end")) { good = p.end(x.o.optString("sha"), folder.isEmpty()); break; } else if (x.o != null) { break; } } if (!good) throw new IOException("damaged");
            l.put(Knit.o("ok", true, "say", p.last != null ? p.last.getName() : p.name)); l.close(); l = null; if (m.has("quiet") || m.has("over")) { p = null; return; } int count = m.optInt("count", 1); Uri u = p.u; kept(k, p.name, p.mime, u != null ? u : Uri.fromFile(p.f), m.optString("who")); if (m.optBoolean("clip") && u != null) { c.getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newUri(c.getContentResolver(), p.name, u)); Keep.knock(c, "In your clipboard", p.name, null); } else if (m.has("app")) Keep.front(c, open(u, p.mime, m.optString("app"), m.optJSONObject("extra")), "Go on reading here", p.name); else if (m.optInt("left") == 0) Keep.knock(c, m.optString("who", "A device") + (count > 1 ? " sent " + count + " files" : " sent a file"), count > 1 ? folder.isEmpty() ? "In Downloads/Knit" : "Tap to see" : p.name, open(count > 1 ? null : u, p.mime, null, null)); p = null; } catch (Exception e) { Log.w("Knit", "take", e); if (l != null) { l.put(Knit.o("ok", false, "say", e instanceof SecurityException ? "That folder is not shared." : "space".equals(e.getMessage()) || String.valueOf(e.getMessage()).contains("ENOSPC") ? "There is not enough space there." : String.valueOf(e.getMessage()).contains("EFBIG") ? "One file is larger than 4 GB, and that drive (FAT32) cannot hold it." : "It did not arrive whole.")); l.close(); } } finally { if (p != null) p.gone(); } });
    }
    /** Another device reads a file of this one, from any place in it. */
    static void read(Knit k, Uri u, long from, String sid) {
        k.work.execute(() -> { Line l = null; try { l = k.open(Knit.o("ch", "take", "sid", sid), 60000); try (android.os.ParcelFileDescriptor f = k.c.getContentResolver().openFileDescriptor(u, "r"); java.io.FileInputStream in = new java.io.FileInputStream(f.getFileDescriptor())) { long size = f.getStatSize(); if (from > 0) in.getChannel().position(from); String name = u.getLastPathSegment() == null ? "file" : new File(u.getLastPathSegment()).getName(); l.put(Knit.o("ok", true, "size", size, "name", name, "mime", mime(name, "file".equals(u.getScheme()) ? null : k.c.getContentResolver().getType(u)))); MessageDigest h = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[1 << 17]; int n; while ((n = in.read(b)) >= 0) { h.update(b, 0, n); l.slowly(b.clone(), n); } l.put(Knit.o("end", 1, "sha", Knit.hex(h.digest()))); l.answer(); } } catch (Exception e) { Log.i("Knit", "read: " + e); if (l != null && !l.shut()) { l.put(Knit.o("ok", false, "say", "The file cannot be read.")); l.close(); l = null; } } finally { if (l != null) l.closeNow(); } });
    }
    interface Got { void now(Uri u, String mime, String why); }
    interface Way { void now(long done, long size); }
    /** Fetches a file of the laptop. progress may be null. Returns something that stops it. */
    static Runnable get(Knit k, String of, String path, Way way, Got got) {
        Line[] line = {null}; boolean[] stop = {false}; k.work.execute(() -> { Place p = null; String why = "It did not arrive whole."; Uri u = null; String mime = null; try { Line l = line[0] = k.open(Knit.o("ch", "get", "of", of, "path", path), 120000); JSONObject h = l.first; long size = h.optLong("size"), done = 0, last = 0; if (!space(k.c, size)) throw new IOException("There is not enough space on this device."); p = new Place(k.c, h.optString("name", "file"), h.optString("mime"), null, false, size); while (true) { Line.Frame x = l.get(); if (x.d != null) { p.add(x.d); done += x.d.length; long now = System.currentTimeMillis(), d = done; if (way != null && now - last > 200) { last = now; k.main.post(() -> way.now(d, size)); } } else if (x.o != null && x.o.has("end")) { if (!p.end(x.o.optString("sha"), true)) throw new IOException("damaged"); l.put(Knit.o("ok", true)); l.close(); break; } else if (x.o != null && !x.o.optBoolean("ok", true)) throw new IOException(x.o.optString("say")); } u = p.u != null ? p.u : Uri.fromFile(p.f); mime = p.mime; kept(k, p.name, p.mime, u, k.laptop()); p = null; why = null; } catch (Exception e) { Log.w("Knit", "get", e); if (e.getMessage() != null && e.getMessage().contains(" ") && !(e instanceof java.net.SocketException)) why = e.getMessage(); if (line[0] != null) line[0].closeNow(); } finally { if (p != null) p.gone(); } Uri a = u; String b = mime, w = stop[0] ? "Stopped" : why; k.main.post(() -> got.now(a, b, w)); });
        return () -> { stop[0] = true; Line l = line[0]; if (l != null) l.closeNow(); };
    }
}

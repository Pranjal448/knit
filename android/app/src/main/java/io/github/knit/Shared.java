package io.github.knit;

import android.content.ContentResolver;
import android.content.Context;
import android.content.UriPermission;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Point;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The folders of this phone that its owner has shared with the other devices. Android itself keeps everything else shut. */
final class Shared {
    static List<Uri> roots(Context c) { List<Uri> l = new ArrayList<>(); for (UriPermission p : c.getContentResolver().getPersistedUriPermissions()) if (p.isReadPermission() && DocumentsContract.isTreeUri(p.getUri())) l.add(DocumentsContract.buildDocumentUriUsingTree(p.getUri(), DocumentsContract.getTreeDocumentId(p.getUri()))); return l; }
    /** Only something below a shared folder. */
    static Uri allowed(Context c, String path) { Uri u = Uri.parse(path); if (!"content".equals(u.getScheme()) || !DocumentsContract.isTreeUri(u)) throw new SecurityException("not shared"); for (UriPermission p : c.getContentResolver().getPersistedUriPermissions()) if (u.getAuthority().equals(p.getUri().getAuthority()) && DocumentsContract.isTreeUri(p.getUri()) && DocumentsContract.getTreeDocumentId(p.getUri()).equals(DocumentsContract.getTreeDocumentId(u))) return u; throw new SecurityException("not shared"); }
    private static final String[] WHAT = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_SIZE, Document.COLUMN_LAST_MODIFIED, Document.COLUMN_MIME_TYPE};
    private static JSONObject row(Uri at, Cursor q) { boolean dir = Document.MIME_TYPE_DIR.equals(q.getString(4)); return Knit.o("path", DocumentsContract.buildDocumentUriUsingTree(at, q.getString(0)).toString(), "name", q.getString(1) == null ? "?" : q.getString(1), "dir", dir, "size", q.getLong(2), "when", q.getLong(3) / 1000, "mime", dir ? "" : q.getString(4)); }
    private static JSONObject about(Context c, Uri u) { try (Cursor q = c.getContentResolver().query(u, WHAT, null, null, null)) { return q != null && q.moveToFirst() ? row(u, q) : null; } catch (RuntimeException e) { return null; } }
    private static List<JSONObject> below(Context c, Uri u) { List<JSONObject> l = new ArrayList<>(); try (Cursor q = c.getContentResolver().query(DocumentsContract.buildChildDocumentsUriUsingTree(u, DocumentsContract.getDocumentId(u)), WHAT, null, null, null)) { while (q != null && q.moveToNext() && l.size() < 5000) l.add(row(u, q)); } l.sort((a, b) -> a.optBoolean("dir") != b.optBoolean("dir") ? a.optBoolean("dir") ? -1 : 1 : a.optString("name").compareToIgnoreCase(b.optString("name"))); return l; }
    private static void find(Context c, Uri u, String[] w, JSONArray out, long end) { for (JSONObject o : below(c, u)) { if (out.length() >= 200 || System.currentTimeMillis() > end) return; String n = o.optString("name").toLowerCase(Locale.ROOT); boolean all = true; for (String x : w) all &= n.contains(x); if (all) out.put(o); if (o.optBoolean("dir")) find(c, Uri.parse(o.optString("path")), w, out, end); } }

    static void act(Knit k, String act, JSONObject v, Knit.Data done) {
        k.work.execute(() -> { boolean ok = true; String say = ""; Object d = null; Context c = k.c; ContentResolver r = c.getContentResolver(); try { String path = v.optString("path"); boolean disk = path.startsWith("/"); switch (act) {
            case "ls": { JSONArray a = new JSONArray(); if (path.isEmpty()) { Disk.roots(c, a); for (Uri u : roots(c)) { JSONObject o = about(c, u); if (o != null) a.put(o.put("root", true)); } if (a.length() == 0) say = "No folder is shared. On " + k.name() + ": Knit, Settings, \"Shared folders\"."; } else if (disk) for (java.io.File f : Disk.below(Disk.ok(c, path))) a.put(Disk.about(f)); else for (JSONObject o : below(c, allowed(c, path))) a.put(o); d = a; break; }
            case "find": { JSONArray a = new JSONArray(); String[] w = v.optString("words").toLowerCase(Locale.ROOT).trim().split("\\s+"); long end = System.currentTimeMillis() + 6000; if (path.isEmpty()) { Disk.find(c, w, a, end); for (Uri u : roots(c)) find(c, u, w, a, end); } else if (disk) Disk.find(c, Disk.ok(c, path), w, a, end); else find(c, allowed(c, path), w, a, end); d = a; break; }
            case "mkdir": { if (disk) { d = Disk.mkdir(c, path, v.optString("name")); say = "The folder is there"; break; } Uri u = DocumentsContract.createDocument(r, allowed(c, path), Document.MIME_TYPE_DIR, v.optString("name")); ok = u != null; say = ok ? "The folder is there" : "That did not work."; d = u == null ? null : u.toString(); break; }
            case "rename": { if (disk) { d = Disk.rename(c, path, v.optString("name")); say = "Renamed"; break; } Uri u = DocumentsContract.renameDocument(r, allowed(c, path), v.optString("name").replace('/', '_')); say = "Renamed"; d = u == null ? path : u.toString(); break; }
            case "move": { if (disk) { ok = Disk.move(c, path, v.optString("to")); say = "Moved"; break; } Uri u = allowed(c, path), to = allowed(c, v.optString("to")); DocumentsContract.Path p = DocumentsContract.findDocumentPath(r, u); List<String> l = p == null ? null : p.getPath(); if (l == null || l.size() < 2) throw new FileNotFoundException(); Uri x = DocumentsContract.moveDocument(r, u, DocumentsContract.buildDocumentUriUsingTree(u, l.get(l.size() - 2)), to); ok = x != null; say = "Moved"; break; }
            case "trash": for (Uri x : roots(c)) if (x.toString().equals(path)) throw new SecurityException(); ok = disk ? Disk.trash(c, path) : DocumentsContract.deleteDocument(r, allowed(c, path)); say = "Deleted. Phones have no bin."; break;
            case "small": { Bitmap b = disk ? Disk.small(c, path) : DocumentsContract.getDocumentThumbnail(r, allowed(c, path), new Point(256, 256), null); ok = b != null; if (ok) { ByteArrayOutputStream o = new ByteArrayOutputStream(); b.compress(Bitmap.CompressFormat.JPEG, 80, o); d = Base64.encodeToString(o.toByteArray(), Base64.NO_WRAP); } break; }
            case "fetch": Files.send(c, v.optString("for", "laptop"), List.of(disk ? Uri.fromFile(Disk.ok(c, path)) : allowed(c, path)), v.has("folder") ? v.optString("folder") : null, v.has("haul") ? Knit.o("haul", v.optString("haul")) : null); say = "It is on its way"; break;
            case "read": Files.read(k, disk ? Uri.fromFile(Disk.ok(c, path)) : allowed(c, path), v.optLong("from"), v.optString("sid")); break;
            default: ok = false; say = "This app is too old for that."; } } catch (SecurityException e) { ok = false; say = "That lies outside the shared folders."; } catch (java.io.IOException | JSONException | RuntimeException e) { ok = false; say = "That did not work on " + k.name() + "."; android.util.Log.w("Knit", "shared", e); } boolean y = ok; String s = say; Object x = d; k.main.post(() -> done.now(y, s, x)); });
    }
}

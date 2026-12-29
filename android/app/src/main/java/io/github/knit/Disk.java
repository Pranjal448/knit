package io.github.knit;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.media.MediaScannerConnection;
import android.os.Build;
import android.os.Environment;
import android.os.storage.StorageManager;
import android.os.storage.StorageVolume;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** The whole storage of this phone, its card, and a USB stick that is plugged into it. Only if its owner has switched that on, here and in Android. */
final class Disk {
    static boolean can(Context c) { return Build.VERSION.SDK_INT >= 30 ? Environment.isExternalStorageManager() : c.checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED; }
    static boolean on(Context c) { return Knit.of(c).p.getBoolean("whole", false) && can(c); }
    private static final class Root { File at; String name; boolean out; }
    private static List<Root> volumes(Context c) {
        List<Root> l = new ArrayList<>(); if (!on(c)) return l; if (Build.VERSION.SDK_INT < 30) { Root r = new Root(); r.at = Environment.getExternalStorageDirectory(); r.name = "Whole storage"; l.add(r); return l; }
        for (StorageVolume v : c.getSystemService(StorageManager.class).getStorageVolumes()) { File f = v.getDirectory(); if (f == null || !Environment.MEDIA_MOUNTED.equals(v.getState()) && !Environment.MEDIA_MOUNTED_READ_ONLY.equals(v.getState())) continue; Root r = new Root(); r.at = f; r.out = v.isRemovable(); r.name = v.isPrimary() ? "Whole storage" : v.getDescription(c); l.add(r); } return l;
    }
    static JSONObject about(File f) { boolean d = f.isDirectory(); String m = d ? "" : Files.mime(f.getName(), null); return Knit.o("path", f.getPath(), "name", f.getName(), "dir", d, "size", d ? 0 : f.length(), "when", f.lastModified() / 1000, "mime", m.equals("application/octet-stream") ? "" : m); }
    static void roots(Context c, JSONArray a) { for (Root r : volumes(c)) try { a.put(about(r.at).put("name", r.name).put("root", true).put("kind", r.out ? "drive" : "folder").put("free", r.at.getUsableSpace()).put("space", r.at.getTotalSpace())); } catch (org.json.JSONException e) { throw new IllegalStateException(e); } }
    /** Only below the storage, and nothing that is hidden there. */
    static File ok(Context c, String path) throws IOException {
        File f = new File(path).getCanonicalFile(); for (Root r : volumes(c)) { String q = r.at.getCanonicalPath(); if (f.getPath().equals(q)) return f; if (f.getPath().startsWith(q + "/") && !f.getPath().substring(q.length()).contains("/.")) return f; } throw new SecurityException("not shared");
    }
    private static boolean root(Context c, File f) throws IOException { for (Root r : volumes(c)) if (r.at.getCanonicalFile().equals(f)) return true; return false; }
    static List<File> below(File d) { File[] l = d.listFiles((x, n) -> !n.startsWith(".") && !n.endsWith(".part")); List<File> a = l == null ? new ArrayList<>() : new ArrayList<>(Arrays.asList(l)); a.sort((x, y) -> x.isDirectory() != y.isDirectory() ? x.isDirectory() ? -1 : 1 : x.getName().compareToIgnoreCase(y.getName())); return a.size() > 5000 ? a.subList(0, 5000) : a; }
    static void find(Context c, File d, String[] w, JSONArray out, long end) { for (File f : below(d)) { if (out.length() >= 200 || System.currentTimeMillis() > end) return; String n = f.getName().toLowerCase(Locale.ROOT); boolean all = true; for (String x : w) all &= n.contains(x); if (all) out.put(about(f)); if (f.isDirectory()) find(c, f, w, out, end); } }
    static void find(Context c, String[] w, JSONArray out, long end) { for (Root r : volumes(c)) find(c, r.at, w, out, end); }
    static String clean(String n) { n = n.replaceAll("[/\\\\\\x00-\\x1f]", "_").replaceFirst("^\\.+", "").trim(); return n.isEmpty() ? "file" : n; }
    /** A name that is not taken. */
    static File free(File d, String name) { String n = clean(name); File f = new File(d, n); int p = n.lastIndexOf('.'); for (int i = 2; f.exists(); i++) f = new File(d, p < 1 ? n + " (" + i + ")" : n.substring(0, p) + " (" + i + ")" + n.substring(p)); return f; }
    static String mkdir(Context c, String in, String name) throws IOException { File f = free(ok(c, in), name); if (!f.mkdir()) throw new FileNotFoundException(); return f.getPath(); }
    static String rename(Context c, String path, String to) throws IOException { File f = ok(c, path), g = new File(f.getParentFile(), clean(to)); if (root(c, f)) throw new SecurityException(); if (g.exists() || !f.renameTo(g)) throw new FileNotFoundException(); seen(c, f, g); return g.getPath(); }
    static boolean move(Context c, String path, String to) throws IOException { File f = ok(c, path), d = ok(c, to), g = free(d, f.getName()); if (root(c, f) || (d.getPath() + "/").startsWith(f.getPath() + "/")) throw new SecurityException(); if (!f.renameTo(g)) { copy(f, g); wipe(f); } seen(c, f, g); return true; }
    private static void copy(File f, File g) throws IOException { if (f.isDirectory()) { if (!g.mkdir()) throw new IOException("mkdir"); File[] l = f.listFiles(); if (l != null) for (File x : l) copy(x, new File(g, x.getName())); } else java.nio.file.Files.copy(f.toPath(), g.toPath(), java.nio.file.StandardCopyOption.COPY_ATTRIBUTES); }
    /** Links are taken away, not followed. */
    private static boolean wipe(File f) { if (!java.nio.file.Files.isSymbolicLink(f.toPath())) { File[] l = f.listFiles(); if (l != null) for (File x : l) wipe(x); } return f.delete(); }
    static boolean trash(Context c, String path) throws IOException { File f = ok(c, path); if (root(c, f)) throw new SecurityException(); boolean y = wipe(f); seen(c, f); return y; }
    /** The gallery and other apps hear of it. */
    static void seen(Context c, File... l) { String[] p = new String[l.length]; for (int i = 0; i < l.length; i++) p[i] = l[i].getPath(); MediaScannerConnection.scanFile(c, p, null, null); }
    static Bitmap small(Context c, String path) throws IOException { if (Build.VERSION.SDK_INT < 29) return null; File f = ok(c, path); android.util.Size s = new android.util.Size(256, 256); return Files.mime(f.getName(), null).startsWith("video/") ? android.media.ThumbnailUtils.createVideoThumbnail(f, s, null) : android.media.ThumbnailUtils.createImageThumbnail(f, s, null); }
}

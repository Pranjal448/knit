package io.github.knit;

import com.google.zxing.*;
import com.google.zxing.common.GlobalHistogramBinarizer;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.multi.GenericMultipleBarcodeReader;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Finds codes in a grey picture. No Android in here, so it can be tested on a computer. */
final class Read {
    static final class Hit { final String text; final BarcodeFormat kind; final float[] at; Hit(String t, BarcodeFormat k, float[] a) { text = t; kind = k; at = a; } }
    /** Grey picture, one byte a point, without gaps. */
    static final class Grey {
        final byte[] d; final int w, h; Grey(byte[] d, int w, int h) { this.d = d; this.w = w; this.h = h; }
        Grey half() { int a = w / 2, b = h / 2; byte[] o = new byte[a * b]; for (int y = 0; y < b; y++) { int r = 2 * y * w; for (int x = 0; x < a; x++, r += 2) o[y * a + x] = (byte) (((d[r] & 255) + (d[r + 1] & 255) + (d[r + w] & 255) + (d[r + w + 1] & 255)) >> 2); } return new Grey(o, a, b); }
        Grey cut(int x0, int y0, int a, int b) { byte[] o = new byte[a * b]; for (int y = 0; y < b; y++) System.arraycopy(d, (y0 + y) * w + x0, o, y * a, a); return new Grey(o, a, b); }
        Grey twice() { int a = w * 2, b = h * 2; byte[] o = new byte[a * b]; for (int y = 0; y < b; y++) { float fy = Math.max(0, Math.min(h - 1.001f, (y - .5f) / 2)); int iy = (int) fy; float ty = fy - iy; for (int x = 0; x < a; x++) { float fx = Math.max(0, Math.min(w - 1.001f, (x - .5f) / 2)); int ix = (int) fx; float tx = fx - ix; int p = iy * w + ix, r = Math.min(ix + 1, w - 1) - ix, u = iy + 1 < h ? w : 0; float v = ((d[p] & 255) * (1 - tx) + (d[p + r] & 255) * tx) * (1 - ty) + ((d[p + u] & 255) * (1 - tx) + (d[p + u + r] & 255) * tx) * ty; o[y * a + x] = (byte) (int) (v + .5f); } } return new Grey(o, a, b); }
        Grey turned() { byte[] o = new byte[w * h]; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) o[(w - 1 - x) * h + y] = d[y * w + x]; return new Grey(o, h, w); }
        /** Slanted by an angle, same size: for striped codes held askew. */
        Grey askew(double deg) { double c = Math.cos(Math.toRadians(deg)), s = Math.sin(Math.toRadians(deg)); byte[] o = new byte[w * h]; float mx = w / 2f, my = h / 2f; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int a = (int) (mx + (x - mx) * c + (y - my) * s), b = (int) (my - (x - mx) * s + (y - my) * c); o[y * w + x] = a >= 0 && b >= 0 && a < w && b < h ? d[b * w + a] : (byte) 200; } return new Grey(o, w, h); }
        Grey soft() { byte[] o = new byte[w * h]; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int s = 0, n = 0; for (int j = Math.max(0, y - 1); j <= Math.min(h - 1, y + 1); j++) for (int i = Math.max(0, x - 1); i <= Math.min(w - 1, x + 1); i++) { s += d[j * w + i] & 255; n++; } o[y * w + x] = (byte) (s / n); } return new Grey(o, w, h); }
    }
    private static final List<BarcodeFormat> FLAT = List.of(BarcodeFormat.QR_CODE, BarcodeFormat.DATA_MATRIX, BarcodeFormat.AZTEC, BarcodeFormat.PDF_417), STRIPES = List.of(BarcodeFormat.EAN_13, BarcodeFormat.EAN_8, BarcodeFormat.UPC_A, BarcodeFormat.UPC_E, BarcodeFormat.CODE_128, BarcodeFormat.CODE_39, BarcodeFormat.CODE_93, BarcodeFormat.ITF);
    private static Map<DecodeHintType, Object> hints(boolean hard, List<BarcodeFormat> kinds) { Map<DecodeHintType, Object> m = new EnumMap<>(DecodeHintType.class); m.put(DecodeHintType.POSSIBLE_FORMATS, kinds); if (hard) m.put(DecodeHintType.TRY_HARDER, true); return m; }
    private static Hit once(Grey g, boolean dark, boolean smooth, boolean hard, List<BarcodeFormat> kinds, float scale, float dx, float dy) {
        LuminanceSource s = new PlanarYUVLuminanceSource(g.d, g.w, g.h, 0, 0, g.w, g.h, false); if (dark) s = s.invert(); Binarizer b = smooth ? new GlobalHistogramBinarizer(s) : new HybridBinarizer(s); MultiFormatReader r = new MultiFormatReader();
        try { Result x = r.decode(new BinaryBitmap(b), hints(hard, kinds)); if (weak(x)) return null; return new Hit(text(x), x.getBarcodeFormat(), points(x, scale, dx, dy)); } catch (ReaderException | RuntimeException e) { return null; }
    }
    /** Short striped codes without a check digit are often seen where there are none. */
    private static boolean weak(Result x) { String t = x.getText(); if (t == null || t.isEmpty()) return true; switch (x.getBarcodeFormat()) { case ITF: return t.length() < 8; case CODE_39: case CODE_93: return t.length() < 4; default: return false; } }
    private static String text(Result x) { return x.getText(); }
    private static float[] points(Result x, float scale, float dx, float dy) { ResultPoint[] p = x.getResultPoints(); if (p == null) return new float[0]; float[] o = new float[p.length * 2]; int n = 0; for (ResultPoint q : p) if (q != null) { o[n++] = q.getX() * scale + dx; o[n++] = q.getY() * scale + dy; } return java.util.Arrays.copyOf(o, n); }

    /** Rare square codes are only seen when they stand straight, so the middle is turned in steps. */
    private static final List<BarcodeFormat> SQUARE = List.of(BarcodeFormat.DATA_MATRIX, BarcodeFormat.AZTEC); static final int ROUND = 12;
    /** One picture of the camera: QR first, then one of the other ways, which take turns. `turn` counts up; all ways come by about once a second. */
    static Hit live(Grey g, int turn) {
        Grey h = g.half(); Hit f = once(h, false, false, turn % 2 == 1, FLAT, 2, 0, 0); if (f != null) return f; int side = Math.min(g.w, g.h), x = (g.w - side) / 2, y = (g.h - side) / 2, k = turn % ROUND;
        switch (k) {
            case 0: case 6: return once(h, false, false, true, STRIPES, 2, 0, 0);
            case 3: case 9: return back(once(h.turned(), false, false, true, STRIPES, 1, 0, 0), g);
            case 1: return once(g.cut(x, y, side, side), false, false, false, FLAT, 1, x, y);
            case 2: return once(h, true, false, false, FLAT, 2, 0, 0);
            case 4: { int s = side / 2; return once(g.cut((g.w - s) / 2, (g.h - s) / 2, s, s).twice(), false, true, false, FLAT, .5f, (g.w - s) / 2f, (g.h - s) / 2f); }
            case 7: return once(h, false, true, false, FLAT, 2, 0, 0);
            default: { int[] a = {0, 0, 0, 0, 0, 15, 0, 0, 30, 0, 45, 60}; return askew(h, a[k]); }
        }
    }
    private static Hit askew(Grey h, int deg) { int s = Math.min(h.w, h.h); Grey c = h.cut((h.w - s) / 2, (h.h - s) / 2, s, s); Hit r = once(c.askew(deg), false, false, false, SQUARE, 1, 0, 0); if (r == null) r = once(c.askew(deg == 15 ? 75 : -deg / 2), false, false, false, SQUARE, 1, 0, 0); return r == null ? null : new Hit(r.text, r.kind, new float[0]); }
    private static Hit back(Hit r, Grey g) { if (r == null) return null; for (int i = 0; i + 1 < r.at.length; i += 2) { float a = r.at[i], b = r.at[i + 1]; r.at[i] = g.w - 1 - 2 * b; r.at[i + 1] = 2 * a; } return r; }
    /** All codes in a still picture; takes its time. */
    static List<Hit> all(Grey g) {
        Map<String, Hit> out = new LinkedHashMap<>(); List<Grey> sizes = new ArrayList<>(); List<Float> scale = new ArrayList<>(); Grey x = g; float f = 1; while (Math.max(x.w, x.h) > 2600) { x = x.half(); f *= 2; } sizes.add(x); scale.add(f); while (Math.max(x.w, x.h) > 700) { x = x.half(); f *= 2; sizes.add(0, x); scale.add(0, f); } if (Math.max(g.w, g.h) < 900) { sizes.add(g.twice()); scale.add(.5f); }
        for (int i = 0; i < sizes.size(); i++) many(sizes.get(i), scale.get(i), out); if (!out.isEmpty()) return new ArrayList<>(out.values());
        for (int i = 0; i < sizes.size(); i++) { Grey s = sizes.get(i); float k = scale.get(i); for (boolean smooth : new boolean[] {false, true}) for (boolean dark : new boolean[] {false, true}) add(out, once(s, dark, smooth, true, FLAT, k, 0, 0)); if (out.isEmpty()) { add(out, once(s.soft(), false, false, true, FLAT, k, 0, 0)); add(out, once(s, false, false, true, STRIPES, k, 0, 0)); add(out, once(s.turned(), false, false, true, STRIPES, k, 0, 0)); } if (!out.isEmpty()) break; }
        if (out.isEmpty()) { Grey s = sizes.get(0); for (double a : new double[] {-20, 20, -40, 40, 60, -60, 15, 30, 45, 75}) { add(out, once(s.askew(a), false, false, true, STRIPES, scale.get(0), 0, 0)); add(out, once(s.askew(a), false, false, false, SQUARE, scale.get(0), 0, 0)); if (!out.isEmpty()) break; } }
        if (out.isEmpty()) for (int n = 2; n <= 3 && out.isEmpty(); n++) { Grey s = sizes.get(sizes.size() - 1); int a = s.w * 2 / (n + 1), b = s.h * 2 / (n + 1); for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { Grey c = s.cut(i * (s.w - a) / Math.max(1, n - 1), j * (s.h - b) / Math.max(1, n - 1), a, b); add(out, once(c, false, false, true, FLAT, 1, 0, 0)); if (Math.max(a, b) < 1300) add(out, once(c.twice(), false, true, true, FLAT, 1, 0, 0)); } }
        return new ArrayList<>(out.values());
    }
    private static void add(Map<String, Hit> m, Hit h) { if (h != null) m.putIfAbsent(h.text, h); }
    private static void many(Grey g, float k, Map<String, Hit> out) {
        LuminanceSource s = new PlanarYUVLuminanceSource(g.d, g.w, g.h, 0, 0, g.w, g.h, false); MultiFormatReader r = new MultiFormatReader();
        try { for (Result x : new com.google.zxing.multi.qrcode.QRCodeMultiReader().decodeMultiple(new BinaryBitmap(new HybridBinarizer(s)), hints(true, FLAT))) if (!weak(x)) add(out, new Hit(text(x), x.getBarcodeFormat(), points(x, k, 0, 0))); } catch (ReaderException | RuntimeException e) { }
        r.setHints(hints(false, FLAT)); if (out.isEmpty()) try { for (Result x : new GenericMultipleBarcodeReader(r).decodeMultiple(new BinaryBitmap(new HybridBinarizer(s)))) if (!weak(x)) add(out, new Hit(text(x), x.getBarcodeFormat(), points(x, k, 0, 0))); } catch (ReaderException | RuntimeException e) { }
    }
}

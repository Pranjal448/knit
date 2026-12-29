package io.github.knit;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
/** Feeds a recording to the terminal and prints the page. Args: file width height [chunk] */
public final class VtTest {
    public static void main(String[] a) throws Exception {
        byte[] d = Files.readAllBytes(Path.of(a[0])); int w = Integer.parseInt(a[1]), h = Integer.parseInt(a[2]), n = a.length > 3 ? Integer.parseInt(a[3]) : 4096; StringBuilder ans = new StringBuilder(); Vt v = new Vt(w, h, new Vt.Out() { public void answer(String s) { ans.append(s); } public void title(String s) { ans.append("T:" + s); } public void bell() { } public void copy(String s) { } });
        long t = System.nanoTime(); for (int i = 0; i < d.length; i += n) { byte[] c = java.util.Arrays.copyOfRange(d, i, Math.min(d.length, i + n)); v.write(c, c.length); } System.err.printf("%.0f ms, %d bytes, cursor %d,%d, past %d, says %s%n", (System.nanoTime() - t) / 1e6, d.length, v.x, v.y, v.past.size(), ans.toString().replace("\u001b", "^["));
        StringBuilder o = new StringBuilder(); for (int y = 0; y < h; y++) { Vt.Row r = v.rows[y]; StringBuilder l = new StringBuilder(); for (int x = 0; x < w; x++) if ((r.m[x] & Vt.TAIL) == 0) Vt.put(l, r.c[x]); o.append(l.toString().stripTrailing()); o.append("\n"); } System.out.write(o.toString().getBytes(StandardCharsets.UTF_8)); System.out.flush();
    }
}

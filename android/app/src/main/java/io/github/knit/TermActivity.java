package io.github.knit;

import android.annotation.SuppressLint;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.view.GestureDetector;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.ScaleGestureDetector;
import android.view.View;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/** A terminal of the laptop. It goes on there when this page is left, and is found again. */
public final class TermActivity extends Dark {
    private Vt vt; private Page view; private Keys keys; private volatile Line line; private volatile int round; private int shell; private boolean alive;
    @Override protected void onCreate(Bundle b) {
        begin(b, "Terminal", false); shell = b != null ? b.getInt("shell") : getIntent().getIntExtra("shell", 0); put(R.drawable.i_plus, "New terminal", () -> { shell = -1; connect(); }); put(R.drawable.i_terminal, "Open terminals", this::list); put(R.drawable.i_copy, "Paste", this::paste); put(R.drawable.i_keyboard, "Keyboard", () -> { if (keys.getVisibility() == View.VISIBLE) keys.shut(); else keys.open(); }); put(R.drawable.i_dots, "More", this::more);
        vt = blank(); view = new Page(this); page.addView(view, Ui.rest()); keys = new Keys(this, ui, false, this::typed); page.addView(keys, new android.widget.LinearLayout.LayoutParams(-1, -2)); view.post(() -> keys.open());
    }
    private Vt blank() { return new Vt(80, 24, new Vt.Out() { @Override public void answer(String s) { send(s); } @Override public void title(String s) { runOnUiThread(() -> { title.setTag(s.isEmpty() ? "Terminal" : s); fresh(); }); } @Override public void bell() { view.post(() -> view.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)); } @Override public void copy(String s) { try { String t = new String(Base64.decode(s, Base64.DEFAULT), StandardCharsets.UTF_8); runOnUiThread(() -> toClip(t)); } catch (IllegalArgumentException e) { /* nonsense */ } } }); }
    private void toClip(String t) { getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Terminal", t)); ui.say("Copied", null, null); }
    @Override protected void onSaveInstanceState(Bundle b) { super.onSaveInstanceState(b); b.putInt("shell", shell); }
    @Override protected void onStart() { super.onStart(); alive = true; view.post(this::connect); }
    @Override protected void onStop() { super.onStop(); alive = false; round++; Line l = line; line = null; if (l != null) l.closeNow(); }
    @Override void fresh() { super.fresh(); if (alive && k.on() && line == null && !trying) connect(); }
    private volatile boolean trying;
    private void connect() {
        int me = ++round; Line o = line; line = null; if (o != null) o.closeNow(); trying = true; int want = shell; int w = vt.w, h = vt.h; k.work.execute(() -> { Line l = null; String why = null; try { JSONObject q = Knit.o("ch", "term", "cols", w, "rows", h); if (want > 0) q.put("n", want); else if (want == 0) { /* the newest one that is open, else a new one */ int[] n = {0}; java.util.concurrent.CountDownLatch c = new java.util.concurrent.CountDownLatch(1); k.get("laptop", "shells", null, (ok, s, d) -> { if (d instanceof JSONArray && ((JSONArray) d).length() > 0) n[0] = ((JSONArray) d).optJSONObject(((JSONArray) d).length() - 1).optInt("n"); c.countDown(); }); c.await(6, java.util.concurrent.TimeUnit.SECONDS); if (n[0] > 0) q.put("n", n[0]); } l = k.open(q, 70000); if (me != round) { l.closeNow(); return; } shell = l.first.optInt("n"); vt = blank2(w, h); line = l; trying = false; runOnUiThread(() -> { view.fit(); view.end(); }); while (me == round) { Line.Frame f = l.get(); if (f.d != null) { synchronized (vt) { vt.write(f.d, f.d.length); } view.postInvalidateOnAnimation(); } else if (f.o != null && f.o.has("over")) { why = "over"; break; } } } catch (Exception e) { why = e.getMessage() != null && e.getMessage().contains(" ") && !(e instanceof java.net.SocketException) ? e.getMessage() : "The connection was lost."; android.util.Log.i("Knit", "term: " + e); } finally { if (l != null) l.closeNow(); } if (me != round) return; line = null; trying = false; String s = why; runOnUiThread(() -> { if (!alive) return; if ("over".equals(s)) { shell = 0; ui.say("This terminal has ended.", "New one", () -> { shell = -1; connect(); }); } else if (s != null) ui.say(s, "Again", this::connect); }); });
    }
    private Vt blank2(int w, int h) { Vt v = blank(); v.size(w, h); return v; }
    private void send(String s) { Line l = line; if (l == null) return; byte[] b = s.getBytes(StandardCharsets.UTF_8); l.data(b, b.length); }
    // the keys come as numbers and letters, like for the laptop; here they become what terminals send
    private boolean ctrl, alt, shift;
    private void typed(Object... o) {
        if (o[0].equals("x")) { String s = (String) o[1]; if (ctrl && s.length() == 1) s = String.valueOf((char) (s.toLowerCase(java.util.Locale.ROOT).charAt(0) & 31)); view.end(); send((alt ? "\u001b" : "") + s); return; } if (!o[0].equals("c")) return; int c = (int) o[1]; boolean on = (boolean) o[2]; if (c == 29 || c == 97) { ctrl = on; return; } if (c == 56 || c == 100) { alt = on; return; } if (c == 42 || c == 54) { shift = on; return; } if (!on) return; String s = key(c); if (s != null) { view.end(); send(s); }
    }
    private static final String LOW = "\0\0001234567890-=\0\0qwertyuiop[]\0\0asdfghjkl;'`\0\\zxcvbnm,./", HIGH = "\0\0!@#$%^&*()_+\0\0QWERTYUIOP{}\0\0ASDFGHJKL:\"~\0|ZXCVBNM<>?";
    private String key(int c) {
        int mods = 1 + (shift ? 1 : 0) + (alt ? 2 : 0) + (ctrl ? 4 : 0); String m = mods > 1 ? "1;" + mods : ""; String a = vt.arrows && mods == 1 ? "\u001bO" : "\u001b[" + m; switch (c) { case 1: return "\u001b"; case 14: return (alt ? "\u001b" : "") + "\u007f"; case 15: return shift ? "\u001b[Z" : "\t"; case 28: case 96: return "\r"; case 57: return ctrl ? "\0" : " "; case 103: return a + "A"; case 108: return a + "B"; case 106: return a + "C"; case 105: return a + "D"; case 102: return a + "H"; case 107: return a + "F"; case 111: return "\u001b[3" + (mods > 1 ? ";" + mods : "") + "~"; case 110: return "\u001b[2~"; case 104: return "\u001b[5~"; case 109: return "\u001b[6~"; default: }
        if (c >= 59 && c <= 62 && mods == 1) return "\u001bO" + (char) ('P' + c - 59); if (c >= 59 && c <= 68) return "\u001b[" + new int[] {11, 12, 13, 14, 15, 17, 18, 19, 20, 21}[c - 59] + "~"; if (c == 87) return "\u001b[23~"; if (c == 88) return "\u001b[24~"; if (c < LOW.length() && LOW.charAt(c) > 0) { char x = (shift ? HIGH : LOW).charAt(c); return (alt ? "\u001b" : "") + (ctrl ? (char) (x & 31) : x); } return null;
    }
    private void paste() { ClipData c = getSystemService(ClipboardManager.class).getPrimaryClip(); CharSequence t = c == null || c.getItemCount() == 0 ? null : c.getItemAt(0).coerceToText(this); if (t == null || t.length() == 0) { ui.say("The clipboard is empty.", null, null); return; } String s = t.toString().replace("\r\n", "\r").replace('\n', '\r'); Runnable go = () -> send(vt.paste ? "\u001b[200~" + s.replace("\u001b", "") + "\u001b[201~" : s); if (s.contains("\r") && !vt.paste) ui.ask("Paste several lines?", "Each line would be carried out at once.", "Paste", go); else go.run(); }
    private android.app.Dialog sheet;
    private void list() { k.get("laptop", "shells", null, (ok, s, d) -> { if (!ok || !(d instanceof JSONArray)) { ui.say(s.isEmpty() ? "Not connected right now." : s, null, null); return; } JSONArray a = (JSONArray) d; android.widget.LinearLayout l = ui.column(); for (int i = 0; i < a.length(); i++) { JSONObject o = a.optJSONObject(i); int n = o.optInt("n"); l.addView(ui.line(R.drawable.i_terminal, o.optString("title") + (n == shell ? "  (this one)" : ""), o.optString("now") + ", since " + android.text.format.DateFormat.getTimeFormat(this).format(new java.util.Date(o.optLong("since") * 1000)), () -> { sheet.dismiss(); shell = n; connect(); })); } if (a.length() == 0) l.addView(ui.text("None is open.", 15, ui.colour(R.color.soft), false)); sheet = ui.sheet("Open terminals", l); }); }
    private void more() {
        android.widget.LinearLayout l = ui.column(); l.addView(ui.line(R.drawable.i_text, "Copy everything", null, () -> { sheet.dismiss(); toClip(vt.text(0, 0, vt.w, vt.all() - 1)); })); l.addView(ui.line(R.drawable.i_search, "Search in it", null, () -> { sheet.dismiss(); ui.askWords("Search", "", "Words", "Search", new String[0], view::find); })); l.addView(ui.line(R.drawable.i_bin, "End this terminal", "What runs in it is stopped", () -> { sheet.dismiss(); k.ask("laptop", "shellend", shell, null); })); l.addView(ui.label("Pinch to change the letters. Hold a finger down to mark text. Tap a link to open it.")); sheet = ui.sheet("Terminal", l);
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e) { int c = e.getKeyCode(); if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN) { if (e.getAction() == KeyEvent.ACTION_DOWN) view.zoom(c == KeyEvent.KEYCODE_VOLUME_UP ? 1.08f : 1 / 1.08f); return true; } return keys.key(e) || super.dispatchKeyEvent(e); }

    /** The page itself. */
    @SuppressLint({"ViewConstructor", "ClickableViewAccessibility"}) private final class Page extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); private float cw, ch, base, size; private int up; private float roll; private int sx = -1, sy, ex, ey; private boolean marking; private final GestureDetector g; private final ScaleGestureDetector z; private final Typeface plain = Typeface.MONOSPACE, bold = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD), slant = Typeface.create(Typeface.MONOSPACE, Typeface.ITALIC);
        Page(Context c) {
            super(c); size = k.p.getInt("termsize", 13); letters(); setContentDescription("Terminal"); z = new ScaleGestureDetector(c, new ScaleGestureDetector.SimpleOnScaleGestureListener() { @Override public boolean onScale(ScaleGestureDetector d) { if (Math.abs(d.getScaleFactor() - 1) < .04) return false; zoom(d.getScaleFactor()); return true; } });
            g = new GestureDetector(c, new GestureDetector.SimpleOnGestureListener() { @Override public boolean onDown(MotionEvent e) { return true; } @Override public boolean onScroll(MotionEvent a, MotionEvent e, float dx, float dy) { if (marking || e.getPointerCount() > 1) return false; roll -= dy; int n = (int) (roll / ch); if (n != 0) { roll -= n * ch; wheel(n, e); } return true; } @Override public boolean onFling(MotionEvent a, MotionEvent e, float vx, float vy) { if (!marking && vt.mouse == 0 && !vt.alone) { up = Math.max(0, Math.min(vt.past.size(), up + Math.round(vy / ch / 3))); invalidate(); } return true; } @Override public boolean onSingleTapUp(MotionEvent e) { if (sx >= 0) { sx = -1; invalidate(); return true; } if (!link(e)) keys.open(); return true; } @Override public void onLongPress(MotionEvent e) { marking = true; performHapticFeedback(HapticFeedbackConstants.LONG_PRESS); int x = cx(e), y = cy(e); word(x, y); invalidate(); } });
        }
        private int cx(MotionEvent e) { return Math.max(0, Math.min(vt.w - 1, (int) ((e.getX() - pad()) / cw))); } private int cy(MotionEvent e) { return first() + Math.max(0, Math.min(vt.h - 1, (int) (e.getY() / ch))); } private float pad() { return ui.dp(6); } private int first() { return vt.past.size() - up; }
        private void word(int x, int y) { Vt.Row r = vt.row(y); sy = ey = y; sx = ex = x; while (sx > 0 && r.c[sx - 1] != ' ') sx--; while (ex < r.c.length - 1 && r.c[ex + 1] != ' ') ex++; }
        /** Programs that take the mouse get its wheel, full-screen ones the arrow keys, else the past is shown. */
        private void wheel(int n, MotionEvent e) { if (vt.mouse > 0) { for (int i = 0; i < Math.abs(n); i++) send("\u001b[<" + (n > 0 ? 64 : 65) + ";" + (cx(e) + 1) + ";" + (cy(e) - first() + 1) + "M"); } else if (vt.alone) { for (int i = 0; i < Math.abs(n); i++) send((vt.arrows ? "\u001bO" : "\u001b[") + (n > 0 ? "A" : "B")); } else { up = Math.max(0, Math.min(vt.past.size(), up + n)); invalidate(); } }
        private boolean link(MotionEvent e) { int y = cy(e), x = cx(e); String s = vt.text(0, y, vt.w - 1, y); Matcher m = Pattern.compile("https?://[^\\s\"'<>)\\]]+").matcher(s); while (m.find()) if (x >= m.start() && x < m.end()) { String u = m.group(); ui.say(u, "Open", () -> { try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(u))); } catch (RuntimeException q) { ui.say("Nothing here opens links.", null, null); } }); return true; } return false; }
        void find(String w) { if (w.isEmpty()) return; for (int n = first() + vt.h - 2; n >= 0; n--) { int i = vt.text(0, n, vt.w - 1, n).toLowerCase(java.util.Locale.ROOT).indexOf(w.toLowerCase(java.util.Locale.ROOT)); if (i >= 0) { up = Math.max(0, Math.min(vt.past.size(), vt.past.size() - n + vt.h / 2)); sx = i; ex = i + w.length() - 1; sy = ey = n; invalidate(); return; } } ui.say("Not found.", null, null); }
        void end() { if (up != 0) { up = 0; invalidate(); } }
        void zoom(float by) { size = Math.max(6, Math.min(32, size * by)); k.p.edit().putInt("termsize", Math.round(size)).apply(); letters(); fit(); }
        private void letters() { p.setTypeface(plain); p.setTextSize(size * getResources().getDisplayMetrics().scaledDensity); cw = p.measureText("MMMMMMMMMM") / 10; Paint.FontMetrics f = p.getFontMetrics(); ch = (float) Math.ceil(f.descent - f.ascent); base = -f.ascent; }
        void fit() { if (getWidth() == 0) return; int w = Math.max(10, (int) ((getWidth() - 2 * pad()) / cw)), h = Math.max(3, (int) (getHeight() / ch)); if (w != vt.w || h != vt.h) { synchronized (vt) { vt.size(w, h); } Line l = line; if (l != null) l.put(Knit.o("cols", w, "rows", h)); } up = Math.min(up, vt.past.size()); invalidate(); }
        @Override protected void onSizeChanged(int a, int b, int c, int d) { removeCallbacks(late); postDelayed(late, 120); } private final Runnable late = this::fit;
        @Override public boolean onTouchEvent(MotionEvent e) { z.onTouchEvent(e); if (marking) { if (e.getActionMasked() == MotionEvent.ACTION_MOVE) { ex = cx(e); ey = cy(e); invalidate(); } else if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) { marking = false; String s; synchronized (vt) { s = vt.text(sx, sy, ex, ey); } if (!s.isEmpty()) toClip(s); MotionEvent c = MotionEvent.obtain(e); c.setAction(MotionEvent.ACTION_CANCEL); g.onTouchEvent(c); c.recycle(); } return true; } g.onTouchEvent(e); return true; }
        @Override protected void onDraw(Canvas c) {
            Vt t = vt; synchronized (t) { int from = Math.max(0, t.past.size() - up), a0 = sy, z0 = ey, x0 = sx, x1 = ex; if (z0 < a0 || z0 == a0 && x1 < x0) { int q = a0; a0 = z0; z0 = q; q = x0; x0 = x1; x1 = q; } char[] two = new char[2]; StringBuilder run = new StringBuilder();
                for (int i = 0; i < t.h && from + i < t.all(); i++) { Vt.Row r = t.row(from + i); float y = i * ch; int n = Math.min(t.w, r.c.length); for (int x = 0; x < n; ) { int f = r.f[x], b = r.b[x], m = r.m[x] & ~(Vt.WIDE | Vt.TAIL); boolean mark = in(x, from + i, x0, a0, x1, z0), wide = (r.m[x] & Vt.WIDE) != 0; int e = x + 1; run.setLength(0); Vt.put(run, r.c[x]); boolean ascii = r.c[x] >= 0 && r.c[x] < 127; if (wide) e = x + 2; else while (ascii && e < n && r.f[e] == f && r.b[e] == b && r.m[e] == m && r.c[e] >= 0 && r.c[e] < 127 && in(e, from + i, x0, a0, x1, z0) == mark) run.append((char) r.c[e++]);
                        int front = Vt.colour(f >= 0 && f < 8 && (m & Vt.BOLD) != 0 ? f + 8 : f, INK), back = Vt.colour(b, 0); if ((m & Vt.TURN) != 0) { int q = front; front = back == 0 ? 0xFF0E1116 : back; back = q; } if (mark) back = 0xFF2F5F86; if (back != 0) { p.setColor(back); c.drawRect(pad() + x * cw, y, pad() + e * cw, y + ch, p); } if ((m & Vt.HIDE) == 0 && !(run.length() == 1 && run.charAt(0) == ' ')) { p.setColor(front); if ((m & Vt.DIM) != 0) p.setAlpha(150); p.setTypeface((m & Vt.BOLD) != 0 ? bold : (m & Vt.SLANT) != 0 ? slant : plain); p.setUnderlineText((m & Vt.UNDER) != 0); p.setStrikeThruText((m & Vt.STRIKE) != 0); c.drawText(run, 0, run.length(), pad() + x * cw, y + base, p); p.setUnderlineText(false); p.setStrikeThruText(false); p.setAlpha(255); } x = e; } }
                if (t.seen && up == 0) { p.setColor(GREEN); p.setAlpha(150); c.drawRect(pad() + t.x * cw, t.y * ch, pad() + (t.x + 1) * cw, (t.y + 1) * ch, p); p.setAlpha(255); } if (up > 0) { p.setColor(0x887FD6CE); float all = getHeight(), hi = Math.max(ui.dp(24), all * t.h / t.all()); float at = (all - hi) * from / Math.max(1, t.past.size()); c.drawRect(getWidth() - ui.dp(3), at, getWidth(), at + hi, p); } }
        }
        private boolean in(int x, int y, int x0, int y0, int x1, int y1) { return sx >= 0 && y >= y0 && y <= y1 && (y > y0 || x >= x0) && (y < y1 || x <= x1); }
    }
}

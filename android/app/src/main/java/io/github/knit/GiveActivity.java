package io.github.knit;

import android.annotation.SuppressLint;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** While this page is open, the keyboard, mouse or controller at this device, or its glass, works on another one. */
@SuppressLint("ClickableViewAccessibility") public final class GiveActivity extends Dark {
    static final Set<String> ports = new HashSet<>(); static GiveActivity self; static String who = ""; private TextView words; private View glass; private Touch pad; private final Set<Integer> held = new HashSet<>(); private int buttons; private float dx, dy, sx, sy; private boolean due;
    @Override protected void onCreate(Bundle b) {
        begin(b, null, true); self = this; LinearLayout l = ui.column(); l.setGravity(Gravity.CENTER); words = ui.text("", 20, 0xFFFFFFFF, true); words.setGravity(Gravity.CENTER); words.setPadding(ui.dp(28), 0, ui.dp(28), ui.dp(10)); l.addView(words); TextView t = ui.text("Close this page to use it here again. On a keyboard, Ctrl Alt K does it.", 14, 0xAAFFFFFF, false); t.setGravity(Gravity.CENTER); t.setPadding(ui.dp(28), 0, ui.dp(28), 0); l.addView(t); glass = l; page.addView(l, Ui.rest()); glass.setFocusable(true); glass.setFocusableInTouchMode(true);
        pad = new Touch(glass, new Touch.Out() { @Override public void move(float x, float y) { dx += x; dy += y; soon(); } @Override public void button(int n, boolean down) { flush(); put("touch", "b", n, down); } @Override public void scroll(float x, float y, boolean end) { sx += x; sy += y; soon(); } });
        glass.setOnTouchListener((v, e) -> { if (e.isFromSource(InputDevice.SOURCE_MOUSE)) { catchMouse(); return true; } return ports.contains("touch") && pad.on(e); }); glass.setOnCapturedPointerListener((v, e) -> captured(e)); take(getIntent());
    }
    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); take(i); }
    private void take(Intent i) { String p = i.getStringExtra("port"); if (p != null) ports.add(p); who = String.valueOf(i.getStringExtra("who")); words.setText(who + "\n\n" + (ports.contains("touch") ? "Slide to move the mouse, tap to click, two fingers to scroll." : "What you type and click here works there.")); catchMouse(); }
    static void off(String port) { ports.remove(port); GiveActivity g = self; if (g != null && ports.isEmpty()) g.runOnUiThread(g::finish); }
    private String mouse() { for (String p : ports) if (p.startsWith("mouse:")) return p; return null; }
    private void catchMouse() { if (mouse() != null && hasWindowFocus()) { glass.requestFocus(); glass.requestPointerCapture(); } }
    @Override public void onWindowFocusChanged(boolean on) { super.onWindowFocusChanged(on); if (on) catchMouse(); else free(); }
    private void put(String port, Object... order) { Line l = k.line; if (port != null && ports.contains(port) && l != null) l.put(Knit.o("t", "hands", "port", port, "v", new JSONArray().put(new JSONArray(java.util.Arrays.asList(order))))); }
    private void soon() { if (!due) { due = true; glass.postDelayed(() -> { due = false; flush(); }, 8); } }
    private void flush() { String p = ports.contains("touch") && mouse() == null ? "touch" : mouse() != null ? mouse() : "touch"; if (dx != 0 || dy != 0) put(p, "m", dx, dy); if (sx != 0 || sy != 0) put(p, "s", sx, sy); dx = dy = sx = sy = 0; }
    private boolean captured(MotionEvent e) {
        String p = mouse(); if (p == null) return false; if (e.getActionMasked() == MotionEvent.ACTION_SCROLL) { sx += e.getAxisValue(MotionEvent.AXIS_HSCROLL) * 15; sy -= e.getAxisValue(MotionEvent.AXIS_VSCROLL) * 15; } else { for (int i = 0; i < e.getHistorySize(); i++) { dx += e.getHistoricalX(i); dy += e.getHistoricalY(i); } dx += e.getX(); dy += e.getY(); } soon();
        int b = e.getButtonState(); int[][] all = {{MotionEvent.BUTTON_PRIMARY, 1}, {MotionEvent.BUTTON_SECONDARY, 3}, {MotionEvent.BUTTON_TERTIARY, 2}, {MotionEvent.BUTTON_BACK, 8}, {MotionEvent.BUTTON_FORWARD, 9}}; for (int[] x : all) if ((b & x[0]) != (buttons & x[0])) { flush(); put(p, "b", x[1], (b & x[0]) != 0); } buttons = b; return true;
    }
    private String port(String kind) { for (String p : ports) if (p.startsWith(kind + ":")) return p; return null; }
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int c = e.getKeyCode(); boolean on = e.getAction() == KeyEvent.ACTION_DOWN; String n = GameActivity.PADS.get(c), g = port("pad"); if (n != null && g != null) { if (e.getRepeatCount() == 0) put(g, "j", n, on ? 1 : 0); return true; }
        if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN || c == KeyEvent.KEYCODE_BACK && (e.getSource() & InputDevice.SOURCE_MOUSE) != InputDevice.SOURCE_MOUSE) return super.dispatchKeyEvent(e); String p = port("keys"); if (p == null) return super.dispatchKeyEvent(e); if (c == KeyEvent.KEYCODE_K && e.isCtrlPressed() && e.isAltPressed()) { if (on) finish(); return true; }
        int s = e.getScanCode() > 0 && e.getScanCode() < 249 ? e.getScanCode() : code(c); if (s == 0 || e.getRepeatCount() > 0) return true; if (on) held.add(s); else held.remove(s); put(p, "c", s, on); return true;
    }
    @Override public boolean onGenericMotionEvent(MotionEvent e) { String g = port("pad"); if (g == null || !e.isFromSource(InputDevice.SOURCE_JOYSTICK)) return super.onGenericMotionEvent(e); put(g, GameActivity.sticks(e)); return true; }
    private static final Map<Integer, Integer> CODES = new HashMap<>(); static { int[] letters = {30, 48, 46, 32, 18, 33, 34, 35, 23, 36, 37, 38, 50, 49, 24, 25, 16, 19, 31, 20, 22, 47, 17, 45, 21, 44}; for (int i = 0; i < 26; i++) CODES.put(KeyEvent.KEYCODE_A + i, letters[i]); CODES.put(KeyEvent.KEYCODE_0, 11); for (int i = 1; i < 10; i++) CODES.put(KeyEvent.KEYCODE_0 + i, i + 1); int[][] o = {{KeyEvent.KEYCODE_ENTER, 28}, {KeyEvent.KEYCODE_SPACE, 57}, {KeyEvent.KEYCODE_DEL, 14}, {KeyEvent.KEYCODE_FORWARD_DEL, 111}, {KeyEvent.KEYCODE_TAB, 15}, {KeyEvent.KEYCODE_ESCAPE, 1}, {KeyEvent.KEYCODE_SHIFT_LEFT, 42}, {KeyEvent.KEYCODE_SHIFT_RIGHT, 54}, {KeyEvent.KEYCODE_CTRL_LEFT, 29}, {KeyEvent.KEYCODE_ALT_LEFT, 56}, {KeyEvent.KEYCODE_META_LEFT, 125}, {KeyEvent.KEYCODE_COMMA, 51}, {KeyEvent.KEYCODE_PERIOD, 52}, {KeyEvent.KEYCODE_MINUS, 12}, {KeyEvent.KEYCODE_EQUALS, 13}, {KeyEvent.KEYCODE_SLASH, 53}, {KeyEvent.KEYCODE_SEMICOLON, 39}, {KeyEvent.KEYCODE_APOSTROPHE, 40}, {KeyEvent.KEYCODE_DPAD_UP, 103}, {KeyEvent.KEYCODE_DPAD_DOWN, 108}, {KeyEvent.KEYCODE_DPAD_LEFT, 105}, {KeyEvent.KEYCODE_DPAD_RIGHT, 106}}; for (int[] x : o) CODES.put(x[0], x[1]); }
    private static int code(int key) { Integer v = CODES.get(key); return v == null ? 0 : v; }
    private void free() { String p = port("keys"); for (int s : held) put(p, "c", s, false); held.clear(); }
    @Override protected void onStop() { free(); super.onStop(); if (!isChangingConfigurations()) finish(); }
    @Override protected void onDestroy() { if (self == this) { self = null; if (isFinishing()) { Line l = k.line; for (String p : ports) if (l != null) l.put(Knit.o("t", "handsoff", "port", p)); ports.clear(); } } super.onDestroy(); }
}

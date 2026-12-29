package io.github.knit;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.text.InputType;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/** The phone's keyboard for another device, with a row of the keys that phones do not have. */
@SuppressLint("ViewConstructor") final class Keys extends LinearLayout {
    interface Out { void put(Object... o); }
    private static final Object[][] ROW = {{"Esc", 1, 0xff1b}, {"Tab", 15, 0xff09}, {"Ctrl", 29, 0}, {"Alt", 56, 0}, {"Super", 125, 0}, {"Shift", 42, 0}, {"←", 105, 0xff51}, {"↓", 108, 0xff54}, {"↑", 103, 0xff52}, {"→", 106, 0xff53}, {"Del", 111, 0xffff}, {"Home", 102, 0xff50}, {"End", 107, 0xff57}, {"PgUp", 104, 0}, {"PgDn", 109, 0}, {"F1", 59, 0}, {"F2", 60, 0}, {"F3", 61, 0}, {"F4", 62, 0}, {"F5", 63, 0}, {"F6", 64, 0}, {"F7", 65, 0}, {"F8", 66, 0}, {"F9", 67, 0}, {"F10", 68, 0}, {"F11", 87, 0}, {"F12", 88, 0}, {"Print", 99, 0}};
    private static final String LETTERS = "1234567890-=\0\0qwertyuiop[]\0\0asdfghjkl;'`\0\\zxcvbnm,./"; private final Activity a; private final Out out; private final boolean phone; private final Field field; private final Map<Integer, TextView> sticky = new LinkedHashMap<>(); private final Set<Integer> down = new HashSet<>(); private final Set<Integer> real = new HashSet<>();
    Keys(Activity a, Ui ui, boolean phone, Out out) {
        super(a); this.a = a; this.out = out; this.phone = phone; setOrientation(VERTICAL); setBackgroundColor(0xF0151A22); field = new Field(a); addView(field, new LayoutParams(1, 1)); HorizontalScrollView s = new HorizontalScrollView(a); s.setHorizontalScrollBarEnabled(false); LinearLayout l = ui.row(); l.setPadding(ui.dp(6), ui.dp(4), ui.dp(6), ui.dp(4));
        for (Object[] k : ROW) { int code = (int) k[1], sym = (int) k[2]; if (phone && sym == 0) continue; TextView t = ui.text((String) k[0], 15, 0xFFE8ECF3, true); t.setGravity(Gravity.CENTER); t.setMinWidth(ui.dp(48)); t.setMinHeight(ui.dp(42)); t.setPadding(ui.dp(10), 0, ui.dp(10), 0); t.setBackground(ui.press(0xFF2B323D, 10)); boolean stays = code == 29 || code == 56 || code == 125 || code == 42;
            if (stays) { sticky.put(code, t); t.setOnClickListener(v -> { boolean on = !down.contains(code); hold(code, on); v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP); }); } else again(t, () -> press(code, sym)); l.addView(t, ui.gap(-2, -2, 3, 0, 3, 0)); }
        s.addView(l); addView(s, new LayoutParams(-1, -2));
    }
    /** Repeats while the finger stays. */
    @SuppressLint("ClickableViewAccessibility") private void again(View t, Runnable r) { Runnable[] loop = {null}; loop[0] = () -> { r.run(); t.postDelayed(loop[0], 45); }; t.setOnClickListener(v -> r.run()); t.setOnLongClickListener(v -> { loop[0].run(); return true; }); t.setOnTouchListener((v, e) -> { if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) t.removeCallbacks(loop[0]); return false; }); }
    private void hold(int code, boolean on) { if (on) down.add(code); else down.remove(code); out.put("c", code, on); TextView t = sticky.get(code); if (t != null) t.setTextColor(on ? 0xFF7FD6CE : 0xFFE8ECF3); if (t != null) t.setSelected(on); }
    /** Ctrl and the like hold for one key, like on a phone's own Shift. */
    private void loose() { for (int c : new HashSet<>(down)) hold(c, false); }
    void press(int code, int sym) { if (phone) { if (sym != 0) out.put("k", sym, 1); } else { out.put("c", code, true); out.put("c", code, false); loose(); } }
    void type(String s) { if (s.isEmpty()) return; if (!phone && !down.isEmpty()) { for (char c : s.toLowerCase(java.util.Locale.ROOT).toCharArray()) { int i = c == 0 ? -1 : LETTERS.indexOf(c); int code = c == ' ' ? 57 : c == '\n' ? 28 : i < 0 ? 0 : i + 2; if (code > 0) { out.put("c", code, true); out.put("c", code, false); } } loose(); return; } String[] l = s.split("\n", -1); for (int i = 0; i < l.length; i++) { if (i > 0) press(28, 0xff0d); if (!l[i].isEmpty()) out.put("x", l[i]); } }
    void open() { setVisibility(VISIBLE); field.requestFocus(); field.postDelayed(() -> a.getSystemService(InputMethodManager.class).showSoftInput(field, 0), 60); }
    void shut() { loose(); a.getSystemService(InputMethodManager.class).hideSoftInputFromWindow(getWindowToken(), 0); setVisibility(GONE); }
    void free() { loose(); for (int c : new HashSet<>(real)) { real.remove(c); if (!phone) out.put("c", c, false); } }
    /** A real keyboard at the phone or tablet: its key numbers are the same as the laptop's. */
    boolean key(KeyEvent e) {
        int k = e.getKeyCode(), c = e.getScanCode(); boolean on = e.getAction() == KeyEvent.ACTION_DOWN; if (e.isSystem() || k == KeyEvent.KEYCODE_BACK || k == KeyEvent.KEYCODE_VOLUME_UP || k == KeyEvent.KEYCODE_VOLUME_DOWN) return false;
        if (!phone && c > 0 && c < 249 && !e.isFromSource(android.view.InputDevice.SOURCE_MOUSE)) { if (on && e.getRepeatCount() > 0) return true; if (on) real.add(c); else real.remove(c); out.put("c", c, on); return true; }
        if (!on) return true; int code, sym; switch (k) { case KeyEvent.KEYCODE_DEL: code = 14; sym = 0xff08; break; case KeyEvent.KEYCODE_FORWARD_DEL: code = 111; sym = 0xffff; break; case KeyEvent.KEYCODE_ENTER: case KeyEvent.KEYCODE_NUMPAD_ENTER: code = 28; sym = 0xff0d; break; case KeyEvent.KEYCODE_TAB: code = 15; sym = 0xff09; break; case KeyEvent.KEYCODE_ESCAPE: code = 1; sym = 0xff1b; break; case KeyEvent.KEYCODE_DPAD_LEFT: code = 105; sym = 0xff51; break; case KeyEvent.KEYCODE_DPAD_RIGHT: code = 106; sym = 0xff53; break; case KeyEvent.KEYCODE_DPAD_UP: code = 103; sym = 0xff52; break; case KeyEvent.KEYCODE_DPAD_DOWN: code = 108; sym = 0xff54; break; default: { int u = e.getUnicodeChar(); if (u > 0 && (u & 0x80000000) == 0) { type(new String(Character.toChars(u))); return true; } return false; } } press(code, sym); return true;
    }

    /** Takes what the phone's keyboard writes. Words that are still being written are corrected on the other side as they change. */
    private final class Field extends View {
        Field(Context c) { super(c); setFocusable(true); setFocusableInTouchMode(true); }
        @Override public boolean onCheckIsTextEditor() { return true; }
        @Override public InputConnection onCreateInputConnection(EditorInfo o) {
            o.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS; o.imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_ACTION_NONE;
            return new BaseInputConnection(this, false) {
                private String now = "";
                private void to(String s) { int same = 0, n = Math.min(now.length(), s.length()); while (same < n && now.charAt(same) == s.charAt(same)) same++; if (same > 0 && Character.isHighSurrogate(now.charAt(same - 1))) same--; for (int i = now.codePointCount(same, now.length()); i > 0; i--) press(14, 0xff08); type(s.substring(same)); now = s; }
                @Override public boolean setComposingText(CharSequence s, int p) { to(s.toString()); return true; }
                @Override public boolean commitText(CharSequence s, int p) { to(s.toString()); now = ""; return true; }
                @Override public boolean finishComposingText() { now = ""; return true; }
                @Override public boolean deleteSurroundingText(int before, int after) { now = ""; for (int i = 0; i < Math.min(before, 200); i++) press(14, 0xff08); for (int i = 0; i < Math.min(after, 200); i++) press(111, 0xffff); return true; }
                @Override public boolean performEditorAction(int n) { press(28, 0xff0d); return true; }
                @Override public boolean sendKeyEvent(KeyEvent e) { now = ""; return key(e); }
            };
        }
    }
}

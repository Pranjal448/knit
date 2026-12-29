package io.github.knit;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.accessibilityservice.InputMethod;
import android.graphics.Path;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;

/** Touches and types on this phone for a paired device. Works only while its owner has switched it on in the settings. It does not read what is on the screen. */
public final class Hands extends AccessibilityService {
    static final String HOW = "Switch on \"Let my devices control this one\" in Knit on that device."; private static Hands self; static Hands on() { return self; }
    @Override protected void onServiceConnected() { self = this; Knit.of(this).state(); Knit.of(this).changed(); }
    @Override public void onDestroy() { self = null; hide(); Knit.of(this).changed(); super.onDestroy(); }
    @Override public void onAccessibilityEvent(AccessibilityEvent e) { }
    @Override public void onInterrupt() { }

    // the laptop's mouse, when it has walked over here
    private android.widget.ImageView arrow; private float mx = .5f, my = .5f; private boolean held; private final Runnable tired = this::hide;
    private android.view.WindowManager.LayoutParams place() { android.util.DisplayMetrics d = new android.util.DisplayMetrics(); getSystemService(android.view.WindowManager.class).getDefaultDisplay().getRealMetrics(d); full.set(d.widthPixels, d.heightPixels); android.view.WindowManager.LayoutParams p = new android.view.WindowManager.LayoutParams(-2, -2, android.view.WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY, android.view.WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | android.view.WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE | android.view.WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS | android.view.WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, android.graphics.PixelFormat.TRANSLUCENT); p.gravity = android.view.Gravity.TOP | android.view.Gravity.LEFT; if (Build.VERSION.SDK_INT >= 28) p.layoutInDisplayCutoutMode = android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES; p.x = Math.round(mx * full.x); p.y = Math.round(my * full.y); return p; }
    private final android.graphics.Point full = new android.graphics.Point();
    private void hide() { if (arrow != null) { try { getSystemService(android.view.WindowManager.class).removeView(arrow); } catch (RuntimeException e) { /* gone already */ } arrow = null; } }
    void pointer(JSONArray v) {
        try { switch (v.getString(0)) {
            case "p": mx = (float) v.getDouble(1); my = (float) v.getDouble(2); android.view.WindowManager w = getSystemService(android.view.WindowManager.class); if (arrow == null) { arrow = new android.widget.ImageView(this); arrow.setImageResource(R.drawable.pointer); w.addView(arrow, place()); } else w.updateViewLayout(arrow, place()); Knit.of(this).main.removeCallbacks(tired); Knit.of(this).main.postDelayed(tired, 60000); if (held) order(new JSONArray().put("t").put(50).put("m").put(mx).put(my), full.x, full.y); break;
            case "b": { boolean on = v.getBoolean(2); int n = v.getInt(1); if (n == 1) { held = on; order(new JSONArray().put("t").put(50).put(on ? "d" : "u").put(mx).put(my), full.x, full.y); } else if (on) global(n == 3 ? "back" : n == 2 ? "home" : "recents"); break; }
            case "out": hide(); if (held) { held = false; order(new JSONArray().put("t").put(50).put("u"), full.x, full.y); } break;
            default: order(v, full.x, full.y); } } catch (JSONException | RuntimeException e) { android.util.Log.w("Knit", "pointer", e); }
    }

    // fingers: each step is a piece of a stroke that goes on, one after the other
    private static final class Finger { float x, y, tx, ty; boolean fresh = true, up; GestureDescription.StrokeDescription s; }
    private final Map<Integer, Finger> fingers = new LinkedHashMap<>(); private boolean moving; private long last;
    private void step() {
        boolean any = false; for (Finger f : fingers.values()) any |= f.fresh || f.up || f.tx != f.x || f.ty != f.y; if (moving || !any) return; GestureDescription.Builder b = new GestureDescription.Builder(); long now = android.os.SystemClock.uptimeMillis(), d = Math.max(8, Math.min(40, now - last)); last = now;
        for (Finger f : fingers.values()) { Path p = new Path(); p.moveTo(f.x, f.y); if (f.tx != f.x || f.ty != f.y) p.lineTo(f.tx, f.ty); long t = f.fresh && f.up ? 40 : d; boolean more = !f.up; f.s = f.s == null ? new GestureDescription.StrokeDescription(p, 0, t, more) : f.s.continueStroke(p, 0, t, more); f.x = f.tx; f.y = f.ty; f.fresh = false; b.addStroke(f.s); }
        boolean gone = fingers.values().removeIf(f -> f.up); moving = true; GestureResultCallback cb = new GestureResultCallback() { @Override public void onCompleted(GestureDescription g) { moving = false; step(); if (fingers.isEmpty() && !moving) wheel(); } @Override public void onCancelled(GestureDescription g) { moving = false; fingers.clear(); } };
        try { if (!dispatchGesture(b.build(), cb, null)) { moving = false; fingers.clear(); } } catch (RuntimeException e) { moving = false; fingers.clear(); }
    }
    /** The orders of a viewer: touches in parts of the picture, keys, text. */
    void order(JSONArray m, int w, int h) throws JSONException {
        switch (m.getString(0)) {
            case "t": { int id = m.getInt(1); String how = m.getString(2); Finger f = fingers.get(id); if (how.equals("u")) { if (f != null) f.up = true; } else { float x = clamp(m.getDouble(3), w), y = clamp(m.getDouble(4), h); if (how.equals("d")) { f = new Finger(); f.x = f.tx = x; f.y = f.ty = y; fingers.put(id, f); } else if (f != null) { f.tx = x; f.ty = y; } } step(); break; }
            case "s": if (w < 2) break; seenW = w; seenH = h; oweX += (float) m.getDouble(1) * 6; oweY += (float) m.getDouble(2) * 6; if (fingers.isEmpty() && !moving) wheel(); break;
            case "zoom": if (w < 2) break; pinch.by((float) m.getDouble(1), (float) m.optDouble(2, .5), (float) m.optDouble(3, .5), Knit.of(this).main, o -> { try { order(new JSONArray(java.util.Arrays.asList(o)), w, h); } catch (JSONException e) { /* cannot be */ } }); break;
            case "g": global(m.getString(1)); break; case "x": case "k": typed.add(m); if (typed.size() == 1) next(0); break; default: }
    }
    private final java.util.ArrayDeque<JSONArray> typed = new java.util.ArrayDeque<>();
    /** What was typed waits, in order, until the field that was just touched is ready for it. */
    private void next(int tries) {
        while (!typed.isEmpty()) { JSONArray m = typed.peek(); boolean esc = m.optString(0).equals("k") && m.optInt(1) == 0xff1b, ready = esc || (Build.VERSION.SDK_INT >= 33 ? field() != null : findFocus(AccessibilityNodeInfo.FOCUS_INPUT) != null); if (!ready && tries < 15) { Knit.of(this).main.postDelayed(() -> next(tries + 1), 100); return; } typed.poll(); if (!ready) { typed.clear(); return; } if (m.optString(0).equals("x")) type(m.optString(1)); else if (m.optInt(2) == 1) key(m.optInt(1)); }
    }
    private final Pinch pinch = new Pinch(); private float oweX, oweY; private int seenW, seenH;
    /** Turns of the wheel that came during a stroke are not lost; they make the next one. */
    private void wheel() {
        int w = seenW, h = seenH; float dx = clampTo(oweX, w * .35f), dy = clampTo(oweY, h * .35f); oweX = oweY = 0; if (Math.abs(dx) + Math.abs(dy) < 2) return;
        Finger f = new Finger(); f.x = Math.round(w / 2f + dx / 2); f.y = Math.round(h / 2f + dy / 2); f.tx = Math.round(w / 2f - dx / 2); f.ty = Math.round(h / 2f - dy / 2); f.up = true; f.fresh = false; last = android.os.SystemClock.uptimeMillis() - 40; fingers.put(99, f); step();
    }
    private static float clampTo(float v, float most) { return Math.max(-most, Math.min(most, v)); }
    private static float clamp(double v, int size) { return Math.round(Math.max(0, Math.min(size - 1, v * size))); }   // whole numbers: Android refuses a stroke that does not go on exactly where it ended
    boolean global(String s) { switch (s) { case "back": return performGlobalAction(GLOBAL_ACTION_BACK); case "home": return performGlobalAction(GLOBAL_ACTION_HOME); case "recents": return performGlobalAction(GLOBAL_ACTION_RECENTS); case "notes": return performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS); case "lock": return Build.VERSION.SDK_INT >= 28 && performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN); default: return false; } }
    private InputMethod.AccessibilityInputConnection field() { if (Build.VERSION.SDK_INT < 33) return null; InputMethod i = getInputMethod(); return i == null ? null : i.getCurrentInputConnection(); }
    private void type(String s) { if (Build.VERSION.SDK_INT >= 33) { InputMethod.AccessibilityInputConnection f = field(); if (f != null) { f.commitText(s, 1, null); return; } } change(s, 0); }
    /** X11 names of keys, as the laptop's keyboard sends them. */
    private void key(int sym) {
        int code; switch (sym) { case 0xff08: code = KeyEvent.KEYCODE_DEL; break; case 0xffff: code = KeyEvent.KEYCODE_FORWARD_DEL; break; case 0xff0d: case 0xff8d: code = KeyEvent.KEYCODE_ENTER; break; case 0xff09: code = KeyEvent.KEYCODE_TAB; break; case 0xff51: code = KeyEvent.KEYCODE_DPAD_LEFT; break; case 0xff52: code = KeyEvent.KEYCODE_DPAD_UP; break; case 0xff53: code = KeyEvent.KEYCODE_DPAD_RIGHT; break; case 0xff54: code = KeyEvent.KEYCODE_DPAD_DOWN; break; case 0xff50: code = KeyEvent.KEYCODE_MOVE_HOME; break; case 0xff57: code = KeyEvent.KEYCODE_MOVE_END; break; case 0xff1b: global("back"); return; default: return; }
        if (Build.VERSION.SDK_INT >= 33) { InputMethod.AccessibilityInputConnection f = field(); if (f != null) { long t = android.os.SystemClock.uptimeMillis(); f.sendKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_DOWN, code, 0)); f.sendKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_UP, code, 0)); return; } } if (code == KeyEvent.KEYCODE_DEL) change("", 1); else if (code == KeyEvent.KEYCODE_ENTER) change("\n", 0);
    }
    /** Older phones: the whole text of the field is set anew. */
    private void change(String add, int less) { AccessibilityNodeInfo n = findFocus(AccessibilityNodeInfo.FOCUS_INPUT); if (n == null || !n.isEditable()) return; String t = n.getText() == null || (Build.VERSION.SDK_INT >= 26 && n.isShowingHintText()) ? "" : n.getText().toString(); int a = n.getTextSelectionStart(), b = n.getTextSelectionEnd(); if (a < 0 || b < a || b > t.length()) a = b = t.length(); if (a == b) a = Math.max(0, a - less); String s = t.substring(0, a) + add + t.substring(b); Bundle x = new Bundle(); x.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, s); n.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, x); Bundle c = new Bundle(); c.putInt(AccessibilityNodeInfo.ACTION_ARGUMENT_SELECTION_START_INT, a + add.length()); c.putInt(AccessibilityNodeInfo.ACTION_ARGUMENT_SELECTION_END_INT, a + add.length()); n.performAction(AccessibilityNodeInfo.ACTION_SET_SELECTION, c); }
}

package io.github.knit;

import android.annotation.SuppressLint;
import android.os.Bundle;
import android.os.SystemClock;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.Locale;

/** For talks: next and previous slide, a clock, a black screen, and the mouse as a pointer. The volume buttons turn the slides, so nobody needs to look down. */
@SuppressLint("ClickableViewAccessibility") public final class ShowActivity extends Dark {
    private TextView clock, left; private long from, before; private boolean runs; private int minutes, told; private final Runnable tick = this::tick;
    @Override protected void onCreate(Bundle b) {
        begin(b, null, false); minutes = k.p.getInt("talk", 0); if (b != null) { from = b.getLong("from"); before = b.getLong("before"); runs = b.getBoolean("runs"); } put(R.drawable.i_clock, "Length of the talk", () -> { LinearLayout l = ui.column(); String[] n = {"None", "5", "10", "15", "20", "30", "45"}; int[] v = {0, 5, 10, 15, 20, 30, 45}; int at = 0; for (int i = 0; i < v.length; i++) if (v[i] == minutes) at = i; l.addView(ui.choice(n, at, i -> { minutes = v[i]; told = 0; k.p.edit().putInt("talk", minutes).apply(); show(); })); l.addView(ui.label("In minutes. This phone buzzes once five minutes before the end, twice one minute before, and long at the end.")); ui.sheet("Length of the talk", l); });
        LinearLayout t = ui.column(); t.setGravity(Gravity.CENTER); clock = ui.text("0:00", 46, INK, true); clock.setGravity(Gravity.CENTER); clock.setBackground(ui.press(0, 16)); clock.setPadding(ui.dp(20), 0, ui.dp(20), 0); clock.setContentDescription("Clock. Tap to start or stop, hold to set to zero"); clock.setOnClickListener(v -> { if (runs) before += SystemClock.elapsedRealtime() - from; else from = SystemClock.elapsedRealtime(); runs = !runs; tick(); }); clock.setOnLongClickListener(v -> { before = 0; from = SystemClock.elapsedRealtime(); told = 0; show(); return true; }); t.addView(clock, Ui.size(-2, -2)); left = ui.text("Tap the clock to start it", 14, SOFT, false); t.addView(left, Ui.size(-2, -2)); page.addView(t, ui.gap(-1, -2, 0, 4, 0, 10));
        LinearLayout big = ui.row(); big.addView(big(R.drawable.i_back, "Previous", FIELD, () -> key(104)), wide(2)); big.addView(big(R.drawable.i_play, "Next", 0xFF17706B, () -> { key(109); if (!runs && before == 0) clock.performClick(); }), wide(3)); page.addView(big, Ui.rest());
        TextView p = ui.text("Slide here to point at something", 14, SOFT, false); p.setGravity(Gravity.CENTER); p.setBackground(Ui.round(FIELD, ui.dp(18))); p.setContentDescription("Pointer"); Touch touch = new Touch(p, new Touch.Out() { @Override public void move(float x, float y) { k.hands("m", x, y); } @Override public void button(int n, boolean on) { k.hands("b", n, on); } @Override public void scroll(float x, float y, boolean end) { if (!end) k.hands("s", x, y); } }); p.setOnTouchListener((v, e) -> touch.on(e)); page.addView(p, ui.gap(-1, ui.dp(150), 10, 8, 10, 0));
        LinearLayout low = ui.row(); Object[][] l = {{R.drawable.i_run, "Start (F5)", 63}, {R.drawable.i_hide, "Black screen", 48}, {R.drawable.i_text, "First slide", 102}, {R.drawable.i_close, "End (Esc)", 1}}; for (Object[] o : l) low.addView(ui.tool((int) o[0], (String) o[1], INK, () -> key((int) o[2])), Ui.fill(1)); page.addView(low, ui.gap(-1, -2, 6, 8, 6, 10));
    }
    private LinearLayout.LayoutParams wide(float w) { LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -1, w); p.setMargins(ui.dp(10), 0, w == 3 ? ui.dp(10) : 0, 0); return p; }
    private View big(int icon, String name, int back, Runnable r) { LinearLayout l = ui.column(); l.setGravity(Gravity.CENTER); l.setBackground(ui.press(back, 22)); l.addView(ui.icon(icon, INK), Ui.size(ui.dp(40), ui.dp(40))); TextView t = ui.text(name, 18, INK, true); t.setPadding(0, ui.dp(8), 0, 0); l.addView(t, Ui.size(-2, -2)); l.setContentDescription(name); l.setOnTouchListener((v, e) -> { if (e.getActionMasked() == MotionEvent.ACTION_DOWN) { v.setPressed(true); v.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY); r.run(); } else if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) v.setPressed(false); return true; }); l.setOnClickListener(v -> r.run()); return l; }
    private void key(int c) { k.hands("c", c, true); k.hands("c", c, false); }
    private long gone() { return before + (runs ? SystemClock.elapsedRealtime() - from : 0); }
    private static String time(long s) { return s >= 3600 ? String.format(Locale.ROOT, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60) : String.format(Locale.ROOT, "%d:%02d", s / 60, s % 60); }
    private void show() { long s = gone() / 1000; clock.setText(time(s)); clock.setTextColor(!runs ? SOFT : minutes > 0 && s >= minutes * 60L ? RED : INK); if (minutes > 0) { long l = minutes * 60L - s; left.setText(l >= 0 ? time(l) + " left" : time(-l) + " over"); int now = l <= 0 ? 3 : l <= 60 ? 2 : l <= 300 && minutes > 5 ? 1 : 0; if (runs && now > told) { told = now; Vibrator v = getSystemService(Vibrator.class); if (v != null) v.vibrate(now == 3 ? VibrationEffect.createOneShot(900, VibrationEffect.DEFAULT_AMPLITUDE) : VibrationEffect.createWaveform(now == 1 ? new long[] {0, 250} : new long[] {0, 250, 200, 250}, -1)); } } else left.setText(runs ? "" : "Tap the clock to start it"); }
    private void tick() { clock.removeCallbacks(tick); show(); if (runs) clock.postDelayed(tick, 250); }
    @Override protected void onStart() { super.onStart(); tick(); } @Override protected void onStop() { super.onStop(); if (!isFinishing() && runs) clock.postDelayed(tick, 250); }
    @Override protected void onSaveInstanceState(Bundle b) { super.onSaveInstanceState(b); b.putLong("from", from); b.putLong("before", before); b.putBoolean("runs", runs); }
    @Override public boolean dispatchKeyEvent(KeyEvent e) { int c = e.getKeyCode(); if (c == KeyEvent.KEYCODE_VOLUME_UP || c == KeyEvent.KEYCODE_VOLUME_DOWN) { if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) key(c == KeyEvent.KEYCODE_VOLUME_UP ? 104 : 109); return true; } return super.dispatchKeyEvent(e); }
}

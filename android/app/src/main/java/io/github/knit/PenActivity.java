package io.github.knit;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Bundle;
import android.view.MotionEvent;
import android.view.View;
import android.widget.LinearLayout;

/** This device as a drawing tablet. Drawing programs of the laptop (Paintbox, Krita, GIMP …) see a real pen with pressure. */
@SuppressLint("ClickableViewAccessibility") public final class PenActivity extends Dark {
    @Override protected void onCreate(Bundle b) {
        begin(b, null, true); put(R.drawable.i_previous, "Undo", () -> Pen.keys(k, 29, 44)); put(R.drawable.i_next, "Redo", () -> Pen.keys(k, 29, 42, 44)); put(R.drawable.i_see, "Draw on the picture of the laptop", () -> { startActivity(new android.content.Intent(this, ViewActivity.class).putExtra("of", "laptop").putExtra("mode", "screen").putExtra("pen", true)); finish(); }); put(R.drawable.i_sliders, "Pen", () -> Pen.settings(ui, k, () -> { })); page.addView(new Field(this), Ui.rest());
    }
    /** What a pen or a finger does, in the words of the laptop. Also used on the live picture. */
    static final class Pen {
        private final Knit k; private final Knit.Order out; private int id = -1; private boolean away = true; Pen(Knit k, Knit.Order out) { this.k = k; this.out = out; }
        interface Where { float at(float v); }
        static boolean stylus(MotionEvent e, int i) { int t = e.getToolType(i); return t == MotionEvent.TOOL_TYPE_STYLUS || t == MotionEvent.TOOL_TYPE_ERASER; }
        /** @return whether it was a pen (or a finger that may draw) */
        boolean on(MotionEvent e, boolean fingers, Where wx, Where wy) {
            int i = e.getActionIndex(), a = e.getActionMasked(); if (id >= 0 && a == MotionEvent.ACTION_MOVE) i = Math.max(0, e.findPointerIndex(id)); boolean pen = stylus(e, i); if (!pen && !fingers) return false; if (a == MotionEvent.ACTION_POINTER_DOWN && id >= 0 && !(pen && !stylus(e, Math.max(0, e.findPointerIndex(id))))) return true;   // a hand that rests on the glass
            switch (a) { case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN: id = e.getPointerId(i); one(e, i, true, wx, wy); break; case MotionEvent.ACTION_MOVE: if (id < 0) return true; for (int h = 0; h < e.getHistorySize(); h++) if (h % 2 == e.getHistorySize() % 2) put(e.getHistoricalX(i, h), e.getHistoricalY(i, h), e.getHistoricalPressure(i, h), e, i, true, wx, wy); one(e, i, true, wx, wy); break; case MotionEvent.ACTION_UP: case MotionEvent.ACTION_CANCEL: case MotionEvent.ACTION_POINTER_UP: if (a == MotionEvent.ACTION_POINTER_UP && e.getPointerId(i) != id) return true; id = -1; one(e, i, false, wx, wy); break;
                case MotionEvent.ACTION_HOVER_ENTER: case MotionEvent.ACTION_HOVER_MOVE: one(e, i, false, wx, wy); break; case MotionEvent.ACTION_HOVER_EXIT: out.put("z", 0, 0, 0, 0, 0, 0, 0); away = true; break; default: } return true;
        }
        private void one(MotionEvent e, int i, boolean down, Where wx, Where wy) { put(e.getX(i), e.getY(i), e.getPressure(i), e, i, down, wx, wy); }
        private void put(float x, float y, float press, MotionEvent e, int i, boolean down, Where wx, Where wy) { boolean pen = stylus(e, i), rubber = e.getToolType(i) == MotionEvent.TOOL_TYPE_ERASER || k.p.getBoolean("penrubber", false); double t = Math.toDegrees(e.getAxisValue(MotionEvent.AXIS_TILT, i)), o = e.getOrientation(i); int soft = k.p.getInt("pensoft", 1); double f = !down ? 0 : !pen && !k.p.getBoolean("penpress", false) ? .5 : Math.pow(Math.max(.01, Math.min(1, press)), soft == 0 ? .6 : soft == 1 ? 1 : 1.6); int b = (e.getButtonState() & MotionEvent.BUTTON_STYLUS_PRIMARY) != 0 ? 1 : 0; if ((e.getButtonState() & MotionEvent.BUTTON_STYLUS_SECONDARY) != 0) b |= 2; away = false; out.put("z", in(wx.at(x)), in(wy.at(y)), Math.round(f * 1000) / 1000.0, (int) Math.round(Math.sin(o) * t), (int) Math.round(-Math.cos(o) * t), down ? rubber ? 4 : 2 : rubber ? 3 : 1, b); }
        void gone() { if (!away) { out.put("z", 0, 0, 0, 0, 0, 0, 0); away = true; id = -1; } }
        private static double in(float v) { return Math.round(Math.max(0, Math.min(1, v)) * 100000) / 100000.0; }
        static void keys(Knit k, int... l) { for (int c : l) k.hands("c", c, true); for (int i = l.length - 1; i >= 0; i--) k.hands("c", l[i], false); }
        static void settings(Ui ui, Knit k, Runnable done) {
            LinearLayout l = ui.column(); l.addView(ui.label("How hard must be pressed")); l.addView(ui.choice(new String[] {"Light", "Normal", "Firm"}, k.p.getInt("pensoft", 1), n -> k.p.edit().putInt("pensoft", n).apply())); l.addView(ui.turn(R.drawable.i_finger, "Fingers draw too", "Off: only a pen draws, the hand may rest on the glass", k.p.getBoolean("penfinger", true), on -> { k.p.edit().putBoolean("penfinger", on).apply(); done.run(); })); l.addView(ui.turn(R.drawable.i_pen, "Pressure from fingers", "Few screens feel it", k.p.getBoolean("penpress", false), on -> k.p.edit().putBoolean("penpress", on).apply())); l.addView(ui.turn(R.drawable.i_brush, "Rubber", "Like turning the pen around", k.p.getBoolean("penrubber", false), on -> k.p.edit().putBoolean("penrubber", on).apply())); l.addView(ui.turn(R.drawable.i_part, "Same shape as the laptop's screen", "A circle stays a circle", k.p.getBoolean("penshape", true), on -> { k.p.edit().putBoolean("penshape", on).apply(); done.run(); })); ui.sheet("Pen", l).setOnDismissListener(d -> done.run());
        }
    }
    private final class Field extends View {
        private final Pen pen = new Pen(k, k::hands); private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); private float x, y, w = 1, h = 1; private final java.util.ArrayDeque<float[]> trace = new java.util.ArrayDeque<>();
        Field(Context c) { super(c); setContentDescription("Drawing tablet"); }
        private void shape() { float m = ui.dp(10), W = getWidth() - 2 * m, H = getHeight() - 2 * m; if (k.p.getBoolean("penshape", true)) { org.json.JSONObject s = k.device("laptop") == null ? null : k.device("laptop").optJSONObject("state"); float r = s != null && s.optInt("sw") > 0 ? (float) s.optInt("sw") / s.optInt("sh", 1) : 16f / 9; w = Math.min(W, H * r); h = w / r; } else { w = W; h = H; } x = (getWidth() - w) / 2; y = (getHeight() - h) / 2; }
        @Override public boolean onTouchEvent(MotionEvent e) { shape(); boolean y0 = pen.on(e, k.p.getBoolean("penfinger", true), v -> (v - x) / w, v -> (v - y) / h); if (y0 && e.getActionMasked() == MotionEvent.ACTION_MOVE) { trace.add(new float[] {e.getX(), e.getY(), e.getPressure(), android.os.SystemClock.uptimeMillis()}); while (trace.size() > 80) trace.poll(); } invalidate(); return true; }
        @Override public boolean onHoverEvent(MotionEvent e) { shape(); return Pen.stylus(e, 0) && pen.on(e, false, v -> (v - x) / w, v -> (v - y) / h); }
        @Override protected void onDetachedFromWindow() { pen.gone(); super.onDetachedFromWindow(); }
        @Override protected void onDraw(Canvas c) { shape(); p.setStyle(Paint.Style.FILL); p.setColor(FIELD); c.drawRoundRect(x, y, x + w, y + h, ui.dp(14), ui.dp(14), p); p.setColor(0xFF2B323D); for (int i = 1; i < 12; i++) for (int j = 1; j < 7; j++) c.drawCircle(x + w * i / 12, y + h * j / 7, ui.dp(1.2f), p); long now = android.os.SystemClock.uptimeMillis(); while (!trace.isEmpty() && now - trace.peek()[3] > 700) trace.poll(); float[] o = null; p.setColor(GREEN); p.setStrokeCap(Paint.Cap.ROUND); for (float[] q : trace) { if (o != null && q[3] - o[3] < 60) { p.setAlpha((int) Math.max(0, 200 - (now - q[3]) / 3.5)); p.setStrokeWidth(ui.dp(1) + q[2] * ui.dp(4)); c.drawLine(o[0], o[1], q[0], q[1], p); } o = q; } p.setAlpha(255); if (!trace.isEmpty()) postInvalidateDelayed(30); else { p.setColor(SOFT); p.setTextSize(ui.dp(14)); p.setTextAlign(Paint.Align.CENTER); c.drawText(k.p.getBoolean("penfinger", true) ? "Draw here with a pen or a finger" : "Draw here with a pen", getWidth() / 2f, getHeight() / 2f, p); p.setTextAlign(Paint.Align.LEFT); } }
    }
}

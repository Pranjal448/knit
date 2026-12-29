package io.github.knit;

import android.os.Handler;
import android.os.Looper;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;

/** Fingers on glass as a laptop's touchpad: move, tap, two fingers for the right button, scroll, hold to drag, pinch. */
final class Touch {
    interface Out { void move(float dx, float dy); void button(int n, boolean down); void scroll(float dx, float dy, boolean end); default void pinch(float by, float x, float y) { } /** Three fingers: 0 left, 1 up, 2 right, 3 down. */ default void swipe(int way) { } }
    private final View v; private final Out out; private final Handler h = new Handler(Looper.getMainLooper()); private final float d, slop; float speed = 1.4f; private float x, y, sx, sy, gap, gap0; private int most, mode; private long down, lastTap; private boolean moved, held, scrolled, swiped; boolean tapDrag = true; private final Runnable hold;   // mode of two fingers: 0 not known, 1 scroll, 2 pinch
    Touch(View v, Out out) { this.v = v; this.out = out; d = v.getResources().getDisplayMetrics().density; slop = 7 * d; hold = () -> { if (!moved && most == 1 && !held) { held = true; v.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS); out.button(1, true); } }; }
    private void middle(MotionEvent e, int without) { x = y = 0; int n = 0; for (int i = 0; i < e.getPointerCount(); i++) if (i != without) { x += e.getX(i); y += e.getY(i); n++; } if (n > 0) { x /= n; y /= n; } gap = wide(e); }
    private static float wide(MotionEvent e) { return e.getPointerCount() < 2 ? 0 : (float) Math.hypot(e.getX(0) - e.getX(1), e.getY(0) - e.getY(1)); }
    boolean on(MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: middle(e, -1); sx = x; sy = y; most = 1; mode = 0; moved = scrolled = swiped = false; down = e.getEventTime(); if (tapDrag && down - lastTap < 260) { held = true; out.button(1, true); } else h.postDelayed(hold, 420); break;
            case MotionEvent.ACTION_POINTER_DOWN: middle(e, -1); if (!moved) { sx = x; sy = y; } gap0 = gap; mode = 0; most = Math.max(most, e.getPointerCount()); h.removeCallbacks(hold); break;
            case MotionEvent.ACTION_POINTER_UP: if (scrolled) { out.scroll(0, 0, true); scrolled = false; } middle(e, e.getActionIndex()); break;
            case MotionEvent.ACTION_MOVE: { float ox = x, oy = y, og = gap; middle(e, -1); if (!moved && Math.hypot(x - sx, y - sy) < slop && Math.abs(gap - gap0) < slop * 2) { if (most > 1 || !held) { x = ox; y = oy; gap = og; } break; } if (!moved) { moved = true; h.removeCallbacks(hold); } float dx = (x - ox) / d, dy = (y - oy) / d; int n = e.getPointerCount();
                if (n == 1 && most == 1) { double fast = Math.hypot(dx, dy); float k = (float) (speed * Math.min(3.2, .55 + fast * .16)); out.move(dx * k, dy * k); } else if (n == 2) { if (mode == 0) mode = Math.abs(gap - gap0) > Math.hypot(x - sx, y - sy) * 1.3 ? 2 : 1; if (mode == 2) { if (og > 0) out.pinch(gap / og, x, y); } else { scrolled = true; out.scroll(-dx, -dy, false); } } else if (n == 3 && !swiped && Math.hypot(x - sx, y - sy) > 45 * d) { swiped = true; out.swipe(Math.abs(x - sx) > Math.abs(y - sy) ? x < sx ? 0 : 2 : y < sy ? 1 : 3); } break; }
            case MotionEvent.ACTION_UP: { h.removeCallbacks(hold); if (scrolled) out.scroll(0, 0, true); long t = e.getEventTime(); if (held) { held = false; out.button(1, false); lastTap = 0; } else if (!moved && t - down < 320) { int b = most == 1 ? 1 : most == 2 ? 3 : 2; out.button(b, true); out.button(b, false); if (b == 1) lastTap = t; v.performClick(); } break; }
            case MotionEvent.ACTION_CANCEL: h.removeCallbacks(hold); if (scrolled) out.scroll(0, 0, true); if (held) { held = false; out.button(1, false); } break; default: }
        return true;
    }
}

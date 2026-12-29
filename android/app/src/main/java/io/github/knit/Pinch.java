package io.github.knit;

import android.os.Handler;

/** Two fingers that are not there: the wheel of a mouse zooms, like in maps and games. */
final class Pinch {
    interface Out { void put(Object... o); }
    private float x, y, r, most; private boolean on; private Handler h; private Out out; private final Runnable end = this::lift;
    void by(float f, float cx, float cy, Handler h, Out out) {
        if (!(f > .2f && f < 5)) return; this.h = h; h.removeCallbacks(end); if (on && (r * f > most || r * f < .035f)) lift();
        if (!on) { this.out = out; x = Math.max(.16f, Math.min(.84f, cx)); y = Math.max(.02f, Math.min(.98f, cy)); most = Math.min(.4f, Math.min(x, 1 - x) - .01f); r = f > 1 ? .05f : most; on = true; out.put("t", 20, "d", x - r, y); out.put("t", 21, "d", x + r, y); }
        float to = Math.max(.035f, Math.min(most, r * f)); for (int i = 1; i <= 3; i++) { float q = r + (to - r) * i / 3; out.put("t", 20, "m", x - q, y); out.put("t", 21, "m", x + q, y); } r = to; h.postDelayed(end, 180);
    }
    private void lift() { if (!on) return; on = false; out.put("t", 21, "u"); out.put("t", 20, "u"); }
}

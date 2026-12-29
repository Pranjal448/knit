"""Draws the icon: two threads that hold each other."""
import cairo, math, os
def draw(n, f):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n); c = cairo.Context(s); c.scale(n / 128, n / 128)
    def rr(x, y, w, h, r): c.new_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
    g = cairo.LinearGradient(0, 8, 0, 120); g.add_color_stop_rgb(0, .13, .53, .50); g.add_color_stop_rgb(1, .05, .28, .27); rr(8, 8, 112, 112, 26); c.set_source(g); c.fill(); c.set_line_width(11); c.set_line_cap(cairo.LINE_CAP_ROUND)
    def a(): c.move_to(34, 36); c.arc(50, 52, 16, -math.pi / 2, 0) if 0 else c.curve_to(56, 36, 58, 46, 58, 64); c.curve_to(58, 100, 94, 100, 94, 64)
    def b(): c.move_to(94, 92); c.curve_to(72, 92, 70, 82, 70, 64); c.curve_to(70, 28, 34, 28, 34, 64)
    c.set_source_rgb(1, 1, 1); a(); c.stroke(); c.set_source_rgb(.55, .92, .82); b(); c.stroke(); s.write_to_png(f)
if __name__ == '__main__': os.makedirs('icons', exist_ok=True); [draw(n, f'icons/knit-{n}.png') for n in (32, 48, 128, 256)]

"""The laptop's mouse walks over the edge of the screen onto a phone or tablet, and the keyboard goes with it (GNOME's InputCapture, libei).
A process of its own: {side: id} comes as argument; what the hands do goes to stdout as JSON lines: in, m, b, s, c, out. A line {"back": [x, y]} on stdin gives the mouse back."""
import ctypes, json, os, sys
from gi.repository import Gio, GLib
IC = 'org.gnome.Mutter.InputCapture'; V = GLib.Variant
class Edge:
    def __init__(self, sides):
        self.sides = sides; self.b = Gio.bus_get_sync(Gio.BusType.SESSION); self.loop = GLib.MainLoop(); self.path = self.call('/org/gnome/Mutter/InputCapture', IC, 'CreateSession', V('(u)', (3,))).unpack()[0]; self.S = IC + '.Session'; self.on = None; self.held = set(); self.walls = {}; self.first = None; self.quiet = False
        for n, f in (('Activated', self.came), ('Deactivated', self.went), ('ZonesChanged', self.build), ('Disabled', lambda *_: self.loop.quit()), ('Closed', lambda *_: self.loop.quit())): self.b.signal_subscribe(IC, self.S, n, self.path, None, 0, lambda c, s, p, i, g, a, f=f: f(*a.unpack()))
        self.ei(); self.build()
    def call(self, path, face, how, args=None): return self.b.call_sync(IC, path, face, how, args, None, 0, 3000, None)
    def ask(self, how, args=None): return self.call(self.path, self.S, how, args)
    def say(self, *x): sys.stdout.write(json.dumps(x) + '\n'); sys.stdout.flush()
    def build(self, *_):
        """Walls at the outer edges of all screens; an edge that touches another screen is none."""
        try:
            self.on = None; self.walls = {}; serial, zones = self.ask('GetZones').unpack(); self.ask('ClearBarriers')
            for w, h, x, y in zones:
                for side, line, free in (('left', (x, y, x, y + h - 1), not any(z[2] + z[0] == x and z[3] < y + h and y < z[3] + z[1] for z in zones)), ('right', (x + w, y, x + w, y + h - 1), not any(z[2] == x + w and z[3] < y + h and y < z[3] + z[1] for z in zones)), ('top', (x, y, x + w - 1, y), not any(z[3] + z[1] == y and z[2] < x + w and x < z[2] + z[0] for z in zones)), ('bottom', (x, y + h, x + w - 1, y + h), not any(z[3] == y + h and z[2] < x + w and x < z[2] + z[0] for z in zones))):
                    if side in self.sides and free: self.walls[self.ask('AddBarrier', V('(u(iiii))', (serial, line))).unpack()[0]] = (side, w, h, x, y)
            self.ask('Enable'); self.say('ready', len(self.walls))
        except GLib.Error as e: print('edge:', e.message, file=sys.stderr); GLib.timeout_add(1000, lambda: self.build() and False)
    def came(self, wall, n, at):
        side, w, h, x, y = self.walls.get(wall, (None, 1, 1, 0, 0)); self.now = n
        if not side: return self.back(at)
        self.on = (side, w, h, x, y); self.first = max(0, min(1, (at[1] - y) / h if side in ('left', 'right') else (at[0] - x) / w)); GLib.timeout_add(250, lambda n=n: (self.on and self.now == n and self.enter()) and False)
    def enter(self): at, self.first = self.first, None; at is not None and self.say('in', self.sides[self.on[0]], self.on[0], at)
    def moved(self, dx, dy):
        """Someone who only slides along the edge does not want to leave: it takes a push outwards."""
        if self.first is not None:
            if {'left': -dx, 'right': dx, 'top': -dy, 'bottom': dy}[self.on[0]] <= 0: at = self.first; self.first = None; self.quiet = True; self.back(at); return
            self.enter()
        self.say('m', dx, dy)
    def went(self, *_):
        if self.on: self.free(); self.on = None; self.say('out')
    def free(self): [self.say(k, n, False) for k, n in self.held]; self.held.clear()
    def back(self, at):
        """at: 0..1 along the edge"""
        o = {}
        if self.on and at is not None: side, w, h, x, y = self.on; at = max(.01, min(.99, float(at))); o['cursor_position'] = V('(dd)', {'left': (x + 3, y + at * h), 'right': (x + w - 3, y + at * h), 'top': (x + at * w, y + 3), 'bottom': (x + at * w, y + h - 3)}[side])
        if self.on: self.free(); self.on = None; self.quiet or self.say('out'); self.quiet = False
        try: self.ask('Release', V('(a{sv})', (o,)))
        except GLib.Error: pass
    def ei(self):
        r, l = self.b.call_with_unix_fd_list_sync(IC, self.path, self.S, 'ConnectToEIS', None, None, 0, 3000, None, None); fd = l.get(r.unpack()[0]); L = self.L = ctypes.CDLL('libei.so.1'); P, D, U = ctypes.c_void_p, ctypes.c_double, ctypes.c_uint32
        for n, res, args in (('ei_new_receiver', P, [P]), ('ei_configure_name', None, [P, ctypes.c_char_p]), ('ei_setup_backend_fd', ctypes.c_int, [P, ctypes.c_int]), ('ei_get_fd', ctypes.c_int, [P]), ('ei_dispatch', None, [P]), ('ei_get_event', P, [P]), ('ei_event_get_type', ctypes.c_int, [P]), ('ei_event_unref', P, [P]), ('ei_event_get_seat', P, [P]), ('ei_event_pointer_get_dx', D, [P]), ('ei_event_pointer_get_dy', D, [P]), ('ei_event_button_get_button', U, [P]), ('ei_event_button_get_is_press', ctypes.c_bool, [P]), ('ei_event_scroll_get_dx', D, [P]), ('ei_event_scroll_get_dy', D, [P]), ('ei_event_scroll_get_discrete_dx', ctypes.c_int32, [P]), ('ei_event_scroll_get_discrete_dy', ctypes.c_int32, [P]), ('ei_event_keyboard_get_key', U, [P]), ('ei_event_keyboard_get_key_is_press', ctypes.c_bool, [P])): f = getattr(L, n); f.restype = res; f.argtypes = args
        self.e = L.ei_new_receiver(None); L.ei_configure_name(self.e, b'Knit')
        if L.ei_setup_backend_fd(self.e, fd): raise OSError('libei')
        GLib.io_add_watch(GLib.IOChannel.unix_new(L.ei_get_fd(self.e)), GLib.PRIORITY_HIGH, GLib.IOCondition.IN | GLib.IOCondition.HUP, self.heard)
    def heard(self, fd, cond):
        L = self.L; L.ei_dispatch(self.e); dx = dy = 0.0
        while (v := L.ei_get_event(self.e)):
            v = ctypes.c_void_p(v); t = L.ei_event_get_type(v)
            if t == 2: self.loop.quit()
            elif t == 3: L.ei_seat_bind_capabilities(ctypes.c_void_p(L.ei_event_get_seat(v)), *(ctypes.c_int(c) for c in (1, 4, 16, 32)), ctypes.c_void_p(None))
            elif t == 300: dx += L.ei_event_pointer_get_dx(v); dy += L.ei_event_pointer_get_dy(v)
            elif self.on:
                if dx or dy: self.moved(dx, dy); dx = dy = 0.0
                if not self.on: L.ei_event_unref(v); continue
                if t in (500, 600, 603, 700): self.enter()
                if t == 500: self.press('b', {272: 1, 274: 2, 273: 3, 275: 8, 276: 9}.get(L.ei_event_button_get_button(v), 1), L.ei_event_button_get_is_press(v))
                elif t == 600: self.say('s', L.ei_event_scroll_get_dx(v), L.ei_event_scroll_get_dy(v))
                elif t == 603: self.say('s', L.ei_event_scroll_get_discrete_dx(v) / 8, L.ei_event_scroll_get_discrete_dy(v) / 8)
                elif t == 700: self.press('c', L.ei_event_keyboard_get_key(v), L.ei_event_keyboard_get_key_is_press(v))
            L.ei_event_unref(v)
        if self.on and (dx or dy): self.moved(dx, dy)
        return not cond & GLib.IOCondition.HUP
    def press(self, k, n, down): (self.held.add if down else self.held.discard)((k, n)); self.say(k, n, bool(down))
    def run(self):
        buf = [b'']
        def told(fd, cond):
            d = os.read(0, 4096)
            if not d: self.loop.quit(); return False
            buf[0] += d; *l, buf[0] = buf[0].split(b'\n'); [self.back(json.loads(x).get('back')) for x in l if x]; return True
        GLib.io_add_watch(GLib.IOChannel.unix_new(0), 0, GLib.IOCondition.IN | GLib.IOCondition.HUP, told); self.loop.run()
        try: self.ask('Close')
        except GLib.Error: pass
if __name__ == '__main__': Edge(json.loads(sys.argv[1])).run()

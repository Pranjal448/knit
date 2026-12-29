"""GNOME's own doors for remote control and screen capture."""
from gi.repository import Gio, GLib
RD, SC = 'org.gnome.Mutter.RemoteDesktop', 'org.gnome.Mutter.ScreenCast'; V = GLib.Variant
class Remote:
    """A remote-control session; with a picture if asked."""
    def __init__(self):
        self.b = Gio.bus_get_sync(Gio.BusType.SESSION); self.path = self.call(RD, '/org/gnome/Mutter/RemoteDesktop', RD, 'CreateSession').unpack()[0]; self.stream = None; self.over = False
        self.b.signal_subscribe(RD, RD + '.Session', 'Closed', self.path, None, 0, lambda *a: setattr(self, 'over', True))
    def call(self, name, path, face, how, args=None): return self.b.call_sync(name, path, face, how, args, None, 0, 5000, None)
    def picture(self, extra, ready, cursor=1, connector='', area=None):
        """The screen itself, or an extra one; ready(node) comes after start()."""
        i = self.call(RD, self.path, 'org.freedesktop.DBus.Properties', 'Get', V('(ss)', (RD + '.Session', 'SessionId'))).unpack()[0]; s = self.call(SC, '/org/gnome/Mutter/ScreenCast', SC, 'CreateSession', V('(a{sv})', ({'remote-desktop-session-id': V('s', i)},))).unpack()[0]; o = {'cursor-mode': V('u', cursor)}
        self.stream = (self.call(SC, s, SC + '.Session', 'RecordVirtual', V('(a{sv})', (o,))) if extra else self.call(SC, s, SC + '.Session', 'RecordArea', V('(iiiia{sv})', (0, 0, *area, o))) if area else self.call(SC, s, SC + '.Session', 'RecordMonitor', V('(sa{sv})', (connector, o)))).unpack()[0]
        self.b.signal_subscribe(SC, SC + '.Stream', 'PipeWireStreamAdded', self.stream, None, 0, lambda c, n, p, f, s, a: ready(a.unpack()[0]))
    def start(self): self.call(RD, self.path, RD + '.Session', 'Start')
    def stop(self):
        try: self.call(RD, self.path, RD + '.Session', 'Stop')
        except GLib.Error: pass
        self.over = True
    def tell(self, how, sig, *a): self.b.call(RD, self.path, RD + '.Session', how, V(sig, a), None, 0, 2000, None, None)
    # input
    def move(self, dx, dy): self.tell('NotifyPointerMotionRelative', '(dd)', dx, dy)
    def point(self, x, y): self.tell('NotifyPointerMotionAbsolute', '(sdd)', self.stream, x, y)
    def button(self, n, down): self.tell('NotifyPointerButton', '(ib)', n, down)
    def scroll(self, dx, dy, end=False): self.tell('NotifyPointerAxis', '(ddu)', dx, dy, 1 if end else 0)
    def touch(self, how, slot, x=0, y=0): self.tell('NotifyTouch' + how, '(u)' if how == 'Up' else '(sudd)', *((slot,) if how == 'Up' else (self.stream, slot, x, y)))
    def sym(self, n, down): self.tell('NotifyKeyboardKeysym', '(ub)', n, down)
    def key(self, n, down): self.tell('NotifyKeyboardKeycode', '(ub)', n, down)
    def text(self, s):
        for c in s: n = {'\n': 0xff0d, '\t': 0xff09, '\b': 0xff08}.get(c) or (ord(c) if 32 <= ord(c) < 127 or 160 <= ord(c) < 256 else 0x01000000 | ord(c)); self.sym(n, True); self.sym(n, False)

"""A keyboard and a mouse that the kernel takes for real ones (uinput). They work everywhere on the laptop, also on the lock screen."""
import fcntl, os, struct, threading
UI = lambda n, size, d=1: d << 30 | size << 16 | 0x55 << 8 | n
CREATE, DESTROY, SETUP = UI(1, 0, 0), UI(2, 0, 0), UI(3, 92); BIT = lambda n: UI(n, 4)
CHARS = {}
for row, codes in (('1234567890-=', range(2, 14)), ('qwertyuiop[]', range(16, 28)), ("asdfghjkl;'`", range(30, 42)), ('\\zxcvbnm,./', range(43, 54))):
    for c, n in zip(row, codes): CHARS[c] = (n, False)
for a, b in zip('!@#$%^&*()_+{}:"~|<>?', '1234567890-=[];\'`\\,./'): CHARS[a] = (CHARS[b][0], True)
for c in 'abcdefghijklmnopqrstuvwxyz': CHARS[c.upper()] = (CHARS[c][0], True)
CHARS.update({' ': (57, False), '\n': (28, False), '\t': (15, False), '\b': (14, False)})
class Device:
    def __init__(self, name, product, keys, rels=()):
        self.fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK); self.held = set(); self.lock = threading.Lock(); io = lambda c, v=0: fcntl.ioctl(self.fd, c, v)
        io(BIT(100), 1); [io(BIT(101), k) for k in keys]
        if rels: io(BIT(100), 2); [io(BIT(102), r) for r in rels]
        else: io(BIT(100), 20)   # repeats while held
        fcntl.ioctl(self.fd, SETUP, struct.pack('HHHH80sI', 3, 0x1d6b, product, 1, name.encode(), 0)); io(CREATE)
    def send(self, *ev):
        with self.lock: os.write(self.fd, b''.join(struct.pack('llHHi', 0, 0, t, c, int(v)) for t, c, v in (*ev, (0, 0, 0))))
    def key(self, n, down): self.send((1, n, 1 if down else 0)); (self.held.add if down else self.held.discard)(n)
    def free(self): [self.key(n, False) for n in list(self.held)]
    def close(self):
        try: self.free(); fcntl.ioctl(self.fd, DESTROY); os.close(self.fd)
        except OSError: pass
class More(Device):
    """A device with positions: axes are {code: (least, most, resolution)}."""
    def __init__(self, name, ids, keys, axes, props=()):
        self.fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK); self.held = set(); self.lock = threading.Lock(); io = lambda c, v=0: fcntl.ioctl(self.fd, c, v); io(BIT(100), 1); [io(BIT(101), k) for k in keys]; io(BIT(100), 3); [io(BIT(110), p) for p in props]
        for c, (a, b, r) in axes.items(): io(BIT(103), c); fcntl.ioctl(self.fd, UI(4, 28), struct.pack('Hxxiiiiii', c, 0, a, b, 0, 0, r))
        fcntl.ioctl(self.fd, SETUP, struct.pack('HHHH80sI', *ids, name.encode(), 0)); io(CREATE); note_down(name)
class Pen(More):
    """A drawing tablet with pressure and tilt, as Krita, GIMP and Paintbox know it."""
    def __init__(self): super().__init__('Knit pen', (3, 0x1d6b, 0x4b03, 1), (320, 321, 330, 331, 332), {0: (0, 32767, 150), 1: (0, 32767, 150), 24: (0, 8191, 0), 26: (-90, 90, 57), 27: (-90, 90, 57)}, (0,)); self.near = 0
    def draw(self, x=0, y=0, press=0, tx=0, ty=0, how=1, buttons=0):
        """how: 0 away, 1 near, 2 touches; 3 and 4 the same with the rubber."""
        how = int(how); tool = 0 if not how else 321 if how > 2 else 320; ev = []
        if self.near and self.near != tool: self.send((1, 330, 0), (3, 24, 0), (1, self.near, 0)); self.near = 0
        if not tool: return
        c = lambda v, a, b: int(max(a, min(b, float(v)))); down = how in (2, 4)
        if not self.near: ev.append((1, tool, 1)); self.near = tool
        self.send(*ev, (3, 0, c(x * 32767, 0, 32767)), (3, 1, c(y * 32767, 0, 32767)), (3, 24, c(press * 8191, 1, 8191) if down else 0), (3, 26, c(tx, -90, 90)), (3, 27, c(ty, -90, 90)), (1, 330, down), (1, 331, int(buttons) & 1), (1, 332, int(buttons) >> 1 & 1))
class Pad(More):
    """A game controller that Steam and other games take for an Xbox one."""
    KEYS = {'a': 304, 'b': 305, 'x': 307, 'y': 308, 'lb': 310, 'rb': 311, 'back': 314, 'start': 315, 'guide': 316, 'ls': 317, 'rs': 318}; AX = {'lx': 0, 'ly': 1, 'lt': 2, 'rx': 3, 'ry': 4, 'rt': 5, 'hx': 16, 'hy': 17}
    def __init__(self): s = (-32768, 32767, 0); super().__init__('Microsoft X-Box 360 pad', (3, 0x045e, 0x028e, 0x110), self.KEYS.values(), {0: s, 1: s, 3: s, 4: s, 2: (0, 255, 0), 5: (0, 255, 0), 16: (-1, 1, 0), 17: (-1, 1, 0)})
    def play(self, *l):
        """name, value, name, value …: buttons 0 or 1, sticks -1..1, triggers 0..1"""
        ev = []
        for n, v in zip(l[::2], l[1::2]):
            v = float(v)
            if n in self.KEYS: ev.append((1, self.KEYS[n], v > .5)); (self.held.add if v > .5 else self.held.discard)(self.KEYS[n])
            elif n in self.AX: c = self.AX[n]; ev.append((3, c, round(max(-1, min(1, v)) * (1 if c > 15 else 255 if c in (2, 5) else 32767))))
        ev and self.send(*ev)
def note_down(name):
    """For tests: the desktop does not get to see it, a file does."""
    if not os.environ.get('KNIT_DEAF'): return
    import glob, time; end = time.monotonic() + 3
    while time.monotonic() < end:
        for n in glob.glob('/sys/class/input/event*/device/name'):
            try:
                if open(n).read().strip() == name:
                    f = os.open('/dev/input/' + n.split('/')[4], os.O_RDONLY); fcntl.ioctl(f, 0x40044590, 1); threading.Thread(target=note, args=(f,), daemon=True).start(); return
            except OSError: pass
        time.sleep(.02)
    raise OSError('the device could not be taken')
def note(f):
    while True:
        try: b = os.read(f, 24)
        except OSError: return
        if len(b) == 24: _, _, t, c, v = struct.unpack('llHHi', b); t and open(os.environ['KNIT_DEAF'], 'a').write(f'{t} {c} {v}\n')
class Hands:
    def __init__(self): self.k = Device('Knit phone keyboard', 0x4b01, range(1, 249)); self.m = Device('Knit phone mouse', 0x4b02, range(272, 280), (0, 1, 6, 8, 11, 12)); os.environ.get('KNIT_DEAF') and self.deaf(); self.p = self.j = None; self.rx = self.ry = self.sx = self.sy = self.wx = self.wy = 0.0
    def deaf(self):
        """For tests: takes the two devices away from the desktop before anything is sent, and writes down what they do."""
        import glob, time; end = time.monotonic() + 3; got = {}
        while len(got) < 2 and time.monotonic() < end:   # pen and gamepad are only made when used
            for n in glob.glob('/sys/class/input/event*/device/name'):
                try: t = open(n).read().strip(); f = t.startswith('Knit') and t not in got and os.open('/dev/input/' + n.split('/')[4], os.O_RDONLY); f and (fcntl.ioctl(f, 0x40044590, 1), got.update({t: f}))
                except OSError: pass
            time.sleep(.02)
        if len(got) < 2: self.close(); raise OSError('the devices could not be taken')
        for f in got.values(): threading.Thread(target=note, args=(f,), daemon=True).start()
    def order(self, o):
        """The same orders as for the picture, as far as they make sense without one."""
        k = o[0]
        if k == 'm': self.rx += float(o[1]); self.ry += float(o[2]); x, y = int(self.rx), int(self.ry); self.rx -= x; self.ry -= y; (x or y) and self.m.send((2, 0, x), (2, 1, y))
        elif k == 'b': self.m.key({1: 272, 2: 274, 3: 273, 8: 275, 9: 276}.get(o[1], 272), o[2])
        elif k == 's':   # finger ways to 1/120 notches
            self.sx += float(o[1]) * 8; self.sy += float(o[2]) * 8; x, y = int(self.sx), int(self.sy); self.sx -= x; self.sy -= y; self.wx += x; self.wy += y; nx, ny = int(self.wx / 120), int(self.wy / 120); self.wx -= nx * 120; self.wy -= ny * 120
            if x or y: self.m.send((2, 12, x), (2, 11, -y), *([(2, 6, nx)] if nx else []), *([(2, 8, -ny)] if ny else []))
        elif k == 'c': 0 < int(o[1]) < 249 and self.k.key(int(o[1]), o[2])
        elif k == 'z': self.p = self.p or Pen(); self.p.draw(*o[1:])
        elif k == 'j': self.j = self.j or Pad(); self.j.play(*o[1:])
        elif k == 'x': return self.text(str(o[1]))
        return ''
    def text(self, s):
        """Types what a US keyboard has; the rest is returned."""
        rest = ''
        for c in s:
            if c not in CHARS or rest: rest += c; continue
            n, up = CHARS[c]; up and self.k.key(42, True); self.k.key(n, True); self.k.key(n, False); up and self.k.key(42, False)
        return rest
    def close(self): [d.close() for d in (self.k, self.m, self.p, self.j) if d]

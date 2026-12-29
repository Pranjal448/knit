"""Devices made of Python that lend and borrow like the real app, and test-only input devices."""
import asyncio, fcntl, json, math, os, struct, time
from fake import Phone
class Gear(Phone):
    """ports: its own list. Every lent microphone gives a tone, every camera its pictures; all that is borrowed is kept."""
    def __init__(self, n, ports, **k): super().__init__(f'g{n}', f'Device {n}', **k); self.ports = ports; self.got = {}; self.orders = []; self.board = []; self.lent = {}; self.ends = {}; self.tone = 300 + 100 * n; self.sent = {}; self.no = False
    async def go(self): self.main, _ = await self.ch('main'); await self.tell(); self.task = asyncio.ensure_future(self.listen()); return self
    async def tell(self): await self.main.send({'t': 'state', 'v': {'battery': 50, 'w': 400, 'h': 800, 'ports': self.ports}})
    async def listen(self):
        while (f := await self.main.get()):
            m = f[1]
            if f[0] == 0 and m.get('t') == 'board': self.board = m['v']
            elif f[0] == 0 and m.get('t') == 'ping': self.main.put({'t': 'pong', 'v': m['v']})
            elif f[0] == 0 and m.get('t') == 'mouse': self.orders.append(m['v'])
            elif f[0] == 0 and m.get('t') == 'do':
                a = m['act']; p = next((x for x in self.ports if x['id'] == m.get('port')), {})
                if a == 'hands': self.orders += m['v']; continue
                if a in ('lend', 'borrow') and self.no: self.main.put({'t': 'done', 'n': m['n'], 'ok': False, 'say': 'No, thank you.'}); continue
                if a == 'lend' and p.get('kind') in ('keys', 'mouse', 'pad'): self.lent[p['id']] = True
                elif a == 'lend': asyncio.ensure_future(self.lend(m, p))
                elif a == 'lendoff': self.lent.pop(m['port'], None)
                elif a == 'borrow': asyncio.ensure_future(self.borrow(m, p))
                self.main.put({'t': 'done', 'n': m['n'], 'ok': True, 'say': ''})
    async def lend(self, m, p):
        l = await self.open({'ch': 'wire', 'sid': m['sid']}); self.lent[p['id']] = l; n = 0; t = time.monotonic(); keys = 0; cam = p['kind'] == 'cam'; await l.send({'size': [640, 480], 'turn': 90} if cam else {'audio': 48000, 'ch': 1}); want = [True]
        async def ask():
            while (f := await l.get()): want[0] = want[0] or f[1] == ['idr']
            want.append(0)
        asyncio.ensure_future(ask())
        while not l.shut and len(want) == 1:
            if cam: d = struct.pack('>BQ', want[0], n) + bytes([want[0]]) * 3000; keys += want[0]; want[0] = False
            else: d = struct.pack('<480h', *(int(9000 * math.sin(2 * math.pi * self.tone * (n * 480 + i) / 48000)) for i in range(480)))
            l.put(d); n += 1; self.sent[p['id']] = (n, keys); await asyncio.sleep(max(0, t + n * (.033 if cam else .01) - time.monotonic()))
        self.lent.pop(p['id'], None); l.close()
    async def borrow(self, m, p):
        l = await self.open({'ch': 'wire', 'sid': m['sid']}); g = self.got.setdefault(p['id'], {}); g['n'] = 0; g['data'] = bytearray(); g['on'] = True; g['who'] = m.get('who'); self.ends[p['id']] = l; h = await l.get(); g['head'] = h and h[1]
        while (f := await l.get()):
            if f[0]:
                g['n'] += 1; g.setdefault('first', bytes(f[1][:10])); g['data'] += f[1]
                if g.get('slow'): await asyncio.sleep(g['slow'])
        g['on'] = False
    def plug(self, a, b, n=1): self.main.put({'t': 'do', 'to': 'laptop', 'act': 'plug', 'v': {'from': a, 'to': b}, 'n': n})
def pitch(d, hz=48000, ch=1):
    """The tone in raw sound."""
    v = struct.unpack(f'<{len(d) // 2}h', bytes(d[:len(d) // 2 * 2]))[::ch]; v = v[len(v) // 3:]; peak = max(map(abs, v), default=0)
    if peak < 200: return 0
    up = [i for i in range(1, len(v)) if v[i - 1] < 0 <= v[i]]; return round((len(up) - 1) * hz / (up[-1] - up[0])) if len(up) > 3 else 0
class Dev:
    """A plugged-in keyboard, mouse or controller that exists only for the test. Refuses to press anything unless Knit holds it, so nothing reaches the desktop."""
    def __init__(self, name, keys=(), rel=(), ab=()):
        self.fd = os.open('/dev/uinput', os.O_RDWR | os.O_NONBLOCK); i = lambda r, v: fcntl.ioctl(self.fd, r, v)
        for t, l, r in ((1, keys, 0x40045565), (2, rel, 0x40045566), (3, ab, 0x40045567)):
            if l: i(0x40045564, t); [i(r, c) for c in l]
        a = [0] * 256
        for c in ab: a[c] = 32767; a[128 + c] = -32768
        os.write(self.fd, struct.pack('80sHHHHI256i', name.encode(), 3, 0x4b, len(name), 1, 0, *a)); i(0x5501, 0) if False else fcntl.ioctl(self.fd, 0x5501); time.sleep(.4)
        b = bytearray(64); fcntl.ioctl(self.fd, 0x8040552c, b); d = '/sys/devices/virtual/input/' + b.split(b'\0')[0].decode(); self.file = '/dev/input/' + next(x for x in os.listdir(d) if x.startswith('event'))
    def held(self):
        f = os.open(self.file, os.O_RDONLY | os.O_NONBLOCK)
        try: fcntl.ioctl(f, 0x40044590, 1); fcntl.ioctl(f, 0x40044590, 0); return False
        except OSError: return True
        finally: os.close(f)
    def do(self, *ev, force=False):
        assert force or self.held(), 'Knit does not hold this device'
        for t, c, v in ev: os.write(self.fd, struct.pack('llHHi', 0, 0, t, c, v))
        os.write(self.fd, struct.pack('llHHi', 0, 0, 0, 0, 0))
    def close(self): fcntl.ioctl(self.fd, 0x5502); os.close(self.fd)

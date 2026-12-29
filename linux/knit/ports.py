"""What this computer can lend to other devices and what it can take from them. The hub uses this for the laptop, guest.py for every other computer.
A port is {id, kind, name, main}. What gives: mic, sound (what it plays), out (a loudspeaker of its own in the sound settings), cam, keys, mouse, pad, screen. What takes: speaker, vmic, vcam, hands, vpad, show."""
import asyncio, fcntl, glob, hashlib, json, os, re, struct, subprocess, sys, time
from . import ears, wire
GIVES = ('mic', 'sound', 'out', 'cam', 'keys', 'mouse', 'pad', 'screen'); FITS = {'mic': ('vmic', 'speaker'), 'sound': ('speaker', 'vmic'), 'out': ('speaker',), 'cam': ('vcam', 'show'), 'keys': ('hands',), 'mouse': ('hands',), 'pad': ('vpad',), 'screen': ('show',)}
AUDIO = {'mic', 'sound', 'out'}; HANDS = {'keys', 'mouse', 'pad'}
TEST = os.environ.get('KNIT_FAKE_INPUT')   # tests: only input devices with this in their name are seen
class Refused(Exception): pass
def clean(s, n=60): return re.sub(r'["\\{}\x00-\x1f]', ' ', str(s)).strip()[:n]
# sound: pw-dump tells everything once, then each change
class Sound:
    def __init__(self, changed): self.all = {}; self.changed = changed; self.p = None
    async def run(self):
        while True:
            try: self.p = p = await asyncio.create_subprocess_exec(*ears.DIE, 'pw-dump', '-m', '-N', stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, limit=64 << 20)
            except OSError: return
            self.all.clear(); part = []
            while (l := await p.stdout.readline()):
                part.append(l)
                if l.rstrip() != b']': continue
                try: new = json.loads(b''.join(part))
                except ValueError: new = []
                part = []; before = self.list(); [self.all.pop(x.get('id'), None) if x.get('info') is None else self.all.__setitem__(x['id'], x) for x in new if isinstance(x, dict) and 'id' in x]
                if self.list() != before: self.changed()
            await p.wait(); await asyncio.sleep(3)
    def main(self, what):
        for x in self.all.values():
            for m in x.get('metadata') or []:
                if m.get('key') == what and isinstance(m.get('value'), dict): return m['value'].get('name')
    def there(self, x, p):
        """A socket with nothing in it is not a device."""
        try: d = self.all.get(int(p.get('device.id')))
        except (TypeError, ValueError): return True
        r = [e for e in (((d or {}).get('info') or {}).get('params') or {}).get('EnumRoute', []) if p.get('card.profile.device') in e.get('devices', [])]; return not r or any(e.get('available') != 'no' for e in r)
    def list(self):
        out = []; way = {'Audio/Source': 'mic', 'Audio/Source/Virtual': 'mic', 'Audio/Sink': 'speaker', 'Audio/Duplex': 'speaker'}
        for x in self.all.values():
            p = (x.get('info') or {}).get('props') or {}; k = way.get(p.get('media.class')); n = p.get('node.name') or ''
            if k and n and not n.startswith('knit_') and self.there(x, p): out.append({'id': f'{k}:{n}', 'kind': k, 'name': clean(p.get('node.description') or n), 'main': n == self.main('default.audio.source' if k == 'mic' else 'default.audio.sink')})
        return sorted(out, key=lambda x: (not x['main'], x['name']))
    def serial(self, name): return next((str(p.get('object.serial', x['id'])) for x in self.all.values() if (p := (x.get('info') or {}).get('props') or {}).get('node.name') == name), None)
    def number(self, name): return next((x['id'] for x in self.all.values() if ((x.get('info') or {}).get('props') or {}).get('node.name') == name), None)
# cameras, keyboards, mice, controllers
def bits(s): return int(''.join(w.zfill(16) for w in s.split()), 16) if s.split() else 0
def inputs():
    """{port id: (kind, name, [event files])}; parts of one device with the same task belong together."""
    try: text = open('/proc/bus/input/devices').read()
    except OSError: return {}
    out = {}; extra = []
    for b in text.split('\n\n'):
        g = lambda k: (re.search(rf'^{k}(.*)$', b, re.M) or [0, ''])[1].strip(); name = g('N: Name=').strip('"'); phys = g('P: Phys='); where = g('S: Sysfs='); ev = re.search(r'event\d+', g('H: Handlers=')); keys, rel, ab = bits(g('B: KEY=')), bits(g('B: REL=')), bits(g('B: ABS='))
        if not ev or (TEST not in name if TEST else name.startswith('Knit') or '/virtual/' in where and '/uhid/' not in where): continue
        file = '/dev/input/' + ev[0]; base = (g('U: Uniq=') or phys.split('/')[0] or name) + g('I: ')[:40]; has = lambda n: keys >> n & 1; own = 'i2c' in phys or 'serio' in phys or 'isa0060' in phys
        if all(has(n) for n in (16, 30, 44, 50, 57, 28)): k = 'keys'
        elif has(304) and ab & 3: k = 'pad'
        elif has(272) and rel & 3 == 3 or has(325) and has(330) and ab & 3 == 3: k = 'mouse'
        else:
            if phys.startswith('usb') or TEST: extra.append((base, file))
            continue
        if own and k == 'mouse' and not has(325): continue   # the second face of a touchpad
        i = k + ':' + hashlib.md5((base + k).encode()).hexdigest()[:10]; o = out.setdefault(i, (k, {'keys': 'Built-in keyboard', 'mouse': 'Built-in touchpad'}.get(k, name) if own else re.sub(r'\s+(Keyboard|Mouse)$', '', name) or name, [], base)); o[2].append(file)
    for base, file in extra: next((o[2].append(file) for o in out.values() if o[0] == 'keys' and o[3] == base), None)   # its volume keys and the like
    return out
def cameras():
    out = []
    for d in sorted(glob.glob('/sys/class/video4linux/video*'), key=lambda d: int(re.sub(r'\D', '', d.rsplit('/', 1)[1]))):
        try: n, i = open(d + '/name').read().strip(), open(d + '/index').read().strip()
        except OSError: continue
        if i == '0' and '/virtual/' not in os.path.realpath(d): real = os.path.realpath(d + '/device'); out.append({'id': 'cam:' + hashlib.md5((real + n).encode()).hexdigest()[:10], 'kind': 'cam', 'name': clean(n.split(':')[0]), 'main': not out, 'file': '/dev/' + d.rsplit('/', 1)[1]})
    if (t := os.environ.get('KNIT_FAKE_CAMERA')): out = [{'id': 'cam:test', 'kind': 'cam', 'name': 'Test camera', 'main': True, 'file': t}]
    return out
class Ports:
    """Everything of one computer. changed() is called when something was plugged in or pulled out."""
    def __init__(self, changed): self.changed = changed; self.sound = Sound(changed); self.seen = None; self.hands = {}; self.now = []; self.take = None
    async def run(self):
        asyncio.ensure_future(self.sound.run())
        while True:
            try: seen = (os.listdir('/dev/input'), [x for x in os.listdir('/dev') if x.startswith('video')])
            except OSError: seen = ([], [])
            if seen != self.seen: await asyncio.sleep(.3 if self.seen else 0); self.seen = seen; self.look(); self.changed()
            await asyncio.sleep(1)
    def look(self): self.inputs = inputs(); self.cams = cameras()
    def list(self):
        if self.seen is None: self.look(); self.seen = ()
        s = self.sound.list(); say = {'keys': 'Keyboard', 'mouse': 'Mouse', 'pad': 'Controller'}
        out = [x for x in s if x['kind'] == 'mic'] + [{k: v for k, v in c.items() if k != 'file'} for c in self.cams] + [{'id': i, 'kind': o[0], 'name': clean(o[1]) or say[o[0]], 'main': False} for i, o in self.inputs.items()]
        out += [{'id': 'sound', 'kind': 'sound', 'name': 'What it plays, there too', 'main': True}, {'id': 'out', 'kind': 'out', 'name': 'What it plays, only there', 'main': False}] if s or self.sound.all else []
        if os.environ.get('XDG_SESSION_TYPE') != 'tty': out += [{'id': 'screen', 'kind': 'screen', 'name': 'Its screen', 'main': True}, {'id': 'show', 'kind': 'show', 'name': 'screen', 'main': True}]
        out += [x for x in s if x['kind'] == 'speaker'] + ([{'id': 'vmic', 'kind': 'vmic', 'name': 'microphone', 'main': True}] if self.sound.all else []) + [{'id': 'vcam', 'kind': 'vcam', 'name': 'camera', 'main': True}] + ([{'id': 'hands', 'kind': 'hands', 'name': 'keyboard and mouse', 'main': True}, {'id': 'vpad', 'kind': 'vpad', 'name': 'controller', 'main': True}] if os.access('/dev/uinput', os.W_OK) else [])
        return out
    def sound_names(self): return [((x.get('info') or {}).get('props') or {}).get('node.name') for x in self.sound.all.values()]
    def port(self, i): return next((x for x in self.list() if x['id'] == i), None)
    # lending
    async def lend(self, i, label=''):
        """A Source for a microphone, a camera or the sound."""
        x = self.port(i)
        if not x: raise Refused('It is not plugged in any more.')
        if x['kind'] == 'cam': return await Film(next(c['file'] for c in self.cams if c['id'] == i)).begin()
        if x['kind'] in AUDIO: return await Voice(self, x, label).begin()
        raise Refused('This cannot be lent.')
    # taking
    def borrow(self, i, head, name):
        """Something with give(data) and close() that uses what comes."""
        x = self.port(i)
        if not x: raise Refused('It is not plugged in any more.')
        if x['kind'] in ('speaker', 'vmic'): return Heard(self, x, head, name)
        if x['kind'] == 'vcam': return Seen(head, name)
        raise Refused('This cannot be done here.')
class Source:
    """An own process whose output becomes frames; head tells what comes."""
    head = {}
    async def get(self): raise NotImplementedError
    def order(self, o): pass
    def close(self):
        try: self.p.kill()
        except (OSError, AttributeError, ProcessLookupError): pass
class Voice(Source):
    def __init__(self, ports, x, label): self.ports, self.x, self.label = ports, x, clean(label or 'Knit', 60)
    async def begin(self):
        k = self.x['kind']; self.head = {'audio': 48000, 'ch': 1 if k == 'mic' else 2}; q = {'mic': 'node.name = knit_lend, media.name = "Lent to other devices"', 'sound': 'stream.capture.sink = true, node.name = knit_sound, media.name = "Sound for other devices"', 'out': None}[k]; self.node = f'knit_out_{hashlib.md5(self.label.encode()).hexdigest()[:8]}'
        if k == 'out': q = f'media.class = Audio/Sink, node.name = {self.node}, node.description = "{self.label}", node.nick = "{self.label}", node.virtual = true'
        t = self.ports.sound.serial(self.x['id'][4:]) if k == 'mic' else None
        self.p = await asyncio.create_subprocess_exec(*ears.DIE, 'pw-cat', '--record', *(['--target', t] if t else []), '--raw', '--format', 's16', '--rate', '48000', '--channels', str(self.head['ch']), '--latency', '10ms', '-P', '{ ' + q + ' }', '-', stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, limit=1 << 16)
        if k == 'out': asyncio.ensure_future(self.first())
        return self
    async def first(self):
        """Like a headset that is plugged in: it becomes the one that plays."""
        for _ in range(30):
            await asyncio.sleep(.1); n = self.ports.sound.number(self.node)
            if n is not None: await asyncio.to_thread(subprocess.run, ['wpctl', 'set-default', str(n)], capture_output=True); return
    async def get(self):
        n = 960 * self.head['ch']
        try: return 1, await self.p.stdout.readexactly(n)
        except asyncio.IncompleteReadError: return None
class Film(Source):
    def __init__(self, file): self.file = file
    async def begin(self):
        self.p = await asyncio.create_subprocess_exec(sys.executable, '-m', 'knit.ports', 'cam', self.file, stdin=subprocess.PIPE, stdout=subprocess.PIPE, limit=wire.LIMIT, env={**os.environ, 'PYTHONPATH': os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}); f = await self.get()
        if not f or f[0] or 'size' not in f[1]: self.close(); raise Refused((f[1].get('no') if f and not f[0] else '') or 'The camera does not start. Another program may be using it.')
        self.head = f[1]; return self
    async def get(self):
        try: n, k = struct.unpack('>IB', await self.p.stdout.readexactly(5)); d = await self.p.stdout.readexactly(n); return (1, d) if k else (0, json.loads(d))
        except asyncio.IncompleteReadError: return None
    def order(self, o):
        try: self.p.stdin.write(json.dumps(o).encode() + b'\n')
        except (OSError, RuntimeError): pass
class Heard:
    """Sound that comes: from one loudspeaker, or as a microphone that programs can choose."""
    def __init__(self, ports, x, head, name):
        hz, ch = max(8000, min(48000, int(head.get('audio') or 48000))), 2 if int(head.get('ch') or 1) == 2 else 1; name = clean(name); a = ['--rate', str(hz), '--channels', str(ch), '--latency', '20ms']; t = None
        if x['kind'] == 'vmic': q = f'media.class = Audio/Source, node.name = knit_mic_{hashlib.md5(name.encode()).hexdigest()[:8]}, node.description = "{name}", node.nick = "{name}", node.virtual = true'
        else: q = f'node.name = knit_play, media.name = "{name}"'; t = ports.sound.serial(x['id'][8:])
        self.p = subprocess.Popen([*ears.DIE, 'pw-cat', '--playback', *(['--target', t] if t else []), '--raw', '--format', 's16', *a, '-P', '{ ' + q + ' }', '-'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0); fcntl.fcntl(self.p.stdin, 1031, 8192 * ch); os.set_blocking(self.p.stdin.fileno(), False)
    def give(self, d): ears.say(self.p, d)
    def dead(self): return self.p.poll() is not None
    def close(self): self.p.kill(); self.p.wait()
class Seen:
    """Pictures that come: a camera that programs can choose. Several at once each get their own."""
    used = {}
    def __init__(self, head, name):
        w, h = head.get('size') or (1280, 720); turn = int(head.get('turn') or 0); free = [d for d in ears.loop_devices() if d not in Seen.used or Seen.used[d].poll() is not None]; d = os.environ.get('KNIT_CAMERA') or (free[0] if free else 'pipewire'); self.p = subprocess.Popen([*ears.DIE, sys.executable, '-m', 'knit.ears', d, str(turn), str(w), str(h), str(int(bool(head.get('mirror')))), clean(name)], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, 'PYTHONPATH': os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}); Seen.used[d] = self.p; os.set_blocking(self.p.stdin.fileno(), False); fcntl.fcntl(self.p.stdin, 1031, 1 << 20); self.rest = b''; self.skip = False; self.lost = None
    def give(self, d):
        """Never waits: if the program behind is too slow, pictures are left out up to the next whole one."""
        self.pour()
        if self.rest: self.skip = True; return
        if self.skip:
            if not d[0]: return self.lost and self.lost()
            self.skip = False
        self.rest = struct.pack('>I', len(d) - 9) + d[9:]; self.pour()
    def pour(self):
        try:
            while self.rest: self.rest = self.rest[os.write(self.p.stdin.fileno(), self.rest):]
        except BlockingIOError: pass
        except OSError: self.rest = b''
    def dead(self): return self.p.poll() is not None
    def close(self): self.p.kill(); self.p.wait()
# hands: keyboards, mice and controllers are read as the kernel gives them
GRAB = 0x40044590
class Hand:
    """One plugged-in keyboard, mouse or controller. put(list) gets its orders; while away it works only there. Ctrl Alt K calls turn()."""
    PAD = {304: 'a', 305: 'b', 307: 'x', 308: 'y', 310: 'lb', 311: 'rb', 314: 'back', 315: 'start', 316: 'guide', 317: 'ls', 318: 'rs'}; AX = {0: 'lx', 1: 'ly', 2: 'lt', 3: 'rx', 4: 'ry', 5: 'rt', 16: 'hx', 17: 'hy'}
    def __init__(self, files, kind, put, turn, gone):
        self.put, self.turn, self.gone, self.kind = put, turn, gone, kind; self.away = False; self.want = False; self.held = set(); self.f = {}; self.dx = self.dy = self.sx = self.sy = 0; self.list = []; self.later = False; loop = self.loop = asyncio.get_running_loop()
        for n in files:
            try: fd = os.open(n, os.O_RDONLY | os.O_NONBLOCK)
            except PermissionError: self.close(); raise Refused('Linux does not let Knit read this device. Your account must be in the group "input".')
            except OSError: continue
            self.f[fd] = Touch(fd) if kind == 'mouse' and has_touch(fd) else None; loop.add_reader(fd, self.read, fd)
        if not self.f: raise Refused('It is not plugged in any more.')
        self.range = {}
        if kind == 'pad':
            for c in self.AX:
                b = bytearray(24)
                try: fcntl.ioctl(next(iter(self.f)), 0x80184540 + c, b); _, a, z, *_ = struct.unpack('6i', b); self.range[c] = (a, z)
                except OSError: pass
    def send_away(self, on):
        """Only when no key is down, or the desktop would believe it is held for ever."""
        self.want = on; self.settle()
    def settle(self):
        if self.want == self.away or self.held: return
        for fd in self.f:
            try: fcntl.ioctl(fd, GRAB, 1 if self.want else 0)
            except OSError: pass
        self.away = self.want
    def read(self, fd):
        try: b = os.read(fd, 24 * 64)
        except BlockingIOError: return
        except OSError: self.close(); self.gone(); return
        t = self.f.get(fd)
        for o in range(0, len(b) - 23, 24):
            _, _, k, c, v = struct.unpack_from('llHHi', b, o)
            if t: t.event(k, c, v, self.add)
            elif k == 1:
                if v == 2: continue
                (self.held.add if v else self.held.discard)(c)
                if v and c == 37 and self.held & {29, 97} and self.held & {56, 100}: self.away and [self.add(['c', x, False]) for x in self.held - {37}]; self.held.discard(37); self.turn(); continue
                if self.kind == 'pad': c in self.PAD and self.add(['j', self.PAD[c], v])
                elif c >= 272 and c < 280: self.add(['b', {272: 1, 274: 2, 273: 3, 275: 8, 276: 9}.get(c, 1), bool(v)])
                elif c < 249: self.add(['c', c, bool(v)])
            elif k == 2:
                if c == 0: self.dx += v
                elif c == 1: self.dy += v
                elif c == 11: self.sy -= v / 8
                elif c == 12: self.sx += v / 8
                elif c in (6, 8) and not fine(fd): self.sx, self.sy = self.sx + (v * 15 if c == 6 else 0), self.sy - (v * 15 if c == 8 else 0)
            elif k == 3 and self.kind == 'pad' and c in self.range: a, z = self.range[c]; self.add(['j', self.AX[c], (v - a) / (z - a or 1) if c in (2, 5) and a >= 0 else v if c > 15 else 2 * (v - a) / (z - a or 1) - 1])
        self.flush(); self.settle()
    def add(self, o):
        if o[0] == 'm': self.dx += o[1]; self.dy += o[2]
        elif o[0] == 's': self.sx += o[1]; self.sy += o[2]
        else: self.move(); self.list.append(o)
    def move(self):
        if self.dx or self.dy: self.list.append(['m', round(self.dx, 2), round(self.dy, 2)]); self.dx = self.dy = 0
        if self.sx or self.sy: self.list.append(['s', round(self.sx, 2), round(self.sy, 2)]); self.sx = self.sy = 0
    def flush(self, now=False):
        """A fast mouse reports a thousand times a second; 125 are enough for the network, but a key never waits."""
        if self.later and not now and not self.list: return
        if not now and not self.list and (self.dx or self.dy or self.sx or self.sy): self.later = True; self.loop.call_later(.008, self.flush, True); return
        self.later = False if now else self.later; self.move(); l, self.list = self.list, []
        if l and self.away: self.put(l)
    def close(self):
        for fd in list(self.f):
            self.loop.remove_reader(fd)
            try: self.away and fcntl.ioctl(fd, GRAB, 0)
            except OSError: pass
            os.close(fd)
        self.f = {}; self.away = False
def has(fd, kind, n):
    b = bytearray(96)
    try: fcntl.ioctl(fd, 0x80604520 + kind, b)
    except OSError: return False
    return bool(b[n // 8] >> n % 8 & 1)
def has_touch(fd): return has(fd, 1, 325)
FINE = {}
def fine(fd): return has(fd, 2, 11)
class Touch:
    """A touchpad as a mouse: one finger moves, two scroll, a tap or a press clicks."""
    def __init__(self, fd):
        def ax(c):
            b = bytearray(24)
            try: fcntl.ioctl(fd, 0x80184540 + c, b); return struct.unpack('6i', b)[5] or 40
            except OSError: return 40
        self.rx, self.ry = ax(0), ax(1); self.x = self.y = self.ox = self.oy = None; self.n = self.most = 0; self.down = 0; self.way = 0; self.at = 0; self.gone = False
    def event(self, k, c, v, add):
        if k == 1:
            if c in (325, 333, 334): n = {325: 1, 333: 2, 334: 3}[c]; self.n = n if v else 0 if self.n == n else self.n; self.most = max(self.most, self.n); self.ox = None
            elif c == 330:
                if v: self.at = time.monotonic(); self.way = 0; self.most = self.n; self.ox = None
                elif time.monotonic() - self.at < .18 and self.way < 1.5 and not self.down: b = 3 if self.most == 2 else 1; add(['b', b, True]); add(['b', b, False])
            elif c in (272, 273): b = self.down if not v else 3 if c == 273 or self.n == 2 else 1; self.down = b if v else 0; add(['b', b or 1, bool(v)])
        elif k == 3 and c == 0: self.x = v
        elif k == 3 and c == 1: self.y = v
        elif k == 0 and self.x is not None and self.y is not None:
            if self.ox is not None and self.n:
                dx, dy = (self.x - self.ox) / self.rx, (self.y - self.oy) / self.ry; d = abs(dx) + abs(dy)   # millimetres
                if d < 15: self.way += d; f = 9 * min(2.5, .6 + d * .9); add(['m', dx * f, dy * f]) if self.n == 1 or self.down else add(['s', -dx * 14, -dy * 14]) if self.n == 2 else None
            self.ox, self.oy = (self.x, self.y) if self.n else (None, None)
def camera(file):
    """The process that films: frames as the hub knows them go to stdout."""
    import gi, threading; gi.require_version('Gst', '1.0'); gi.require_version('GstVideo', '1.0'); from gi.repository import GLib, Gst, GstVideo; Gst.init(None); out = sys.stdout.buffer; lock = threading.Lock(); told = [False]
    def put(k, d):
        with lock:
            try: out.write(struct.pack('>IB', len(d), k)); out.write(d); out.flush()
            except OSError: os._exit(0)
    src = file if not file.startswith('/dev/') else f'v4l2src device={file} ! image/jpeg,width=1280,height=720;video/x-raw,width=1280,height=720,framerate=[15/1,60/1];image/jpeg;video/x-raw ! decodebin'
    p = Gst.parse_launch(f'{src} ! videoconvert ! videorate max-rate=30 drop-only=true ! queue max-size-buffers=1 leaky=downstream ! x264enc name=e tune=zerolatency speed-preset=veryfast bitrate=4000 key-int-max=90 threads=2 ! video/x-h264,profile=baseline,stream-format=byte-stream,alignment=au ! h264parse config-interval=-1 ! video/x-h264,stream-format=byte-stream,alignment=au ! appsink name=o emit-signals=true sync=false max-buffers=4 drop=false'); loop = GLib.MainLoop()
    def got(s):
        x = s.emit('pull-sample'); b = x.get_buffer()
        if not told[0]: c = x.get_caps().get_structure(0); told[0] = True; put(0, json.dumps({'size': [c.get_int('width')[1], c.get_int('height')[1]], 'turn': 0}).encode())
        put(1, struct.pack('>BQ', not b.has_flags(Gst.BufferFlags.DELTA_UNIT), time.monotonic_ns() // 1000) + b.extract_dup(0, b.get_size())); return Gst.FlowReturn.OK
    p.get_by_name('o').connect('new-sample', got); b = p.get_bus(); b.add_signal_watch()
    def bad(_, m): e = m.parse_error(); print('camera:', e[0].message, file=sys.stderr); told[0] or put(0, json.dumps({'no': 'This camera is used by another program.' if 'busy' in str(e).lower() else 'The camera does not start.'}).encode()); loop.quit()
    b.connect('message::error', bad); b.connect('message::eos', lambda *_: loop.quit())
    def orders():
        for l in sys.stdin:
            if 'idr' in l: p.get_by_name('e').get_static_pad('src').send_event(GstVideo.video_event_new_upstream_force_key_unit(Gst.CLOCK_TIME_NONE, True, 0))
        GLib.idle_add(loop.quit)
    threading.Thread(target=orders, daemon=True).start(); p.set_state(Gst.State.PLAYING); loop.run(); p.set_state(Gst.State.NULL); os._exit(0)
if __name__ == '__main__': camera(sys.argv[2])

"""Films the screen, or an extra one, as H.264. A process of its own: orders come as JSON lines on stdin, frames go to stdout in the form of wire.py."""
import fcntl, json, os, struct, sys, threading, time
import gi; gi.require_version('Gst', '1.0'); from gi.repository import GLib, Gst
from .mutter import Remote
def lock(name, wait=0):
    """One at a time, over all processes: GNOME dies when a screen comes or goes while another is being arranged. The lock ends with the process."""
    f = os.open(os.path.join(os.environ.get('XDG_RUNTIME_DIR', '/tmp'), os.environ.get('KNIT_SOCKET', 'knit.sock') + '-' + name), os.O_CREAT | os.O_RDWR, 0o600); end = time.monotonic() + wait
    while True:
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f
        except OSError:
            if time.monotonic() >= end: os.close(f); return None
            time.sleep(.02)
class Eyes:
    def __init__(self, a):
        self.a = a; self.w, self.h = int(a.get('w') or 1920) // 2 * 2, int(a.get('h') or 1080) // 2 * 2; self.extra = a.get('mode') == 'extra'; self.fps = max(5, min(120, int(a.get('fps') or 60))); self.rate = int(a.get('rate') or 12000); self.loop = GLib.MainLoop(); self.out = os.fdopen(os.dup(1), 'wb', 0); self.lock = threading.Lock(); self.pl = None; self.size = None; self.held = set(); self.fingers = {}; self.hold = self.veil = False; self.view = (0, 0, 1, 1); self.piece = None; self.most = self.tight = 0; self.area = None; self.virtual = False
    def say(self, x, kind=0):
        d = json.dumps(x).encode() if kind == 0 else x
        with self.lock:
            try: self.out.write(struct.pack('>IB', len(d), kind) + d)
            except OSError: GLib.idle_add(self.loop.quit)
    def ready(self, node):
        full = f',width={self.w},height={self.h}' if self.extra or self.held_back else ''; low = 'videocrop name=crop ! ' + ('videoscale n-threads=4 name=scale ! capsfilter name=low ! ' if not self.held_back else '')
        self.pl = Gst.parse_launch(f'pipewiresrc name=in path={node} do-timestamp=true keepalive-time=500 always-copy=true ! video/x-raw,max-framerate={self.fps}/1{full} ! queue name=gate leaky=downstream max-size-buffers=2 max-size-time=0 max-size-bytes=0 ! {low}videoconvert n-threads=4 ! video/x-raw,format=NV12 ! x264enc name=enc tune=zerolatency speed-preset={'superfast' if self.a.get('sharp') else 'ultrafast'} threads=4 bitrate={self.rate} vbv-buf-capacity=120 key-int-max=1200 ! video/x-h264,profile=baseline ! h264parse config-interval=-1 ! video/x-h264,stream-format=byte-stream,alignment=au ! appsink name=out emit-signals=true sync=false max-buffers=4')
        self.pl.get_by_name('crop').get_static_pad('sink').add_probe(Gst.PadProbeType.EVENT_UPSTREAM, lambda p, i: Gst.PadProbeReturn.DROP if i.get_event().type == Gst.EventType.RECONFIGURE else Gst.PadProbeReturn.OK)   # else GNOME arranges the stream anew, which takes seconds
        self.a.get('part') and self.part(*self.a['part']); self.most = int(self.a.get('most') or 0); self.most and self.shrink(); self.pl.get_by_name('gate').get_static_pad('src').add_probe(Gst.PadProbeType.BUFFER, lambda *_: Gst.PadProbeReturn.DROP if self.hold or self.veil else Gst.PadProbeReturn.OK); self.pl.get_by_name('out').connect('new-sample', self.frame); b = self.pl.get_bus(); b.add_signal_watch(); b.connect('message::error', lambda b, m: (print('eyes:', m.parse_error()[0].message, file=sys.stderr), self.loop.quit())); b.connect('message::eos', lambda *_: self.loop.quit()); self.pl.set_state(Gst.State.PLAYING)
    def part(self, x0=0, y0=0, x1=1, y1=1):
        """Only a piece of the screen is sent, as sharp as it is."""
        W, H = self.full(); x0, y0, x1, y1 = (max(0.0, min(1.0, float(v))) for v in (x0, y0, x1, y1))
        if x1 - x0 < .04 or y1 - y0 < .04: x0 = y0 = 0; x1 = y1 = 1
        l, t, r, b = (int(v) // 8 * 8 for v in (x0 * W, y0 * H, W - x1 * W, H - y1 * H)); c = self.pl.get_by_name('crop'); [c.set_property(k, v) for k, v in (('left', l), ('top', t), ('right', r), ('bottom', b))]; self.view = (l / W, t / H, (W - l - r) / W, (H - t - b) / H); self.piece = (W - l - r, H - t - b); self.shrink(); self.key_frame()
    def full(self): return (self.w, self.h) if self.extra or self.held_back or self.virtual else self.area or self.mode or (self.w, self.h)
    def shrink(self):
        """Fewer points when the network is slow or the other screen is small: most = height at most, 0 = all."""
        c = self.pl and self.pl.get_by_name('low')
        if not c: return
        W, H = self.piece or self.full(); m = min(self.most or H, self.tight or H); c.set_property('caps', Gst.Caps.from_string('video/x-raw' if m >= H else f'video/x-raw,width={round(W * m / H) // 8 * 8},height={m // 8 * 8}'))
    def frame(self, sink):
        s = sink.emit('pull-sample'); c = s.get_caps().get_structure(0); size = [c.get_value('width'), c.get_value('height')]
        if size != self.size: self.size = size; self.say({'size': size})
        b = s.get_buffer()
        if self.held_back: return Gst.FlowReturn.OK
        self.say(struct.pack('>BQ', 0 if b.has_flags(Gst.BufferFlags.DELTA_UNIT) else 1, time.monotonic_ns() // 1000) + b.extract_dup(0, b.get_size()), 1); return Gst.FlowReturn.OK
    def key_frame(self):
        if self.pl: s = Gst.Structure.new_empty('GstForceKeyUnit'); s.set_value('all-headers', True); self.pl.get_by_name('out').get_static_pad('sink').push_event(Gst.Event.new_custom(Gst.EventType.CUSTOM_UPSTREAM, s))
    def order(self, m):
        """Touches 0..1 of the picture; everything pressed is remembered, so that nothing stays stuck."""
        r, k = self.r, m[0]
        if k == 'idr': return self.key_frame()
        if k == 'hold': self.hold = bool(m[1]); return
        if k == 'rate': return self.pl and self.pl.get_by_name('enc').set_property('bitrate', max(500, min(60000, int(m[1]))))
        if k == 'veil': self.veil = bool(m[1]); self.say({'veil': str(m[2]) if self.veil else ''}); self.veil or self.key_frame(); return
        if k == 'part': return self.pl and self.part(*m[1:5])
        if k == 'most': self.most = int(m[1]); return self.shrink()
        if k == 'tight': self.tight = int(m[1]); return self.shrink()
        if not self.size or self.veil or not self.a.get('hands', True): return
        W, H = (self.w, self.h) if self.extra else self.real(); x0, y0, vw, vh = self.view
        if k == 'p': m = ['p', x0 + m[1] * vw, y0 + m[2] * vh]
        elif k == 't' and m[2] != 'u': m = [*m[:3], x0 + m[3] * vw, y0 + m[4] * vh]
        if k == 'm': r.move(float(m[1]), float(m[2]))
        elif k == 'p': r.point(m[1] * W, m[2] * H)
        elif k == 'b': n = {1: 272, 2: 274, 3: 273, 8: 275, 9: 276}.get(m[1], 272); r.button(n, bool(m[2])); (self.held.add if m[2] else self.held.discard)(('b', n))
        elif k == 's': r.scroll(float(m[1]), float(m[2])); r.scroll(0, 0, True) if len(m) > 3 and m[3] else None
        elif k == 't':
            slot = int(m[1]) % 10
            if m[2] == 'd': self.fingers[slot] = 1; r.touch('Down', slot, m[3] * W, m[4] * H)
            elif slot in self.fingers: r.touch('Up', slot) if m[2] == 'u' else r.touch('Motion', slot, m[3] * W, m[4] * H); m[2] == 'u' and self.fingers.pop(slot)
        elif k == 'k': r.sym(int(m[1]), bool(m[2])); (self.held.add if m[2] else self.held.discard)(('k', int(m[1])))
        elif k == 'c': r.key(int(m[1]), bool(m[2])); (self.held.add if m[2] else self.held.discard)(('c', int(m[1])))
        elif k == 'x':
            from . import clip, hands; t = str(m[1])[:2000]; r.text(t) if all(c in hands.CHARS for c in t) else clip.paste(t)
    def real(self): return self.logical or self.size
    def where(self):
        """The size of the screen in GNOME's own points, which differ from pixels when it is enlarged."""
        self.logical = None; self.plug = ''; self.mode = None; self.alone = False
        try:
            _, mons, logs, props = self.displays(); l = next((l for l in logs if any(c[0] == self.a.get('plug') for c in l[5])), None) or next((l for l in logs if l[4]), logs[0]); self.plug = l[5][0][0]; m = next(m for m in mons if m[0][0] == self.plug); mode = next(x for x in m[1] if x[6].get('is-current')); w, h = mode[1], mode[2]; self.mode = (w, h); self.alone = l[3] == 0; self.keep = [(x[0], x[1], x[2], x[3], x[4], [(c[0], next(n[0] for m in mons if m[0][0] == c[0] for n in m[1] if n[6].get('is-current')), {}) for c in x[5]]) for x in logs]
            if l[3] in (1, 3, 5, 7): w, h = h, w
            self.logical = (w / l[2], h / l[2]) if props.get('layout-mode', 1) == 1 else (w, h)
        except (GLib.Error, StopIteration, IndexError): pass
    def others(self): return any(m[0][1] == 'MetaVendor' and m[0][0] != self.plug for m in self.displays()[1])
    def displays(self): return self.r.call('org.gnome.Mutter.DisplayConfig', '/org/gnome/Mutter/DisplayConfig', 'org.gnome.Mutter.DisplayConfig', 'GetCurrentState').unpack()
    def span(self, x): n = x[5][0][0]; m = next(z for q in self.displays()[1] if q[0][0] == n for z in q[1] if z[6].get('is-current')); w, h = (m[2], m[1]) if x[3] in (1, 3, 5, 7) else (m[1], m[2]); return w / x[2], h / x[2]
    def stand(self):
        """Puts the extra screen where its owner wants it, once GNOME has it."""
        from . import desk
        try:
            new = next((x for x in desk.state(self.r.b)[1] if x['virtual'] and [int(v) for v in x['mode'].split('@')[0].split('x')] == [self.w, self.h] and x['plug'] not in self.others0), None)
            if new: desk.arrange(new['plug'], self.a['side'], float(self.a.get('scale') or 1), bool(self.a.get('first')), self.r.b); return False
        except (GLib.Error, ValueError, StopIteration) as e: print('eyes: place:', e, file=sys.stderr); return False
        return time.monotonic() < self.until
    def mirror(self):
        """GNOME leaves out every third picture when it films a real screen, but not with an extra one. So an extra one is made to show the same as the real one, and that is filmed."""
        try:
            serial, mons, logs, props = self.displays(); old = {c for l in self.keep for c, *_ in l[5]}; new = next((m for m in mons if m[0][0] not in old and m[0][0].startswith('Meta') and any((x[1], x[2]) == self.mode for x in m[1])), None)
            if new:
                mode = next(x[0] for x in new[1] if (x[1], x[2]) == self.mode); l = [(*x[:5], x[5] + ([(new[0][0], mode, {})] if any(c == self.plug for c, *_ in x[5]) else [])) for x in self.keep]
                self.r.call('org.gnome.Mutter.DisplayConfig', '/org/gnome/Mutter/DisplayConfig', 'org.gnome.Mutter.DisplayConfig', 'ApplyMonitorsConfig', GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', (serial, 1, l, {}))); self.twin = new[0][0]; GLib.timeout_add(120, lambda: (setattr(self, 'held_back', False), self.key_frame(), False)[2]); GLib.timeout_add(500, self.settled); return False
        except (GLib.Error, StopIteration) as e: print('eyes: no mirror:', e, file=sys.stderr); return self.plain()
        return True if time.monotonic() < self.until else self.plain()
    def settled(self):
        """Whoever plugs in a screen, or takes one more extra one, gets GNOME's own arrangement; then this trick ends."""
        self.r.b.signal_subscribe('org.gnome.Mutter.DisplayConfig', 'org.gnome.Mutter.DisplayConfig', 'MonitorsChanged', '/org/gnome/Mutter/DisplayConfig', None, 0, lambda *_: GLib.timeout_add(300, self.still)); self.still(); self.let_go(); return False
    def still(self):
        try: ok = any({self.plug, self.twin} <= {c[0] for c in l[5]} for l in self.displays()[2])
        except GLib.Error: ok = True
        return False if ok or self.r.over else self.plain()
    def let_go(self):
        if self.step: os.close(self.step); self.step = None
        return False
    def leave(self):
        """Takes the own screen away, and gives GNOME time for it."""
        if self.virtual and not self.step: self.step = lock('step', 3)
        self.r.stop()
        if self.virtual: time.sleep(.35)
        self.let_go()
    def plain(self): self.leave(); self.a['smooth'] = False; os.execv(sys.executable, [sys.executable, '-m', 'knit.eyes', json.dumps(self.a)])
    def run(self):
        self.r = Remote(); self.step = None; self.held_back = False; smooth = not self.extra and self.a.get('smooth'); self.virtual = self.extra or smooth
        if self.virtual: self.step = lock('step', 5)
        self.where()
        if smooth:
            self.only = lock('mirror') if self.step and self.mode and self.alone and not self.others() else None
            if self.only: self.w, self.h = self.mode; self.held_back = True; self.until = time.monotonic() + 4; GLib.timeout_add(3, self.mirror)   # at once: GNOME keeps the time until then as a delay of every picture
            else: self.virtual = False; self.let_go()
        if self.extra: GLib.timeout_add(900 if self.a.get('side') else 500, self.let_go)
        if self.a.get('plug') == 'all' and not self.virtual:
            l = [(x[0], x[1], *self.span(x)) for x in self.displays()[2]]; W, H = max(x + w for x, y, w, h in l), max(y + h for x, y, w, h in l); self.area = (round(W), round(H)); self.logical = self.area
        self.others0 = {m[0][0] for m in self.displays()[1]}; self.r.picture(self.extra or self.held_back, self.ready, 1, self.plug, self.area); self.r.start()
        if self.extra and self.a.get('side'): self.until = time.monotonic() + 3; GLib.timeout_add(60, self.stand)
        buf = [b'']
        def heard(fd, cond):
            d = os.read(0, 65536)
            if not d: self.loop.quit(); return False
            buf[0] += d; *l, buf[0] = buf[0].split(b'\n')
            for x in l:
                try: self.order(json.loads(x))
                except (ValueError, IndexError, TypeError, KeyError) as e: print('eyes: order', x[:80], e, file=sys.stderr)
            return True
        GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, heard); GLib.timeout_add(500, lambda: (self.loop.quit() if self.r.over else None, not self.r.over)[1]); self.loop.run()
        for k, n in self.held: (self.r.button if k == 'b' else self.r.sym if k == 'k' else self.r.key)(n, False)
        for s in self.fingers: self.r.touch('Up', s)
        if self.pl: self.pl.set_state(Gst.State.NULL)
        self.leave()
def main(): Gst.init(None); e = Eyes(json.loads(sys.argv[1])); e.run(); sys.stderr.flush(); os._exit(0)
if __name__ == '__main__': main()

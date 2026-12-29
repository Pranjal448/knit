"""The switchboard: what is plugged into one device works on another. A wire goes from a port that gives to a port that takes; it is kept, and comes back by itself as soon as both ends are there again.
One source feeds as many devices as wanted: it runs once, and the hub hands out copies."""
import asyncio, sys, time
from . import facts, ports, trust, wire
from .ports import AUDIO, FITS, HANDS, Refused
KIND = {'mic': 'mic', 'sound': 'sound', 'out': 'sound', 'cam': 'cam'}
class Tap:
    """A source that runs, and all who get it."""
    def __init__(self, hub, dev, port): self.hub, self.dev, self.port = hub, dev, port; self.subs = {}; self.head = None; self.line = self.over = self.src = None; self.task = None; self.why = ''; self.ready = asyncio.get_running_loop().create_future(); self.asked = 0; self.to = ''
    def start(self, label=''): self.task = asyncio.ensure_future(self.run(label)); return self
    async def run(self, label):
        why = ''
        try:
            if self.dev == 'laptop': self.src = await self.hub.ports.lend(self.port, label); self.head = self.src.head
            else:
                self.line, self.over = await self.hub.fetch(self.dev, 'lend', self.port, label, self.to); f = await self.line.get()
                if not f or f[0] or 'no' in f[1]: raise Refused(f[1]['no'] if f and not f[0] else 'It was interrupted.')
                self.head = f[1]
            self.ready.done() or self.ready.set_result(True); get = (self.src or self.line).get
            while (f := await get()):
                if f[0]: [s.give(f[1]) for s in list(self.subs.values())]
                elif isinstance(f[1], dict) and 'no' in f[1]: self.why = str(f[1]['no']); break
                elif isinstance(f[1], dict): self.head = {**self.head, **f[1]}; [s.fresh(self.head) for s in list(self.subs.values())]
        except Refused as e: why = str(e); self.ready.done() or self.ready.set_exception(e); self.ready.exception()
        except Exception as e: print('tap:', repr(e), file=sys.stderr); self.ready.done() or (self.ready.set_exception(Refused('It was interrupted.')), self.ready.exception())
        finally: self.end(); [s.lost() for s in list(self.subs.values())]
    def whole(self):
        """The next picture should be complete, for someone who came later or lost some."""
        if time.monotonic() - self.asked > .3: self.asked = time.monotonic(); (self.src.order(['idr']) if self.src else self.line and self.line.put(['idr']))
    def end(self):
        self.hub.taps.pop((self.dev, self.port), None) if self.hub.taps.get((self.dev, self.port)) is self else None
        if self.src: self.src.close()
        if self.over: self.over.set()
        if self.line: self.line.close()
        if self.task and self.task is not asyncio.current_task(): self.task.cancel()
    def leave(self, key):
        self.subs.pop(key, None)
        if not self.subs: self.end()
class Sub:
    """One who gets a source: here, or over the network."""
    def __init__(self, tap, sink=None, line=None, lost=lambda: None, over=None): self.tap, self.sink, self.line, self.lost, self.over = tap, sink, line, lost, over; self.video = 'size' in tap.head; self.skip = self.video; self.video and tap.whole(); line and line.put(tap.head); sink and self.video and setattr(sink, 'lost', tap.whole)
    def fresh(self, head): self.line and self.line.put(head)
    def give(self, d):
        if self.sink:
            if self.skip and not d[0]: return
            self.skip = False; self.sink.give(d)
            if self.sink.dead(): self.lost()
        elif self.video:
            full = self.line.waiting() > 400000
            if full: self.skip = True; return
            if self.skip:
                if not d[0]: return self.tap.whole()
                self.skip = False
            self.line.put(d)
        elif self.line.waiting() < 40000: self.line.put(d)   # late sound is left out, not queued
        if self.line and self.line.shut: self.lost()
    def close(self):
        if self.sink: self.sink.close()
        if self.over: self.over.set()
        if self.line: self.line.close()
class Wires:
    def plug_begin(self): self.wires = [w for w in trust.read('wires.json', []) if isinstance(w, dict) and len(w.get('from', [])) == 2 and len(w.get('to', [])) == 2]; self.taps = {}; self.runs = {}; self.why = {}; self.wait = {}; self.aim = {}; self.hand = {}; self.known = {}; self.phones = {}; self.passes = {}; self.starts = set(); self.ports = ports.Ports(self.ports_changed); self.soon = False
    def ports_changed(self):
        """Something was plugged in or pulled out here; many small changes become one."""
        if not self.soon: self.soon = True; asyncio.get_running_loop().call_later(.15, self.ports_now)
    def ports_now(self): self.soon = False; self.match(); self.guest.tell(); self.tell_all()
    # who has what
    def ports_of(self, dev): return self.ports.list() if dev == 'laptop' else [p for p in (self.on[dev].state.get('ports') or []) if isinstance(p, dict) and p.get('id') and p.get('kind')][:80] if dev in self.on else []
    def called(self, dev): import socket; return socket.gethostname() if dev == 'laptop' else self.on[dev].name if dev in self.on else self.trust.devices.get(dev, {}).get('name', 'A device that is gone')
    def port_of(self, end): return next((p for p in self.ports_of(end[0]) if p['id'] == end[1]), None)
    @staticmethod
    def key(w): return '>'.join((*w['from'], *w['to']))
    @staticmethod
    def place(kind, name, port, many):
        """Where something can go, in words."""
        return {'speaker': f'{port} of {name}' if many else f'Loudspeaker of {name}', 'vmic': f'Microphone for programs on {name}', 'vcam': f'Camera for programs on {name}', 'hands': f'Types and clicks on {name}', 'vpad': f'Controller for games on {name}', 'show': f'Shown on the screen of {name}'}[kind]
    def switchboard(self):
        """Everything that gives, with where it goes now and where it could go: ready to be shown."""
        devs = ['laptop', *self.on]; every = {d: self.ports_of(d) for d in devs}; out = []; had = set()
        takes = [(d, p, sum(q['kind'] == 'speaker' for q in every[d]) > 1) for d in devs for p in every[d] if p['kind'] not in FITS and p['kind'] in ('speaker', 'vmic', 'vcam', 'hands', 'vpad', 'show')]
        for d in devs:
            for p in every[d]:
                if p['kind'] not in FITS: continue
                can = [{'to': [t, q['id']], 'text': self.place(q['kind'], self.called(t), q.get('name', ''), many), 'kind': q['kind']} for k in FITS[p['kind']] for t, q, many in takes if t != d and q['kind'] == k]; now = []
                for w in self.wires:
                    if w['from'] != [d, p['id']]: continue
                    k = self.key(w); had.add(k); q = self.port_of(w['to']); now.append({'to': w['to'], 'key': k, 'text': self.place(q['kind'], self.called(w['to'][0]), q.get('name', ''), sum(x['kind'] == 'speaker' for x in every.get(w['to'][0], [])) > 1) if q else w.get('text') or self.called(w['to'][0]), 'on': k in self.runs, 'say': '' if k in self.runs else self.why.get(k) or ('Starting…' if q else 'Waits for this device'), **({'here': self.aim.get((d, p['id'])) != w['to'][0]} if p['kind'] in HANDS else {})})
                out.append({'from': [d, p['id']], 'kind': p['kind'], 'name': p.get('name') or p['kind'], 'main': bool(p.get('main')), 'of': self.called(d), 'now': now, 'can': [c for c in can if c['to'] not in [n['to'] for n in now]]})
        for w in self.wires:   # a plug that is pulled out stays visible as long as it is wanted
            if self.key(w) not in had: out.append({'from': w['from'], 'kind': w.get('kind') or 'mic', 'name': w.get('name') or '?', 'main': False, 'of': self.called(w['from'][0]), 'away': True, 'now': [{'to': w['to'], 'key': self.key(w), 'text': w.get('text') or self.called(w['to'][0]), 'on': False, 'say': 'Waits until it is plugged in again'}], 'can': []})
        return out
    # plugging
    def needs(self, a, b, f, t):
        """What the one who asks must be allowed on this laptop."""
        r = []
        if a[0] == 'laptop': r.append('lend' if f['kind'] in ('mic', 'cam', *HANDS) else 'screen' if f['kind'] == 'screen' else 'sound')
        if b[0] == 'laptop': r.append('hands' if t['kind'] in ('hands', 'vpad') else 'sound')
        return r
    async def plug(self, who, name, a, b, brief=False):
        """brief: only while somebody looks; it is not kept."""
        if b[1:] == ['main']: l = [p for p in self.ports_of(b[0]) if p['kind'] == 'speaker']; b = [b[0], next((p['id'] for p in l if p.get('main')), l[0]['id'] if l else 'main')]
        if brief and any(w['from'] == list(a) and w['to'] == list(b) for w in self.wires): return True, 'Connected'
        f, t = self.port_of(a), self.port_of(b)
        if not f or not t: return False, 'One of the two is not there any more.'
        if a[0] == b[0] or t['kind'] not in FITS.get(f['kind'], ()): return False, 'These two do not fit together.'
        for r in self.needs(a, b, f, t):
            if not await self.may(who, name, r): return False, self.NO
        if t['kind'] == 'show': return await self.display(who, name, a, b[0], f)
        w = {'from': list(a), 'to': list(b), 'by': who, **({'brief': True} if brief else {}), 'kind': f['kind'], 'name': f.get('name', ''), 'text': self.place(t['kind'], self.called(b[0]), t.get('name', ''), sum(q['kind'] == 'speaker' for q in self.ports_of(b[0])) > 1)}; k = self.key(w); self.wires = [x for x in self.wires if self.key(x) != k] + [w]; self.why.pop(k, None); self.wait.pop(k, None); self.keep_wires()
        if f['kind'] in HANDS: self.aim[tuple(a)] = b[0]
        self.start(w); end = time.monotonic() + 1.2
        while time.monotonic() < end and k in self.starts: await asyncio.sleep(.03)
        self.tell_all(); return (True, 'Connected') if k in self.runs else (False, self.why[k]) if self.why.get(k) else (True, f'Allow it on {self.called(a[0])}' if a[0] != 'laptop' else 'Starting…')
    async def display(self, who, name, a, dev, f):
        if dev == 'laptop':
            from . import apps; import os; x = [sys.executable, '-m', 'knit', 'watch', a[0], a[1], f.get('name', '')]; return apps.spawn(x, 'watch'), 'It opens on the laptop'
        if a[0] == 'laptop': self.passes[(dev, a[1])] = time.monotonic() + 60   # already allowed; the picture is fetched with a second call
        return await self.pass_on(who, name, dev, {'act': 'view', 'v': {'of': a[0], 'port': '' if f['kind'] == 'screen' else a[1], 'name': f"{f.get('name', '')} of {self.called(a[0])}"}})
    def unplug(self, k):
        w = next((w for w in self.wires if self.key(w) == k), None)
        if not w: return False
        self.wires.remove(w); self.keep_wires(); self.stop(k); self.why.pop(k, None); self.aim_fix(w); self.tell_all(); return True
    def keep_wires(self): trust.write('wires.json', __import__('json').dumps([w for w in self.wires if not w.get('brief')], indent=1, ensure_ascii=False))
    def forget_wires(self, dev): [self.unplug(self.key(w)) for w in list(self.wires) if dev in (w['from'][0], w['to'][0])]
    def match(self):
        """Starts what can run, ends what has lost an end. Called after every change."""
        paused = bool(trust.setting('pause')); have = {}
        ids = lambda d: have.setdefault(d, {p['id'] for p in self.ports_of(d)})
        for w in list(self.wires):
            k = self.key(w); there = not paused and w['from'][1] in ids(w['from'][0]) and w['to'][1] in ids(w['to'][0])
            if not there:
                self.stop(k)
                if not paused: self.why.pop(k, None); self.wait.pop(k, None)
            elif k not in self.runs and k not in self.starts and self.wait.get(k, 0) < time.monotonic(): self.start(w)
        self.news()
    def start(self, w):
        k = self.key(w)
        if k not in self.runs and k not in self.starts: self.starts.add(k); asyncio.ensure_future(self.go_wire(w, k))
    async def go_wire(self, w, k):
        a, b = w['from'], w['to']; f, t = self.port_of(a), self.port_of(b)
        try:
            if not f or not t: return
            text = self.said(f, a, t, b)
            if f['kind'] in HANDS: run = await self.hands_on(w, k, f, t)
            else:
                port = a[1]; q = (a[0], port); label = self.called(b[0]) + (f': {t.get("name")}' if t['kind'] == 'speaker' else ''); q = (a[0], port, b[0], b[1]) if f['kind'] == 'out' else q; tap = self.taps.get(q)
                if not tap: tap = self.taps[q] = Tap(self, a[0], port); f['kind'] == 'out' and setattr(tap, 'end', self.end_own(tap, q)); tap.to = b[0]; tap.start(label)
                tap.subs.setdefault(k, Quiet())   # holds the source while the other end is being opened
                try: await asyncio.shield(tap.ready); sub = await self.other_side(tap, a, b, t, f, k)
                except BaseException: tap.leave(k); raise
                if tap.task.done() or not any(self.key(x) == k for x in self.wires): sub.close(); tap.leave(k); return
                tap.subs[k] = sub; run = lambda: (tap.leave(k), sub.close())
            self.runs[k] = run; self.why.pop(k, None); self.wait.pop('n' + k, None); self.shows('w' + k, text, KIND.get(f['kind'], 'edge'), None, a[0] if a[0] != 'laptop' else b[0])
        except Refused as e: self.why[k] = str(e); self.wait[k] = float('inf')   # not asked again before something changes or somebody plugs it anew
        except Exception as e: print('wire:', repr(e), file=sys.stderr); self.why[k] = 'It was interrupted.'; self.again(k)
        finally: self.starts.discard(k); self.tell_all()
    def said(self, f, a, t, b):
        A, B = self.called(a[0]), self.called(b[0]); return {'speaker': f'{f["name"]} of {A} is heard on {B}', 'vmic': f'{f["name"]} of {A} is a microphone of {B}', 'vcam': f'{f["name"]} of {A} is a camera of {B}', 'hands': f'{f["name"]} of {A} steers {B}', 'vpad': f'{f["name"]} of {A} is a controller of {B}'}[t['kind']]
    def end_own(self, tap, q):
        old = Tap.end
        def end(): self.taps.pop(q, None); old(tap)
        return end
    def again(self, k): n = self.wait.get('n' + k, 0) + 1; self.wait['n' + k] = n; self.wait[k] = time.monotonic() + min(60, 2 ** n)
    async def other_side(self, tap, a, b, t, f, k):
        def lost():
            if k in self.runs: self.stop(k); self.again(k); self.why[k] = tap.why or 'It was interrupted.'; self.tell_all()
        name = f'{f["name"]} ({self.called(a[0])})'
        if b[0] == 'laptop': return Sub(tap, sink=self.ports.borrow(b[1], tap.head, name), lost=lost)
        line, over = await self.fetch(b[0], 'borrow', b[1], name); s = Sub(tap, line=line, lost=lost, over=over)
        async def watch():
            while (x := await line.get()): x[0] == 0 and x[1] == ['idr'] and tap.whole()
            lost()
        asyncio.ensure_future(watch()); return s
    def stop(self, k):
        run = self.runs.pop(k, None)
        if run: run(); self.hides('w' + k)
    async def fetch(self, dev, act, port, name, to=''):
        """Another device opens its end; its owner may have to allow it first."""
        d = self.on.get(dev)
        if not d: raise Refused('That device is not connected right now.')
        loop = asyncio.get_running_loop(); self.n += 1; n = self.n; sid = f's{n}'; got = self.waits[sid] = loop.create_future(); answer = self.waits[n] = loop.create_future(); d.line.put({'t': 'do', 'act': act, 'n': n, 'sid': sid, 'port': port, 'to': to, 'who': name or 'This laptop', 'v': {'sid': sid, 'port': port}})
        try:
            await asyncio.wait({got, answer}, timeout=90, return_when=asyncio.FIRST_COMPLETED)
            if not got.done() and answer.done():
                if not answer.result()[0]: raise Refused(answer.result()[1] or 'It was not allowed.')
                await asyncio.wait({got}, timeout=90)
            if not got.done(): raise Refused(f'Nobody allowed it on {d.name}.' if act == 'lend' else 'No answer from the other device.')
            return got.result()
        finally: self.waits.pop(sid, None); self.waits.pop(n, None)
    # keyboards, mice, controllers: one device at a time gets what they do
    async def hands_on(self, w, k, f, t):
        a, dev = tuple(w['from']), w['to'][0]
        if a not in self.hand:
            if a[0] == 'laptop': x = self.ports.inputs.get(a[1]); h = ports.Hand(x[2], x[0], lambda l, a=a: self.moved(a, l), lambda a=a: self.turn(a), lambda a=a: self.hand_gone(a)); self.hand[a] = h
            else:
                r = await self.pass_on('laptop', self.called(dev), a[0], {'act': 'lend', 'port': a[1], 'v': {'port': a[1]}})
                if not r[0]: raise Refused(r[1] or 'It was not allowed.')
                self.hand[a] = None
        first = self.aim.setdefault(a, dev); h = self.hand[a]; h and h.send_away(self.aim[a] is not None)
        if a[0] == 'laptop' and first == dev: facts.notify(f'{f["name"]} now works on {self.called(dev)}', 'Ctrl Alt K brings it back here, and there again.' if f['kind'] == 'keys' else 'Ctrl Alt K on a lent keyboard brings both back. Or unplug it in Knit.', 'input-keyboard-symbolic')
        def off():
            self.let_go_of(a, dev); left = [x for x in self.wires if tuple(x['from']) == a and self.key(x) != k and self.key(x) in self.runs]
            if not left: h = self.hand.pop(a, None); h and h.close(); a[0] in self.on and a[0] != 'laptop' and self.on[a[0]].line.put({'t': 'do', 'act': 'lendoff', 'port': a[1], 'n': 0, 'v': {'port': a[1]}})
        return off
    def aim_fix(self, w):
        a = tuple(w['from']); left = [x['to'][0] for x in self.wires if tuple(x['from']) == a]
        if self.aim.get(a) not in left: self.aim.pop(a, None); left and self.point_to(a, left[0])
    def hand_gone(self, a): self.hand.pop(a, None); [self.stop(self.key(w)) for w in self.wires if tuple(w['from']) == a]; self.tell_all()
    def turn(self, a):
        """Here, there, at the next device, and here again. A mouse goes along with its keyboard."""
        l = [w['to'][0] for w in self.wires if tuple(w['from']) == a and self.key(w) in self.runs]; now = self.aim.get(a); n = l[0] if now is None and l else None if now not in l or l.index(now) + 1 == len(l) else l[l.index(now) + 1]
        self.point_to(a, n); facts.notify(f'Keyboard: {self.called(n)}' if n else 'Keyboard: back on this laptop', '', 'input-keyboard-symbolic'); self.tell_all()
    def point_to(self, a, dev):
        for b in {a, *(b for b in self.hand if b[0] == a[0] and b != a and (dev is None or any(tuple(w['from']) == b and w['to'][0] == dev for w in self.wires)))}:
            old = self.aim.get(b); old and old != dev and self.let_go_of(b, old); self.aim[b] = dev; h = self.hand.get(b); h and h.send_away(dev is not None)
    def moved(self, a, l):
        dev = self.aim.get(a)
        if not dev or self.pausing: return
        held = self.hand_held.setdefault((a, dev), set())
        for o in l:
            if o[0] in ('c', 'b') and len(o) > 2: (held.add if o[2] else held.discard)((o[0], o[1]))
            elif o[0] == 'j': [(held.add if v else held.discard)(('j', n)) for n, v in zip(o[1::2], o[2::2])]
        self.do_hands(dev, l)
    hand_held = {}
    pausing = property(lambda self: bool(self.cover))
    def let_go_of(self, a, dev):
        """What was held down there is let go, so that nothing goes on by itself."""
        h = self.hand_held.pop((a, dev), None); h and self.do_hands(dev, [[k, n, 0 if k == 'j' else False] for k, n in h])
    def do_hands(self, dev, l):
        if dev == 'laptop': return self.use_hands(l)
        d = self.on.get(dev)
        if not d: return
        if d.what in ('phone', 'tablet'):
            from .touchy import Touchy; t = self.phones.get(dev)
            if not t or t.d is not d: t = self.phones[dev] = Touchy(d, self.paste_there)
            [t.order(o) for o in l]
        else: d.line.put({'t': 'do', 'act': 'hands', 'n': 0, 'v': l})
    def hands_from(self, who, m):
        """A keyboard or mouse that is plugged into another device."""
        a = (who, str(m.get('port'))); l = m.get('v')
        if a in self.hand and isinstance(l, list) and len(l) <= 500: self.moved(a, [o for o in l if isinstance(o, list) and o])
    # something new was plugged in somewhere
    def news(self):
        for dev in ['laptop', *self.on]:
            now = {p['id']: p for p in self.ports_of(dev) if p['kind'] in FITS and p['kind'] not in ('sound', 'out', 'screen') or p['kind'] == 'speaker'}; old = self.known.get(dev)
            if old is None or time.monotonic() - old[1] < 6: self.known[dev] = (set(now) | (old[0] if old else set()), old[1] if old else time.monotonic()); continue
            for i in set(now) - old[0]: self.offer(dev, now[i])
            self.known[dev] = (set(now), old[1])
        for d in [d for d in self.known if d != 'laptop' and d not in self.on]: del self.known[d]
    def offer(self, dev, p):
        if any(w['from'] == [dev, p['id']] or w['to'] == [dev, p['id']] for w in self.wires) or not trust.setting('offers', True) or trust.setting('pause'): return
        others = [d for d in self.on if d != dev]; name = self.called(dev); loop = asyncio.get_running_loop()
        if p['kind'] == 'speaker': go = [(['laptop', 'out'], [dev, p['id']], 'Play the laptop there')] if dev != 'laptop' else []
        else: go = [([dev, p['id']], [d, q['id']], 'Use it here' if d == 'laptop' else f'Use it on {self.called(d)}') for d in (['laptop', *others] if dev != 'laptop' else others) for q in self.ports_of(d) if q['kind'] == FITS[p['kind']][0]][:3]
        if not go: return
        if trust.setting('autoplug') and dev != 'laptop' and p['kind'] != 'speaker': asyncio.ensure_future(self.plug('laptop', 'Knit', *go[0][:2])); return
        facts.notify(f'{p["name"]} was plugged into {name if dev != "laptop" else "this laptop"}', '', 'media-removable-symbolic', [(f'p{i}', x[2]) for i, x in enumerate(go)], lambda c: c and c.startswith('p') and loop.call_soon_threadsafe(lambda: asyncio.ensure_future(self.plug('laptop', 'This laptop', *go[int(c[1:])][:2]))))
class Quiet:
    def give(self, d): pass
    def fresh(self, h): pass
    def lost(self): pass

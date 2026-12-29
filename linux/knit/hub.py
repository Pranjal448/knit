"""The hub: all devices are connected to it, and it passes orders, pictures and files between them. Runs in the background on the laptop."""
import asyncio, hashlib, json, os, re, secrets, socket, struct, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from . import acts, afar, away, desk, disk, ears, facts, guest, haul, scenes, trust, wire, wires
LOCAL = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', os.environ.get('KNIT_SOCKET', 'knit.sock'))
def downloads(): ok, d = facts.run('xdg-user-dir', 'DOWNLOAD'); return os.environ.get('KNIT_DOWNLOADS') or (d if ok and d and os.path.isdir(d) else os.path.expanduser('~/Downloads'))
def free_name(folder, name):
    """A name that is not taken; nothing that leads out of the folder."""
    n = re.sub(r'[\x00-\x1f/\\]', '_', os.path.basename(name.replace('\\', '/'))).strip().lstrip('.')[:180] or 'file'; a, b = os.path.splitext(n); k = 1; p = os.path.join(folder, n)
    while os.path.lexists(p) or os.path.lexists(p + '.part'): k += 1; p = os.path.join(folder, f'{a} ({k}){b}')
    return p
class Device:
    def __init__(self, i, d, line): self.id, self.name, self.what, self.line, self.state = i, d['name'], d['what'], line, {}; self.seen = self.since = time.monotonic(); self.way = ''; self.delay = None; self.does = {}
class Hub(acts.Acts, wires.Wires, haul.Haul, afar.Afar, scenes.Scenes):
    def __init__(self): self.trust = trust.Trust(); self.on = {}; self.windows = set(); self.laptop = facts.Laptop(); self.here = {}; self.waits = {}; self.n = 0; self.hands = None; self.users = 0; self.jobs = {}; self.live = {}; self.folder = downloads(); self.typing = ThreadPoolExecutor(1); self.told = None; self.plug_begin(); self.guest = guest.Guest(self); self.haul_begin(); self.away = away.Away(self.new_way); self.begin()
    # who is there
    def list(self):
        out = [{'id': 'laptop', 'name': socket.gethostname(), 'what': 'laptop', 'on': True, 'state': self.here, 'does': [c['name'] for c in facts.commands() if c.get('name')]}]
        for i, d in self.trust.devices.items(): o = self.on.get(i); out.append({'id': i, 'name': d['name'], 'what': d['what'], 'on': bool(o), 'state': {k: v for k, v in o.state.items() if k != 'ports'} if o else {}, 'rights': {r: self.trust.right(i, r) for r in trust.RIGHTS}, 'way': o.way if o else '', 'delay': o.delay if o else None})
        return out
    def everything(self, own=False):
        m = {'t': 'all', 'devices': self.list(), 'jobs': [{k: v for k, v in j.items() if k[0] != '_'} for j in self.jobs.values()], 'live': [{'key': k, 'text': x['text'], 'kind': x['kind'], 'who': x['who']} for k, x in self.live.items()], 'camera': bool(ears.loop_device()), 'cover': self.cover, 'pause': bool(trust.setting('pause')), 'space': self.space, 'scenes': self.scene_list(), 'filming': bool(self.filming)}
        if own and self.guest.on: m['far'] = self.guest.there(); m['jobs'] += self.guest.jobs()
        return m
    def tell_all(self):
        m, own = self.everything(), self.everything(True)
        everyone = [d.line for d in self.on.values()] + list(self.windows)
        for x in everyone:
            if x.waiting() < 1 << 20: x.put(own if x in self.windows else m)
        b = self.switchboard(); c = self.guest.rows(json.loads(json.dumps(b))) if self.guest.on else b; up = self.guest.name if self.guest.data else ''
        if (b, c, up) != self.told: self.told = (b, c, up); [x.put({'t': 'board', 'v': c if x in self.windows else b, **({'up': up, 'upon': self.guest.on} if x in self.windows else {})}) for x in everyone if x.waiting() < 1 << 20]
    @staticmethod
    async def steady(work):
        """A mistake in one of these must not end everything else."""
        while True:
            try: await work()
            except Exception as e: print(work.__name__ + ':', repr(e), file=sys.stderr); await asyncio.sleep(3)
    async def pulse(self):
        while True:
            if self.on or self.windows:
                try: self.here = await asyncio.to_thread(self.laptop.state)
                except Exception as e: print('state:', e, file=sys.stderr)
                if self.on: l = await asyncio.to_thread(desk.listing); l and self.here.update(sw=max(x['x'] + x['w'] for x in l), sh=max(x['y'] + x['h'] for x in l))
                self.tell_all()
            try: await self.think()
            except Exception as e: print('think:', repr(e), file=sys.stderr)
            for d in list(self.on.values()):
                d.line.put({'t': 'ping', 'v': time.monotonic()})
                if time.monotonic() - d.seen > 25: d.line.close()
            self.match(); await asyncio.sleep(3)
    async def guard(self):
        """While somebody looks, a private app is noticed at once."""
        while True:
            await asyncio.sleep(.4 if self.eyes and trust.setting('private') else 2)
            if self.eyes and trust.setting('private') or self.cover: await asyncio.to_thread(self.look_at_cover)
    # orders
    async def order(self, who, name, m, back):
        """Carries out an order here or passes it on; answers with done."""
        to, act = m.get('to'), str(m.get('act')); n = m.get('n'); data = None
        if to == 'laptop':
            if act == 'hands': return self.use_hands(m.get('v')) if await self.may(who, name, 'hands') and not self.cover else None
            try: ok, say, data = await self.act(act, m, who, name)
            except Exception as e: ok, say = False, 'That did not work.'; print('order:', act, repr(e), file=sys.stderr)
        elif act in self.FILES and self.page(who) and not await self.may(who, name, 'disk'): ok, say = False, self.NO
        else: ok, say, data = await self.pass_on(who, name, to, m, True)
        if n is not None: back.put({'t': 'done', 'n': n, 'ok': bool(ok), 'say': say or '', **({'d': data} if data is not None else {})})
        if act in ('volume', 'mute', 'media', 'light') and to == 'laptop': self.here.update(await asyncio.to_thread(facts.volume)); act == 'media' and self.here.update(media=await asyncio.to_thread(facts.media)); self.tell_all()
    async def pass_on(self, who, name, to, m, full=False):
        act = m.get('act')
        if who == 'laptop' and str(to).startswith('up/'): return (await self.guest.full(act, m.get('v'), to[3:]))[:3 if full else 2]
        if to not in self.on: return (False, 'That device is not connected right now.', None)[:3 if full else 2]
        self.n += 1; k = self.n; f = self.waits[k] = asyncio.get_running_loop().create_future(); self.on[to].line.put({**m, 't': 'do', 'from': who, 'who': name, 'n': k})
        if act == 'keys': self.waits.pop(k, None); return (True, '', None)[:3 if full else 2]
        try: r = await asyncio.wait_for(f, 45 if act in ('cast', 'view', 'snap') else 20 if act in ('ls', 'find', 'small') else 12)
        except asyncio.TimeoutError: r = False, 'No answer from the other device.', None
        finally: self.waits.pop(k, None)
        return r[:3 if full else 2]
    def tell_windows(self, m): [x.put(m) for x in self.windows]
    def use_hands(self, l): self.typing.submit(self.with_hands, l)   # in order, and never in the way of the pictures
    def with_hands(self, l):
        try:
            if self.hands is None: from .hands import Hands; self.hands = Hands()
            for o in l if isinstance(l, list) else []:
                rest = self.hands.order(o)
                if rest: from .clip import paste; paste(rest)
        except (OSError, ValueError, IndexError, TypeError) as e: print('hands:', e, file=sys.stderr)
    def no_hands(self):
        if self.hands and not self.on: self.hands.close(); self.hands = None
    # connections
    async def came(self, r, w, local=False):
        first = b''; web = False; sock = w.get_extra_info('socket')
        if not local:   # a browser speaks first with GET; for a frame of ours that would be far too long
            try: first = await asyncio.wait_for(r.readexactly(4), 10)
            except (asyncio.TimeoutError, asyncio.IncompleteReadError, OSError): w.close(); return
        if first == b'GET ':
            from . import web as pages
            line = await pages.serve(r, w, self)
            if not line: return
            web = True
        else: line = wire.Line(r, w, first)
        if not local and sock: sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            f = await asyncio.wait_for(line.get(), 10)
            if not f or f[0] or not isinstance(f[1], dict): return
            h = f[1]; ip = 'local' if local else (w.get_extra_info('peername') or ['?'])[0]
            if local: who, name = 'laptop', socket.gethostname()
            else:
                n, t = self.trust.wrong.get(ip, (0, 0))
                if n >= 10 and time.monotonic() - t < 60: return   # guessing is slow
                if 'near' in h and not web: await self.near(line, h); return
                if 'pair' in h or web and 'code' in h:
                    key = self.trust.pair_web(h) if 'code' in h else self.trust.pair(h)
                    if not key: self.trust.wrong[ip] = (n + 1, time.monotonic()); await line.send({'ok': False, 'say': 'This code is used up. Show a new one on the laptop.'}); return
                    await line.send({'ok': True, 'key': key, 'name': socket.gethostname()}); [x.put({'t': 'paired', 'id': h['id']}) for x in self.windows]; self.tell_all(); return
                if not self.trust.knows(h.get('id'), h.get('key')): self.trust.wrong[ip] = (n + 1, time.monotonic()); await line.send({'ok': False, 'say': 'This laptop does not know the device any more. Pair it again.', 'forgotten': True}); return
                self.trust.wrong.pop(ip, None); who = h['id']; name = self.trust.devices[who]['name']
                if self.trust.devices[who]['what'] == 'browser' and h.get('ch') not in ('main', 'wire', 'screen', 'file'): return   # a page can plug, show, steer, and see files if it is allowed, nothing else
            work = {'main': self.main, 'screen': self.screen, 'cast': self.half, 'take': self.half, 'file': self.file, 'mic': self.mic, 'cam': self.cam, 'sound': self.sound, 'play': self.play, 'get': self.give, 'term': self.term, 'speed': self.speed, 'snap': self.half, 'wire': self.half, 'scan': self.scan}.get(h.get('ch')); r = acts.CHANNEL.get(h.get('ch'))
            if work and r and h.get('of', 'laptop') == 'laptop' and h.get('to', 'laptop') == 'laptop' and not await self.may(who, name, r): await line.send({'ok': False, 'say': self.NO}); return
            if web and h.get('ch') == 'file':
                if not await self.may(who, name, 'disk'): await line.send({'ok': False, 'say': self.NO}); return
                h = {**{k: h.get(k) for k in ('name', 'size', 'mime', 'left', 'count', 'folder', 'to')}, 'page': 1}
            if work: await work(line, who, name, h, local)
        except asyncio.TimeoutError: pass
        except Exception as e: print('connection:', repr(e), file=sys.stderr)
        finally: line.close()
    async def main(self, line, who, name, h, local):
        d = None; page = not local and self.trust.devices[who]['what'] == 'browser'
        if local: self.windows.add(line)
        else:
            old = self.on.get(who); old and old.line.close(); d = self.on[who] = Device(who, self.trust.devices[who], line); d.does = h.get('can') or {}; ip = (line.w.get_extra_info('peername') or [''])[0]; asyncio.ensure_future(self.find_way(d, ip)); print(name, 'is connected')
        line.put({'ok': True, 'name': socket.gethostname(), 'me': who, 'away': self.away.ticket}); self.told = None; self.tell_all()
        try:
            while (f := await line.get()):
                if d: d.seen = time.monotonic()
                m = f[1]
                if f[0] or not isinstance(m, dict): continue
                t = m.get('t')
                if t == 'state' and d:
                    old, d.state = d.state.get('ports'), m.get('v') or {}
                    if d.state.get('ports') != old: self.ports_changed()
                    self.afar_again(who)
                elif t == 'kin' and d and isinstance(m.get('v'), dict): self.kin_from(who, m['v'])
                elif t == 'hands' and d: self.hands_from(who, m)
                elif t == 'handsoff' and d: [self.unplug(self.key(w)) for w in list(self.wires) if w['from'] == [who, str(m.get('port'))]]
                elif t == 'do' and page and m.get('act') not in ('plug', 'unplug', 'point', 'hands', 'volume', 'media', *self.FILES): line.put({'t': 'done', 'n': m.get('n'), 'ok': False, 'say': 'A page in the browser cannot do that.'})
                elif t == 'do':
                    if m.get('act') == 'hands' and m.get('to') == 'laptop' and (local or self.trust.right(who, 'hands') == 'yes'): None if self.cover else self.use_hands(m.get('v'))
                    else: asyncio.ensure_future(self.order(who, name, m, line))
                elif t == 'done': f = self.waits.get(m.get('n')); f and not f.done() and f.set_result((m.get('ok'), m.get('say'), m.get('d')))
                elif t == 'ping': line.put({'t': 'pong', 'v': m.get('v')})
                elif t == 'pong' and d and isinstance(m.get('v'), (int, float)): d.delay = round((time.monotonic() - m['v']) * 1000)
                elif t == 'noteoff' and d: self.note(d, m)
                elif local and t == 'nearby': asyncio.ensure_future(self.nearby(line))
                elif local and t == 'afar': asyncio.ensure_future(self.afar_set(line, m))
                elif local and t == 'joinup': asyncio.ensure_future(self.join_up(line, m))
                elif local and t == 'upyes': f = self.waits.get('upyes'); f and not f.done() and f.set_result(bool(m.get('yes')))
                elif local and t == 'leaveup': self.guest.leave()
                elif t == 'end' and str(m.get('key')).startswith('w'): self.unplug(str(m['key'])[1:])
                elif t == 'end' and (local or self.live.get(m.get('key'), {}).get('who') == who): x = self.live.get(m.get('key')); x and x.get('line') and x['line'].close(); x and x['kind'] == 'film' and self.filming and self.filming[0].stdin.close()
                elif t == 'cut': self.cut()
                elif t == 'stop' and local and str(m.get('id')).startswith('up/'): self.guest.line and self.guest.line.put({'t': 'stop', 'id': m['id'][3:]})
                elif t == 'stop': j = self.jobs.get(m.get('id')); j and '_line' in j and j['_line'].close()
                elif t == 'note' and d: self.note(d, m)
                elif local and t == 'invite': line.put({'t': 'invite', 'v': self.trust.invite(self.away.ticket)})
                elif local and t == 'inviteweb': line.put({'t': 'inviteweb', 'v': self.trust.invite_web()})
                elif local and t == 'uninvite': self.trust.uninvite(); self.trust.near = 0.0
                elif local and t == 'near': self.trust.near = time.monotonic() + 300
                elif local and t == 'same': f = self.waits.get(('near', m.get('id'))); f and not f.done() and f.set_result(bool(m.get('yes')))
                elif local and t == 'right': self.trust.allow(m.get('id'), m.get('right'), m.get('v')); self.oks.clear(); self.enforce(m.get('id')); self.tell_all()
                elif local and t == 'off': o = self.on.get(m.get('id')); o and o.line.close()
                elif local and t == 'pause': trust.settle(pause=bool(m.get('on'))); await asyncio.to_thread(self.look_at_cover); self.match(); self.tell_all()
                elif local and t == 'awaynow': line.put({'t': 'awaynow', 'v': self.away.ticket, 'say': self.away.word})
                elif local and t == 'fresh': await self.look_at_board(); await self.look_at_edge(); await self.look_at_notes(); self.tell_all()
                elif local and t == 'answer': x = self.notes.get(m.get('i')); x and self.note_do(x, str(m.get('do')), m.get('text'))
                elif local and t == 'boxdrop': self.box.remove(m.get('i'))
                elif local and t == 'forget': o = self.on.get(m.get('id')); self.trust.forget(m.get('id')); self.kin_tell(); self.forget_wires(m.get('id')); o and o.line.close(); self.tell_all()
                elif local and t == 'rename' and m.get('id') in self.trust.devices: self.trust.devices[m['id']]['name'] = str(m.get('name'))[:60]; self.trust.save(); self.tell_all()
                elif local and t == 'main': n = next((self.ports.sound.number(x) for x in self.ports.sound_names() if x == m.get('v')), None); n is not None and await asyncio.to_thread(facts.run, 'wpctl', 'set-default', str(n))
                elif local and t == 'camera': asyncio.ensure_future(self.camera(line, m.get('n')))
        finally:
            self.windows.discard(line)
            if d and self.on.get(who) is d: del self.on[who]; print(name, 'is gone'); self.match()
            if not self.on: self.typing.submit(self.no_hands)
            self.tell_all()
    async def camera(self, line, n): ok = await asyncio.to_thread(ears.set_up); line.put({'t': 'done', 'n': n, 'ok': ok, 'say': 'The camera is ready.' if ok else 'The camera was not set up.'}); self.tell_all()
    async def afar_set(self, line, m): ok, say = await self.afar_begin(str(m.get('id')), str(m.get('code') or ''), str(m.get('at') or '')); line.put({'t': 'done', 'n': m.get('n'), 'ok': ok, 'say': say})
    async def nearby(self, line): line.put({'t': 'nearby', 'v': await self.guest.near()})
    async def join_up(self, line, m):
        async def ask(digits, name):
            f = self.waits['upyes'] = asyncio.get_running_loop().create_future(); line.put({'t': 'updigits', 'digits': digits, 'name': name})
            try: return await asyncio.wait_for(f, 120)
            except asyncio.TimeoutError: return False
            finally: self.waits.pop('upyes', None)
        ok, say = await self.guest.join(str(m.get('host')), int(m.get('port') or trust.PORT), ask); line.put({'t': 'joined', 'ok': ok, 'say': say}); self.tell_all()
    # phones and tablets that can do without this laptop: it introduces them to each other
    def kin_from(self, who, v):
        """A device says how the others find it; each pair gets a key of its own."""
        x = {'pin': str(v.get('pin'))[:64], 'port': int(v.get('port') or 47814), 'hosts': [h for h in [*(v.get('hosts') or [])[:6], *os.environ.get('KNIT_ALSO', '').split(',')] if re.fullmatch(r'[0-9A-Za-z.:-]{3,60}', str(h))], 'away': v['away'] if away.good(v.get('away')) else ''}
        if self.trust.devices[who].get('kin') != x: self.trust.devices[who]['kin'] = x; self.trust.save()
        self.kin_tell()
    def kin_tell(self):
        l = {i: d for i, d in self.trust.devices.items() if d.get('kin')}; keys = trust.read('kin.json', {}); want = {}
        for a in l:
            for b in l:
                if a < b: k = f'{a} {b}'; want[k] = keys.get(k) or secrets.token_hex(32)
        if want != keys: trust.write('kin.json', json.dumps(want))
        for i in l:
            if i in self.on: self.on[i].line.put({'t': 'kin', 'v': [{'id': j, 'name': d['name'], 'what': d['what'], 'key': want[' '.join(sorted((i, j)))], **d['kin']} for j, d in l.items() if j != i]})
    def new_way(self): [d.line.put({'t': 'away', 'v': self.away.ticket}) for d in self.on.values()]; self.tell_windows({'t': 'awaynow', 'v': self.away.ticket, 'say': self.away.word})
    async def find_way(self, d, ip): d.way = 'internet' if ip == '127.0.0.1' and self.away.ticket else await asyncio.to_thread(facts.way, ip)
    def enforce(self, who):
        """A right that was taken away ends at once what goes on because of it."""
        for w in list(self.wires):
            f, t = self.port_of(w['from']), self.port_of(w['to'])
            if f and t and w.get('by') == who and any(self.trust.right(who, r) == 'no' for r in self.needs(w['from'], w['to'], f, t)): self.unplug(self.key(w))
        for k, x in list(self.live.items()):
            if x['who'] == who and x.get('line') and x['kind'] != 'edge' and self.trust.right(who, {'extra': 'screen', 'mic': 'sound', 'cam': 'sound', 'play': 'sound'}.get(x['kind'], x['kind'])) == 'no': x['line'].close()
    def shows(self, key, text, kind='screen', line=None, who='laptop'): self.live[key] = {'text': text, 'kind': kind, 'line': line, 'who': who}; self.tell_all()
    def hides(self, key): self.live.pop(key, None); self.tell_all()
    # pictures
    async def other_end(self, line, of, act, m):
        """Asks another device to open its end of a stream, which its owner may have to allow; (key, its line, the event that ends it)."""
        if of not in self.on: await line.send({'ok': False, 'say': 'That device is not connected right now.'}); return
        self.n += 1; k = self.n; sid = f's{k}'; got = self.waits[sid] = asyncio.get_running_loop().create_future(); answer = asyncio.get_running_loop().create_future(); self.waits[k] = answer; self.on[of].line.put({'t': 'do', 'act': act, 'sid': sid, 'n': k, **m, 'v': {'sid': sid}})
        try:
            done, _ = await asyncio.wait({got, answer}, timeout=60, return_when=asyncio.FIRST_COMPLETED)
            if got not in done:
                if answer in done and not answer.result()[0]: await line.send({'ok': False, 'say': answer.result()[1] or 'It was not allowed.'}); return
                await asyncio.wait({got}, timeout=60)
            if not got.done(): await line.send({'ok': False, 'say': 'Nobody allowed it on the device.'}); return
        finally: self.waits.pop(sid, None); self.waits.pop(k, None)
        return sid, *got.result()
    async def scan(self, line, who, name, h, local):
        """The window uses a phone as its scanner: little pictures come, orders go; the pages arrive as files."""
        if not local: return
        got = await self.other_end(line, h.get('of'), 'snap', {'who': 'This laptop'})
        if not got: return
        sid, other, over = got; self.shows(sid, f'{self.trust.devices[h["of"]]["name"]} is the scanner', 'cam', line, h['of']); await line.send({'ok': True, 'sid': sid})
        try: await self.pipe(line, other)
        finally: over.set(); self.hides(sid)
    async def film_of(self, line, who, name, of, port):
        """The live picture of any camera, for the screen of whoever asks."""
        p = self.port_of([of, port])
        if not p or p['kind'] != 'cam': await line.send({'ok': False, 'say': 'This camera is not there any more.'}); return
        if of == 'laptop' and (not (self.passes.pop((who, port), 0) > time.monotonic() or await self.may(who, name, 'lend')) or self.cover): await line.send({'ok': False, 'say': self.cover or self.NO}); return
        q, me = (of, port), f'see{id(line)}'; tap = self.taps.get(q) or self.taps.setdefault(q, wires.Tap(self, of, port)); tap.task or tap.start(name); tap.subs[me] = wires.Quiet()
        try:
            await asyncio.shield(tap.ready); line.put({'ok': True}); tap.subs[me] = wires.Sub(tap, line=line, lost=line.close); self.shows(me, f'{name} sees the camera {p["name"]} of {self.called(of)}', 'cam', line, who)
            while (f := await line.get()): f[0] == 0 and f[1] and f[1][0] == 'idr' and tap.whole()
        except wires.Refused as e: await line.send({'ok': False, 'say': str(e)})
        finally: tap.leave(me); self.hides(me)
    async def screen(self, line, who, name, h, local):
        """Someone wants to see a screen: this laptop's, or that of another device, whose stream is passed on."""
        of = h.get('of', 'laptop')
        if local and str(of).startswith('up/'):
            try: other = await self.guest.open({**{k: v for k, v in h.items() if k not in ('id', 'key', 'name', 'what')}, 'ch': 'screen', 'of': of[3:]})
            except OSError: await line.send({'ok': False, 'say': 'That computer does not answer.'}); return
            return await self.pipe(line, other)
        if h.get('port'): return await self.film_of(line, who, name, of, str(h['port']))
        if of != 'laptop':
            got = await self.other_end(line, of, 'cast', {'from': who, 'who': name, 'w': h.get('w'), 'fps': h.get('fps'), 'rate': h.get('rate')})
            if not got: return
            sid, other, over = got; first = await other.get()
            if not first or (first[0] == 0 and isinstance(first[1], dict) and 'no' in first[1]): over.set(); await line.send({'ok': False, 'say': first[1]['no'] if first else 'It was not allowed.'}); return
            self.shows(sid, f'{name} sees {self.trust.devices[of]["name"]}', 'screen', line, who); await line.send({'ok': True}); await line.send(first[1])
            try: await self.pipe(line, other)
            finally: over.set(); self.hides(sid)
            return
        a = {k: h.get(k) for k in ('mode', 'w', 'h', 'fps', 'rate', 'part', 'most', 'sharp', 'plug', 'side', 'scale', 'first') if k in h}; a['smooth'] = bool(trust.setting('smooth')) and not a.get('plug'); a['hands'] = self.trust.right(who, 'hands') != 'no' or local
        if a.get('mode') == 'extra' and not a.get('side') and (e := (trust.setting('extra') or {}).get(who)): a.update({k: e[k] for k in ('side', 'scale', 'first') if k in e})
        p = await asyncio.create_subprocess_exec(sys.executable, '-m', 'knit.eyes', json.dumps(a), stdin=subprocess.PIPE, stdout=subprocess.PIPE, limit=wire.LIMIT); key = f'e{p.pid}'; self.shows(key, f'{name} is an extra screen' if h.get('mode') == 'extra' else f'{name} sees this laptop', 'extra' if h.get('mode') == 'extra' else 'screen', line, who); line.put({'ok': True}); self.eyes.add(p); self.cover and self.to_eyes(p, ['veil', True, self.cover]); flow = Flow(line, int(h.get('rate') or 12000), lambda o: self.to_eyes(p, o), h.get('steady'), self.on.get(who))
        async def out():
            while True:
                try: n, k = struct.unpack('>IB', await p.stdout.readexactly(5)); d = await p.stdout.readexactly(n)
                except asyncio.IncompleteReadError: break
                if k: flow.frame(d)
                else: line.put(json.loads(d))
            line.close()
        t = asyncio.ensure_future(out()); area = {'part': a.get('part')}
        try:
            while (f := await line.get()):
                if f[0] == 0 and isinstance(f[1], list) and f[1]:
                    if f[1][0] == 'part': area = {'part': f[1][1:5] if len(f[1]) > 4 else None}
                    flow.ack(*f[1][1:3]) if f[1][0] == 'ack' else flow.limit(int(f[1][1])) if f[1][0] == 'rate' else self.use_hands([await self.aim_pen(f[1], area, a)]) if f[1][0] in ('z', 'j') and a['hands'] and not self.cover else self.to_eyes(p, f[1]) if f[1][0] not in ('veil', 'hold', 'tight') else None
        finally:
            try: p.stdin.close(); await asyncio.wait_for(p.wait(), 3)
            except (asyncio.TimeoutError, OSError, RuntimeError): p.kill()
            self.eyes.discard(p); t.cancel(); self.hides(key)
    async def aim_pen(self, o, area, a):
        """The pen of this laptop knows the whole desktop; the one who draws sees one screen, or a part of it."""
        if o[0] != 'z' or not o[6]: return o
        if time.monotonic() - area.get('at', -9) > 4: area['at'] = time.monotonic(); l = area['all'] = await asyncio.to_thread(desk.listing); area['one'] = None if a.get('plug') == 'all' or not l else next((x for x in l if x['plug'] == a.get('plug')), None) or (next((x for x in l if x['virtual']), None) if a.get('mode') == 'extra' else next((x for x in l if x['first']), None))
        x, y = float(o[1]), float(o[2]); p = area.get('part')
        if p: x, y = p[0] + x * (p[2] - p[0]), p[1] + y * (p[3] - p[1])
        l, s = area.get('all'), area.get('one')
        if l and s: W, H = max(i['x'] + i['w'] for i in l), max(i['y'] + i['h'] for i in l); x, y = (s['x'] + x * s['w']) / W, (s['y'] + y * s['h']) / H
        return [o[0], x, y, *o[3:]]
    @staticmethod
    def to_eyes(p, o):
        try: p.stdin.write(json.dumps(o).encode() + b'\n')
        except (OSError, RuntimeError): pass
    async def half(self, line, who, name, h, local):
        """The other end of something that was asked for: joins the one who waits for it."""
        f = self.waits.get(h.get('sid')); over = asyncio.Event()
        if f and not f.done() and str(h.get('sid')).startswith(('s', 'f')): f.set_result((line, over)); await over.wait()
    @staticmethod
    async def pipe(a, b):
        async def way(x, y):
            while (f := await x.get()): await y.send(f[1])
        l = [asyncio.ensure_future(way(a, b)), asyncio.ensure_future(way(b, a))]; await asyncio.wait(l, return_when=asyncio.FIRST_COMPLETED); [x.cancel() for x in l]; a.close(); b.close()
    # files
    async def file(self, line, who, name, h, local):
        """{to, name, size}: then data, then {end, sha}. To this laptop, or on to another device."""
        if h.get('haul'): return await self.hauled(line, h, name)
        to, size = h.get('to'), int(h.get('size') or 0); self.n += 1; j = {'id': f'j{self.n}', 'name': str(h.get('name'))[:200], 'size': size, 'done': 0, 'from': who, 'to': to, 'state': 'on', '_line': line}; self.jobs[j['id']] = j; self.tell_all(); ok, say = False, 'It was interrupted.'
        try: ok, say = await (self.up_to(line, h, j) if local and str(to).startswith('up/') else self.keep(line, h, j, name) if to == 'laptop' else self.on_to(line, h, j, name))
        except OSError as e: say = 'There is no space left.' if e.errno == 28 else 'The file could not be written.'
        finally:
            j['state'] = 'ok' if ok else 'bad'; j['say'] = say
            try: await line.send({'ok': ok, 'say': say})
            except Exception: pass
            j.pop('_line', None); old = [k for k, x in self.jobs.items() if '_line' not in x]; [self.jobs.pop(k) for k in old[:-60]]   # the list stays short
            self.tell_all(); asyncio.get_running_loop().call_later(120 if ok else 600, lambda: self.jobs.pop(j['id'], None))
    async def keep(self, line, h, j, name):
        import shutil
        os.makedirs(self.folder, exist_ok=True); folder = self.folder; quiet = isinstance(j, haul.Part)   # asked for by the laptop itself, and looked at there
        if h.get('folder'):
            if not quiet and not await self.may(j['from'], name, 'disk'): return False, self.NO
            try: folder = os.path.realpath(h['folder']) if quiet else disk.ok(h['folder'])
            except OSError: return False, 'That lies outside the shared folders.'
        if j['size'] > shutil.disk_usage(folder).free - ((200 << 20) if folder == self.folder else (10 << 20)): return False, 'There is not enough space there.'
        path = free_name(folder, str(h.get('name') or 'file'))
        if h.get('over') and h.get('folder') and os.path.isfile(old := os.path.join(folder, os.path.basename(str(h['name'])))): path = disk.ok(old)   # a program saves its own file again
        part = path + '.part'; s = hashlib.sha256(); good = False; last = 0; await line.send({'ok': True, 'go': True})
        try:
            with open(part, 'xb') as o:
                while (f := await line.get()):
                    if f[0]:
                        o.write(f[1]); s.update(f[1]); j['done'] += len(f[1])
                        if j['done'] > j['size'] + (1 << 20) and j['size']: return False, 'The file is longer than announced.'
                        if time.monotonic() - last > .5: last = time.monotonic(); self.tell_all()
                    elif isinstance(f[1], dict) and 'end' in f[1]: good = f[1].get('sha') == s.hexdigest() if 'sha' in f[1] else h.get('page') and f[1].get('size') == j['done'] == j['size']; break
            if not good: return False, 'It did not arrive whole.'
            os.replace(part, path); j['path'] = path
            if quiet: return True, os.path.basename(path)
            self.box.add(kind='file', name=os.path.basename(path), path=path, size=j['done'], **{'from': name}); self.tell_windows({'t': 'box'})
            if h.get('clip'): import base64; await self.clip_put({'kind': 'image', 'data': base64.b64encode(open(path, 'rb').read()).decode()} if str(h.get('mime')).startswith('image/') else {'kind': 'files', 'paths': [path]})
            if h.get('scan'): self.tell_windows({'t': 'page', 'sid': h['scan'], 'path': path}); return True, os.path.basename(path)
            if int(h.get('left') or 0) == 0: n = int(h.get('count') or 1); facts.notify(f'{name} sent {n} files' if n > 1 else f'{name} sent a file', f'In {os.path.basename(folder)}' if n > 1 else os.path.basename(path), 'folder-download-symbolic')
            return True, os.path.basename(path)
        finally:
            if os.path.exists(part): os.remove(part)
    async def up_to(self, line, h, j):
        """To the computer that this one belongs to."""
        try: other = await self.guest.open({**{k: h.get(k) for k in ('name', 'size', 'mime', 'left', 'count')}, 'ch': 'file', 'to': 'laptop'})
        except OSError: return False, 'That computer does not answer.'
        try:
            a = await other.get()
            if not a or not a[1].get('go'): return False, a[1].get('say') if a else 'It was interrupted.'
            await line.send(a[1])
            while (x := await line.get()):
                await other.send(x[1]); j['done'] += len(x[1]) if x[0] else 0
                if not x[0]: a = await asyncio.wait_for(other.get(), 60); return (bool(a[1].get('ok')), a[1].get('say') or '') if a else (False, 'It did not arrive whole.')
            return False, 'It was interrupted.'
        finally: other.close()
    async def on_to(self, line, h, j, name):
        if j['to'] not in self.on: return False, 'That device is not connected right now.'
        self.n += 1; sid = f'f{self.n}'; f = self.waits[sid] = asyncio.get_running_loop().create_future(); self.on[j['to']].line.put({'t': 'do', 'act': 'take', 'sid': sid, 'n': self.n, 'who': name, 'name': j['name'], 'size': j['size'], 'mime': h.get('mime'), **{k: h.get(k) for k in ('left', 'count', 'folder', 'clip', 'app', 'extra', 'quiet', 'over') if h.get(k) is not None}})
        try: other, over = await asyncio.wait_for(f, 20)
        except asyncio.TimeoutError: return False, 'The other device did not answer.'
        finally: self.waits.pop(sid, None)
        try:
            await line.send({'ok': True, 'go': True}); last = 0; s = hashlib.sha256() if h.get('page') else None
            while (x := await line.get()):
                if s and x[0]: s.update(x[1])
                elif s and isinstance(x[1], dict) and 'end' in x[1]:
                    if not x[1].get('size') == j['done'] == j['size']: return False, 'It did not arrive whole.'
                    x = (0, {'end': 1, 'sha': s.hexdigest()})
                await other.send(x[1])
                if x[0]:
                    j['done'] += len(x[1])
                    if time.monotonic() - last > .5: last = time.monotonic(); self.tell_all()
                elif isinstance(x[1], dict) and 'end' in x[1]: a = await asyncio.wait_for(other.get(), 60); return (bool(a[1].get('ok')), a[1].get('say') or '') if a and a[0] == 0 else (False, 'It did not arrive whole.')
                if other.shut or other.r.at_eof(): a = await other.get(); return False, (a[1].get('say') if a and a[0] == 0 else '') or 'The other device stopped it.'
            return False, 'It was interrupted.'
        finally: over.set()
    async def give(self, line, who, name, h, local):
        """A device fetches a file: from a shared folder, or one that was just offered to it. Folders are packed on the way."""
        path = str(h.get('path') or ''); real = os.path.realpath(path); of = str(h.get('of') or 'laptop')
        if of != 'laptop':
            try: a, other, over = await self.fetched(who, name, of, path, int(h.get('from') or 0))
            except haul.No as e: await line.send({'ok': False, 'say': str(e)}); return
            try:
                await line.send(a)
                while not line.shut and (f := await other.get()):
                    await line.send(f[1])
                    if not f[0]: await asyncio.wait_for(line.get(), 120); break
            except asyncio.TimeoutError: pass
            finally: over()
            return
        if real not in self.lent:
            if not await self.may(who, name, 'disk'): await line.send({'ok': False, 'say': self.NO}); return
            try: real = disk.ok(path)
            except OSError: await line.send({'ok': False, 'say': 'That lies outside the shared folders.'}); return
        tmp = None
        try:
            if os.path.isdir(real):
                import shutil, tempfile; most = await asyncio.to_thread(lambda: sum(os.path.getsize(os.path.join(d, f)) for d, _, l in os.walk(real) for f in l if os.path.isfile(os.path.join(d, f))))
                if most > shutil.disk_usage('/var/tmp').free - (2 << 30): await line.send({'ok': False, 'say': 'The laptop has no space to pack this folder.'}); return
                tmp = tempfile.mkdtemp(prefix='knit-', dir='/var/tmp'); real = await asyncio.to_thread(shutil.make_archive, os.path.join(tmp, os.path.basename(real) or 'folder'), 'zip', real)
            size = os.path.getsize(real); start = max(0, min(size, int(h.get('from') or 0))); s = hashlib.sha256(); import mimetypes; await line.send({'ok': True, 'size': size, 'name': os.path.basename(real), 'mime': mimetypes.guess_type(real)[0] or ''})
            with open(real, 'rb') as f:
                f.seek(start)
                while (d := await asyncio.to_thread(f.read, 1 << 18)):
                    s.update(d); await line.send(d)
                    if line.shut: return
            await line.send({'end': 1, 'sha': s.hexdigest()}); await asyncio.wait_for(line.get(), 120)
        except OSError as e: await line.send({'ok': False, 'say': 'The file cannot be read.'})
        except asyncio.TimeoutError: pass
        finally:
            if tmp: import shutil; shutil.rmtree(tmp, ignore_errors=True)
    async def term(self, line, who, name, h, local):
        self.n += 1; key = f't{self.n}'; self.shows(key, f'{name} has a terminal', 'term', line, who)
        try: await self.shells.attend(line, h)
        finally: self.hides(key)
    async def speed(self, line, who, name, h, local):
        """Zeros in both directions, to measure the way between."""
        n = max(1, min(64, int(h.get('n') or 16))); await line.send({'ok': True})
        for _ in range(n * 4): await line.send(bytes(1 << 18))
        await line.send({'end': 1})
        while (f := await line.get()):
            if not f[0]: await line.send({'end': 1}); return
    async def near(self, line, h):
        """Pairing without a code: both screens show the same six digits, and both people say so."""
        import secrets
        if self.trust.near < time.monotonic() or not self.windows: await line.send({'ok': False, 'say': 'On the laptop, open Knit and press "Add a device" first.'}); return
        i, bound = str(h.get('id'))[:64], str(h.get('near'))
        if ('near', i) in self.waits or not i or i in ('laptop', 'local') or len(self.waits) > 200: return
        mine = secrets.token_bytes(32); await line.send({'ok': True, 'name': socket.gethostname(), 'nonce': mine.hex()}); f = await asyncio.wait_for(line.get(), 20)
        try: other = bytes.fromhex(f[1]['nonce'])
        except (TypeError, KeyError, ValueError): return
        if len(other) != 32 or hashlib.sha256(other).hexdigest() != bound: await line.send({'ok': False, 'say': 'That did not fit together. Try again.'}); return
        w = self.waits['near', i] = asyncio.get_running_loop().create_future(); d = trust.Trust.digits(trust.fingerprint(), other, mine, i); self.tell_windows({'t': 'near', 'id': i, 'name': str(h.get('name') or 'Phone')[:60], 'digits': d})
        try:
            there = asyncio.ensure_future(line.get()); done, _ = await asyncio.wait({there, w}, timeout=120, return_when=asyncio.FIRST_COMPLETED)
            if there in done and not (there.result() and isinstance(there.result()[1], dict) and there.result()[1].get('yes')): return
            if w in done and not w.result(): await line.send({'ok': False, 'say': 'It was refused on the laptop.'}); return
            await asyncio.wait({there, w}, timeout=120)
            if not (there.done() and w.done() and there.result() and there.result()[1].get('yes') and w.result()): await line.send({'ok': False, 'say': 'It was not confirmed on both sides.'}); return
            key = self.trust.welcome(h); await line.send({'ok': bool(key), 'key': key, 'name': socket.gethostname(), 'hosts': trust.addresses() + trust.outside(), 'away': self.away.ticket}); self.tell_windows({'t': 'paired', 'id': i}); self.tell_all(); await asyncio.sleep(.3)
        finally: self.waits.pop(('near', i), None); self.tell_windows({'t': 'nearoff', 'id': i})
    # microphone, camera, sound
    async def play(self, line, who, name, h, local):
        """What the device plays, from this laptop's loudspeakers."""
        p = ears.speaker(name); key = f'p{p.pid}'; self.shows(key, f'This laptop plays {name}', 'play', line, who); line.put({'ok': True})
        try:
            while (f := await line.get()):
                if f[0]: ears.say(p, f[1])
                if p.poll() is not None: break
        finally: p.kill(); self.hides(key)
    async def mic(self, line, who, name, h, local):
        p = ears.mic(name, int(h.get('hz') or 48000)); key = f'm{p.pid}'; self.shows(key, f'{name} is the microphone', 'mic', line, who); line.put({'ok': True})
        try:
            while (f := await line.get()):
                if f[0]: ears.say(p, f[1])
                if p.poll() is not None: break
        finally: p.kill(); self.hides(key)
    @staticmethod
    def pour(p, d):
        try: p.stdin.write(d); p.stdin.flush()
        except (OSError, ValueError): pass
    async def cam(self, line, who, name, h, local):
        p = ears.cam(int(h.get('turn') or 0), int(h.get('w') or 1280), int(h.get('h') or 720), bool(h.get('mirror')))
        if not p: await line.send({'ok': False, 'say': 'Set up the camera first: in Knit on the laptop, "Phone as camera".'}); return
        key = f'c{p.pid}'; self.shows(key, f'{name} is the camera', 'cam', line, who); line.put({'ok': True})
        try:
            while (f := await line.get()):
                if f[0]: await asyncio.to_thread(self.pour, p, struct.pack('>I', len(f[1]) - 9) + f[1][9:])
                if p.poll() is not None: break
        finally: p.kill(); self.hides(key)
    async def sound(self, line, who, name, h, local):
        """What the laptop plays, for the phone."""
        p = ears.sound(h.get('app')); key = f'a{p.pid}'; self.shows(key, f'{name} plays the laptop\'s sound', 'sound', line, who); opus = ears.packed(p) if h.get('opus') else None; line.put({'ok': True, 'opus': bool(opus)}); r = asyncio.StreamReader(); await asyncio.get_running_loop().connect_read_pipe(lambda: asyncio.StreamReaderProtocol(r), (opus or p).stdout)
        async def out():
            while opus: n = int.from_bytes(await r.readexactly(2)); d = await r.readexactly(n); line.waiting() < 20000 and line.put(d[12:])
            while (d := await r.read(3840)):
                if line.waiting() < (40000 if not h.get('calm') else 150000): line.put(d)   # late sound is left out, not queued
        t = asyncio.ensure_future(out())
        try:
            while await line.get(): pass
        finally: p.kill(); opus and opus.kill(); t.cancel(); self.hides(key)
    # life
    def seek(self):
        """Answers phones that look for this laptop in the network; only those that know its fingerprint."""
        me = trust.b64(trust.fingerprint())[:16].encode()
        class Seek(asyncio.DatagramProtocol):
            def connection_made(s, t): s.t = t
            def datagram_received(s, d, a):
                if d == b'knit*' and self.trust.near > time.monotonic(): s.t.sendto(b'knit*' + struct.pack('>H', trust.PORT) + socket.gethostname().encode()[:60], a)   # only while "Add a device" is open
                d == b'knit?' + me and s.t.sendto(b'knit!' + me + struct.pack('>H', trust.PORT), a)
        return Seek
    async def run(self):
        trust.certificate(); self.loop; asyncio.ensure_future(self.ports.run()); self.guest.begin()
        try: os.unlink(LOCAL)
        except OSError: pass
        old = os.umask(0o177); a = await asyncio.start_unix_server(lambda r, w: self.came(r, w, True), LOCAL, limit=wire.LIMIT); os.umask(old); b = await asyncio.start_server(self.came, None, trust.PORT, ssl=trust.context(), limit=wire.LIMIT, ssl_handshake_timeout=8)
        try: await asyncio.get_running_loop().create_datagram_endpoint(self.seek(), local_addr=('0.0.0.0', trust.PORT + 1))
        except OSError as e: print('search:', e, file=sys.stderr)
        print('Knit is ready on port', trust.PORT, flush=True); await asyncio.gather(a.serve_forever(), b.serve_forever(), self.steady(self.pulse), self.steady(self.guard), self.steady(self.away.run))
class Flow:
    """Keeps the picture near. At most a tenth of a second is on the way; until there is an answer, new pictures are left out before they are encoded, so none that follow are spoiled.
    If the network is the reason, the quality goes down until it fits. If the other device is only slow at showing them, it stays."""
    def __init__(self, line, rate, order, steady=False, dev=None): self.dev = dev if dev and dev.way == 'internet' else None; self.least = 400 if self.dev else 1500; self.steady = steady; self.tight = 0; self.line, self.top, self.rate, self.order = line, rate, rate, order; self.out = 0; self.held = self.skip = False; self.good = self.low = time.monotonic(); self.asked = 0; self.wait = 0.0; self.dev and self.start(min(rate, 3000))   # over the internet: begin small and grow
    def start(self, n): self.rate = n; self.order(['rate', n]); self.fit()
    def room(self): return 6 + min(24, int((self.dev.delay or 0) * .03)) if self.dev else 6   # pictures that may be on the way
    def limit(self, n): self.top = self.rate = n; self.order(['rate', n])
    def ack(self, n, wait=0): self.out = max(0, self.out - int(n)); self.wait = self.wait * .9 + float(wait) * .1; self.look()
    def look(self):
        now = time.monotonic(); full = self.out > self.room() or self.line.waiting() > max(40000, self.rate * 1000 // 8 // 10)
        if full != self.held: self.held = full; self.order(['hold', full])
        if full:
            if self.wait < 5 and now - self.low > .4: self.rate = max(self.least, self.rate * 3 // 4); self.order(['rate', self.rate]); self.low = now
            self.good = now; self.fit()
        elif now - self.good > 3 and self.rate < self.top: self.rate = min(self.top, self.rate * 5 // 4); self.order(['rate', self.rate]); self.good = now; self.fit()
    def fit(self):
        """With little room, fewer points look better than more squares."""
        n = 0 if self.steady or self.rate >= 5000 or self.top < 5000 else 720 if self.rate >= 2500 else 540 if self.rate >= 1000 else 400
        if n != self.tight: self.tight = n; self.order(['tight', n])
    def frame(self, d):
        if self.line.waiting() > 1 << 20: self.skip = True; return   # nothing goes through at all
        if self.skip:
            if not d[0]:
                if time.monotonic() - self.asked > .25: self.asked = time.monotonic(); self.order(['idr'])
                return
            self.skip = False
        self.out += 1; self.line.put(d); self.look()
def main():
    try: asyncio.run(Hub().run())
    except KeyboardInterrupt: pass
    except OSError as e: print('Knit cannot start:', e, file=sys.stderr); return 1

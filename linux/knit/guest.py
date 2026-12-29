"""This computer as a member of another one's Knit: it lends its own devices there and uses what is there, while its own service goes on for its own phones."""
import asyncio, hashlib, json, os, secrets, socket, ssl, struct, sys, time
from . import away, disk, facts, ports, trust, wire, wires
class Guest:
    def __init__(self, hub): self.hub = hub; self.data = trust.read('guest.json', {}); self.line = None; self.board = []; self.world = {}; self.me = ''; self.name = self.data.get('name', ''); self.hand = {}; self.task = None; self.n = 0; self.waits = {}; self.stay = set(); self.far = away.Way()
    on = property(lambda self: self.line is not None)
    def begin(self):
        if self.data.get('key') and not self.task: self.task = asyncio.ensure_future(self.run())
    def leave(self):
        self.task and self.task.cancel(); self.task = None; self.line and self.line.close(); self.data = {}
        try: os.unlink(os.path.join(trust.HERE, 'guest.json'))
        except OSError: pass
        self.board = []; self.hub.tell_all()
    def hello(self): return {'id': self.data.get('id') or 'pc-' + hashlib.sha256(trust.fingerprint()).hexdigest()[:20], 'name': socket.gethostname(), 'what': 'computer', 'can': {}}
    async def reach(self, host, port, pin=None):
        far = away.good(host)
        if far: port, host = await self.far.door(host), '127.0.0.1'
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE; r, w = await asyncio.wait_for(asyncio.open_connection(host, port, ssl=c, limit=wire.LIMIT), 20 if far else 4); seen = hashlib.sha256(w.get_extra_info('ssl_object').getpeercert(True)).digest()
        if pin and trust.b64(seen) != pin: w.close(); raise ssl.SSLError('another computer answers there')
        w.get_extra_info('socket').setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); return wire.Line(r, w), seen
    # finding and joining
    @staticmethod
    async def near(t=1.5):
        """Who in this network has "Add a device" open: [(name, address, port)]."""
        got = {}; me = set(trust.addresses())
        class Ask(asyncio.DatagramProtocol):
            def datagram_received(s, d, a):
                if d[:5] == b'knit*' and len(d) > 7 and a[0] not in me | {'127.0.0.1'} - set(os.environ.get('KNIT_ALSO', '').split(',')): got[a[0]] = (d[7:].decode('utf-8', 'replace'), a[0], struct.unpack('>H', d[5:7])[0])
        t0, _ = await asyncio.get_running_loop().create_datagram_endpoint(Ask, local_addr=('0.0.0.0', 0), allow_broadcast=True); s = json.loads(facts.run('ip', '-j', '-4', 'addr')[1] or '[]'); to = {'255.255.255.255', *(x['broadcast'] for i in s for x in i.get('addr_info', []) if x.get('broadcast'))}
        for _ in range(3):
            for b in to:
                try: t0.sendto(b'knit*', (b, trust.PORT + 1))
                except OSError: pass
            await asyncio.sleep(t / 3)
        t0.close(); return list(got.values())
    async def join(self, host, port, ask):
        """Six digits on both screens; ask(digits, name) waits for the yes here."""
        mine = secrets.token_bytes(32); h = self.hello(); l = None
        try:
            l, pin = await self.reach(host, port); await l.send({**h, 'near': hashlib.sha256(mine).hexdigest()}); f = await asyncio.wait_for(l.get(), 15)
            if not f or not f[1].get('ok'): return False, f[1].get('say') if f else 'No answer.'
            name = f[1].get('name') or host; other = bytes.fromhex(f[1]['nonce'])
            if len(other) != 32: return False, 'That did not fit together.'
            await l.send({'nonce': mine.hex()}); yes = await ask(trust.Trust.digits(pin, mine, other, h['id']), name); await l.send({'yes': bool(yes)})
            if not yes: return False, ''
            f = await asyncio.wait_for(l.get(), 150)
            if not f or not f[1].get('ok') or not f[1].get('key'): return False, f[1].get('say') if f else 'It was refused there.'
            self.data = {'id': h['id'], 'key': f[1]['key'], 'pin': trust.b64(pin), 'port': port, 'hosts': list(dict.fromkeys([host, *f[1].get('hosts', [])])), 'name': name, 'away': f[1].get('away') or (host if away.good(host) else '')}; trust.write('guest.json', json.dumps(self.data, indent=1)); self.name = name; self.task and self.task.cancel(); self.task = None; self.begin(); return True, f'Connected with {name}'
        except (OSError, ValueError, KeyError, asyncio.TimeoutError, ssl.SSLError) as e: print('join:', repr(e), file=sys.stderr); return False, 'That computer does not answer.'
        finally: l and l.close()
    async def open(self, h):
        why = OSError('no address')
        for x in [*self.data.get('hosts', []), *([self.data['away']] if away.good(self.data.get('away')) else [])]:
            try: l, _ = await self.reach(x, self.data['port'], self.data['pin'])
            except (OSError, asyncio.TimeoutError) as e: why = e; continue
            self.data['hosts'] = [x, *[y for y in self.data['hosts'] if y != x]] if not away.good(x) else self.data['hosts']; await l.send({**self.hello(), 'key': self.data['key'], **h}); return l
        raise why
    # the main line
    async def run(self):
        wait = 1
        while True:
            try:
                l = await self.open({'ch': 'main'}); f = await asyncio.wait_for(l.get(), 15)
                if f and f[1].get('forgotten'): facts.notify('Knit', f'{self.name} does not know this computer any more. Join it again.'); self.task = None; self.leave(); return
                if not f or not f[1].get('ok'): raise OSError('refused')
                self.me = f[1].get('me') or self.hello()['id']; self.name = f[1].get('name') or self.name; self.line = l; wait = 1; self.tell(); seen = time.monotonic()
                while (f := await asyncio.wait_for(l.get(), 30)):
                    m = f[1]; t = m.get('t') if isinstance(m, dict) else None
                    if t == 'board': self.board = m['v']; self.hub.tell_all()
                    elif t == 'all': new = {'devices': m.get('devices') or [], 'jobs': m.get('jobs') or []}; new != self.world and (setattr(self, 'world', new), self.hub.tell_windows(self.hub.everything(True)))
                    elif t == 'ping': l.put({'t': 'pong', 'v': m['v']})
                    elif t == 'done': x = self.waits.pop(m.get('n'), None); x and not x.done() and x.set_result((bool(m.get('ok')), m.get('say') or '', m.get('d')))
                    elif t == 'do': asyncio.ensure_future(self.order(m))
            except (OSError, asyncio.TimeoutError, ssl.SSLError): pass
            except Exception as e: print('guest:', repr(e), file=sys.stderr)
            finally:
                if self.line: self.line.close(); self.line = None; self.board = []; self.world = {}; [self.drop(p) for p in list(self.hand)]; self.hub.tell_all()
            await asyncio.sleep(wait); wait = min(20, wait * 2)
    def tell(self):
        if self.line: self.line.put({'t': 'state', 'v': {'ports': self.hub.ports.list(), 'battery': self.hub.here.get('battery') if self.hub.here else None}})
    def there(self): return [{'id': 'up/' + d['id'], 'name': d['name'], 'what': d['what'], 'on': True, 'state': {}} for d in self.world.get('devices') or [] if d.get('on') and d['id'] != self.me]
    def jobs(self): return [{**j, 'id': 'up/' + j['id']} for j in self.world.get('jobs') or [] if j.get('by') == self.me]
    async def copy(self, v):
        """A copy with a device of the other computer: that one carries it, and sees this one as a device."""
        way = lambda x: x[3:] if x.startswith('up/') else self.me if x == 'laptop' else ''
        if not (a := way(str(v.get('from')))) or not (b := way(str(v.get('to')))): return False, 'These two do not know each other. Copy it to this computer first.', None
        return await self.full('copy', {**v, 'from': a, 'to': b})
    async def ask(self, act, v, to='laptop'): return (await self.full(act, v, to))[:2]
    async def full(self, act, v, to='laptop'):
        if not self.line: return False, f'{self.name or "The other computer"} is not connected right now.', None
        self.n += 1; n = self.n; f = self.waits[n] = asyncio.get_running_loop().create_future(); self.line.put({'t': 'do', 'to': to, 'act': act, 'v': v, 'n': n})
        try: return await asyncio.wait_for(f, 95)
        except asyncio.TimeoutError: self.waits.pop(n, None); return False, 'No answer.', None
    async def bring(self, m, v, read):
        """A file of this computer for another device there: brought into its folder, or read from any place in it."""
        l = None
        try:
            p = await asyncio.to_thread(disk.ok, v.get('path')); size = os.path.getsize(p); name = os.path.basename(p); import mimetypes; kind = mimetypes.guess_type(p)[0] or ''; f = open(p, 'rb'); s = hashlib.sha256()
            if read: l = await self.open({'ch': 'take', 'sid': v['sid']}); await l.send({'ok': True, 'size': size, 'name': name, 'mime': kind}); f.seek(int(v.get('from') or 0))
            else:
                l = await self.open({'ch': 'file', 'to': v.get('for') or 'laptop', 'name': name, 'size': size, 'mime': kind, **{k: v[k] for k in ('folder', 'haul') if v.get(k)}}); a = await asyncio.wait_for(l.get(), 30)
                if not a or a[0] or not a[1].get('go'): return
            with f:
                while (d := await asyncio.to_thread(f.read, 1 << 18)):
                    s.update(d); await l.send(d)
                    if l.shut: return
            await l.send({'end': 1, 'sha': s.hexdigest()}); await asyncio.wait_for(l.get(), 60)
        except (OSError, asyncio.TimeoutError, KeyError) as e:
            if read and l: await l.send({'ok': False, 'say': 'The file cannot be read.'})
            elif v.get('haul') and not l:
                try: l = await self.open({'ch': 'file', 'haul': v['haul'], 'bad': 'A file could not be read.'})
                except OSError: pass
        finally: l and l.close()
    async def order(self, m):
        h = self.hub; act, v, p, who = m.get('act'), m.get('v'), str(m.get('port') or ''), str(m.get('who') or self.name); ok, say = True, ''; l = self.line; done = lambda ok, say='': l and l.put({'t': 'done', 'n': m.get('n'), 'ok': ok, 'say': say})
        if trust.setting('pause') and act not in ('lendoff',): return done(False, f'Sharing is paused on {socket.gethostname()}.')
        try:
            if act == 'hands':
                if not h.cover and await h.may('up', self.name, 'hands'): h.use_hands(v)
                return
            if act in ('lend', 'borrow'):
                x = h.ports.port(p)
                if not x: return done(False, 'It is not plugged in any more.')
                if not await h.may('up', self.name, 'sound' if act == 'borrow' or x['kind'] in ('sound', 'out') else 'lend'): return done(False, h.NO)
                if x['kind'] in ports.HANDS: self.take(p, who); return done(True)
                done(True); await (self.lend(m['sid'], p, x, who) if act == 'lend' else self.borrow(m['sid'], p, who)); return
            if act in ('fetch', 'read'):
                if not isinstance(v, dict) or not await h.may('up', self.name, 'disk'): return done(False, h.NO)
                done(True, '' if act == 'read' else 'It is on its way'); return await self.bring(m, v, act == 'read')
            if act == 'take' and m.get('folder') and not await h.may('up', self.name, 'disk'): return done(False, h.NO)
            if act == 'take': line = await self.open({'ch': 'take', 'sid': m['sid']}); await h.file(Mute(line), 'up', self.name, {**{k: m.get(k) for k in ('name', 'size', 'mime', 'left', 'count', 'folder') if m.get(k) is not None}, 'to': 'laptop', **({'left': 1} if m.get('quiet') else {})}, False); return
            if act == 'lendoff': self.drop(p)
            elif act == 'view': from . import apps; ok = apps.spawn([sys.executable, '-m', 'knit', 'watch', 'up/' + str(v.get('of')), str(v.get('port') or ''), str(v.get('name') or '')], 'watch')
            elif act == 'cast':
                if not await h.may('up', self.name, 'screen'): return done(False, h.NO)
                done(True); line = await self.open({'ch': 'cast', 'sid': m['sid']}); await h.screen(Mute(line), 'up', self.name, {'mode': 'screen', 'fps': m.get('fps') or 60, 'rate': m.get('rate') or 12000}, False); return
            else: ok, say, d = await h.act(act, m, 'up', self.name); l and l.put({'t': 'done', 'n': m.get('n'), 'ok': ok, 'say': say, 'd': d}); return
        except ports.Refused as e: ok, say = False, str(e)
        except Exception as e: print('guest order:', act, repr(e), file=sys.stderr); ok, say = False, f'That did not work on {socket.gethostname()}.'
        done(ok, say)
    async def lend(self, sid, p, x, who):
        l = await self.open({'ch': 'wire', 'sid': sid}); key = f'g{sid}'
        try: src = await self.hub.ports.lend(p, who)
        except ports.Refused as e: await l.send({'no': str(e)}); l.close(); return
        self.hub.shows(key, f'{who} uses {x["name"]}', 'cam' if x['kind'] == 'cam' else 'mic' if x['kind'] == 'mic' else 'sound', l); l.put(src.head)
        async def orders():
            while (f := await l.get()): f[0] == 0 and src.order(f[1])
            src.close()
        t = asyncio.ensure_future(orders()); skip = False
        try:
            while (f := await src.get()):
                if not f[0]: l.put(f[1]); continue
                if x['kind'] == 'cam':
                    if l.waiting() > 400000: skip = True; continue
                    if skip and not f[1][0]: src.order(['idr']); continue
                    skip = False
                elif l.waiting() > 40000: continue
                l.put(f[1])
        finally: src.close(); t.cancel(); l.close(); self.hub.hides(key)
    async def borrow(self, sid, p, who):
        l = await self.open({'ch': 'wire', 'sid': sid}); f = await l.get()
        if not f or f[0]: l.close(); return
        try: k = self.hub.ports.borrow(p, f[1], who)
        except ports.Refused: l.close(); return
        k.lost = lambda: l.put(['idr']); key = f'g{sid}'; self.hub.shows(key, f'{who} works here', 'sound', l)
        try:
            while (f := await l.get()):
                if f[0]: k.give(f[1])
                if k.dead(): break
        finally: k.close(); l.close(); self.hub.hides(key)
    # keyboards and mice of this computer
    def take(self, p, who):
        self.drop(p); x = self.hub.ports.inputs[p]; h = self.hand[p] = ports.Hand(x[2], x[0], lambda l: self.line and self.line.put({'t': 'hands', 'port': p, 'v': l}), self.turn, lambda: self.hand.pop(p, None)); h.send_away(True); facts.notify(f'{x[1]} now works on {who}', 'Ctrl Alt K brings it back here, and there again.', 'input-keyboard-symbolic')
    def drop(self, p): h = self.hand.pop(p, None); h and h.close()
    def turn(self): on = not any(h.want for h in self.hand.values()); [h.send_away(on) for h in self.hand.values()]; facts.notify('Keyboard and mouse: there again' if on else 'Keyboard and mouse: back here', '', 'input-keyboard-symbolic')
    # for the window here
    def rows(self, own):
        """What is on the other board, together with the own one."""
        if not self.line: return own
        up = []; mine = {tuple(r['from']): r for r in own}
        for r in self.board:
            now = [{**n, 'key': 'up|' + n['key'], 'via': 'up'} for n in r['now']]; can = [{**c, 'via': 'up', 'from': r['from']} for c in r['can']]; o = mine.get(('laptop', r['from'][1])) if r['from'][0] == self.me else None
            if o: o['now'] = o['now'] + now; o['can'] = o['can'] + can
            else: up.append({**r, 'from': ['up/' + r['from'][0], r['from'][1]], 'now': now, 'can': can})
        return own + up
class Mute:
    """The first word of the screen, "ok", is not for the other side."""
    def __init__(self, l): self.l = l; self.first = True
    def put(self, x):
        if self.first and isinstance(x, dict) and 'ok' in x and 'size' not in x: self.first = False; return None if x['ok'] else self.l.put({**x, 'no': x.get('say', '')})
        self.l.put(x)
    async def send(self, x): self.put(x)
    def __getattr__(self, k): return getattr(self.l, k)

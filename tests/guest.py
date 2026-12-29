"""A second Linux computer: a service of its own that joins the first and lends and uses in both directions. Both run here, with different settings."""
from lender import *; from fake import local; from knit import wire, trust; import subprocess, sys
good = bad = 0; T = os.path.dirname(os.environ['KNIT_DEAF'])
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else i, flush=True)
def sh(*a, t=10): return subprocess.run(a, capture_output=True, text=True, timeout=t)
async def eventually(f, t=8):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if (r := f()): return r
        await asyncio.sleep(.05)
    return f()
class Win:
    """The window of one of the two."""
    async def go(self, sock): r, w = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], sock), limit=wire.LIMIT); self.l = wire.Line(r, w); await self.l.send({'ch': 'main'}); self.s = {}; self.done = {}; self.n = 0; asyncio.ensure_future(self.read()); return self
    async def read(self):
        while (f := await self.l.get()):
            if f[0] == 0: self.s[f[1].get('t')] = f[1]; f[1].get('t') == 'done' and (self.done.__setitem__(f[1]['n'], (f[1]['ok'], f[1].get('say'))), self.__dict__.setdefault('full', {}).__setitem__(f[1]['n'], f[1]))
    async def do(self, act, v): self.n += 1; n = self.n; self.l.put({'t': 'do', 'to': 'laptop', 'act': act, 'v': v, 'n': n}); return await eventually(lambda: self.done.get(n), 12)
    rows = property(lambda s: (s.s.get('board') or {}).get('v', []))
    def row(self, kind, of, name=None): return next((r for r in self.rows if r['kind'] == kind and r['from'][0].startswith(of) and (not name or r['name'] == name)), None)
    async def plug(self, r, to, kind): c = next((c for c in r['can'] if c['to'][0].startswith(to) and c['kind'] == kind), None); return await self.do('plug', {'from': c.get('from') or r['from'], 'to': c['to'], 'via': c.get('via')}) if c else (False, f'no way to {to}: {r["can"]}')
async def main():
    A = await Win().go(os.environ['KNIT_SOCKET']); os.makedirs(T + '/cfg2', exist_ok=True); [os.remove(os.path.join(d, f)) for d, _, l in os.walk(T + '/cfg2') for f in l]; os.makedirs(T + '/data2', exist_ok=True); env = {**os.environ, 'XDG_CONFIG_HOME': T + '/cfg2', 'KNIT_PORT': '47930', 'KNIT_SOCKET': 'knit-test2.sock', 'KNIT_DATA': T + '/data2', 'KNIT_DEAF': T + '/keys2', 'KNIT_CAMERA': os.environ['KNIT_CAMERA'].replace('cam.mkv', 'cam2.mkv'), 'KNIT_FAKE_INPUT': 'KNITSECOND', 'KNIT_DOWNLOADS': T + '/down2'}; open(T + '/keys2', 'w').close(); open(T + '/keys', 'w').close(); log = open(T + '/hub2.log', 'w'); h = subprocess.Popen([sys.executable, '-m', 'knit', 'service'], env=env, stdout=log, stderr=log); await asyncio.sleep(1.2); B = await Win().go('knit-test2.sock')
    global HOST; HOST = '127.0.0.1'
    if os.environ.get('FAR'): trust.settle(away=True); A.l.put({'t': 'fresh'}); A.l.put({'t': 'awaynow'}); await eventually(lambda: (A.s.get('awaynow') or {}).get('v'), 15); HOST = A.s['awaynow']['v']; print('     over the internet')
    try:
        B.l.put({'t': 'joinup', 'host': HOST, 'port': 47910}); await eventually(lambda: B.s.get('joined')); ok('no entry while "Add a device" is closed', B.s['joined']['ok'] is False, B.s.get('joined')); B.s.pop('joined'); A.l.put({'t': 'near'}); await asyncio.sleep(.2); B.l.put({'t': 'joinup', 'host': HOST, 'port': 47910}); await eventually(lambda: B.s.get('updigits') and A.s.get('near')); ok('both show the same six digits', B.s['updigits']['digits'] == A.s['near']['digits'], (B.s.get('updigits'), A.s.get('near'))); A.l.put({'t': 'same', 'id': A.s['near']['id'], 'yes': True}); await asyncio.sleep(.3); ok('one yes is not enough', 'joined' not in B.s); B.l.put({'t': 'upyes', 'yes': True}); ok('joined', (await eventually(lambda: B.s.get('joined')) or {}).get('ok'), B.s.get('joined'))
        ok('the first sees what the second has', await eventually(lambda: A.row('mic', 'pc-') and A.row('cam', 'pc-') and A.row('screen', 'pc-')), A.rows); ok('and the second what the first has', await eventually(lambda: B.row('cam', 'up/laptop')), [r['from'] for r in B.rows]); a = A.row('mic', 'pc-')['from'][0]
        A.l.put({'t': 'right', 'id': a, 'right': 'lend', 'v': 'yes'}); r = await A.plug(A.row('sound', 'laptop'), 'pc-', 'speaker'); ok('what the first plays is heard on the second', r and r[0], r); await A.do('unplug', next(n['key'] for n in A.row('sound', 'laptop')['now']))
        r = await B.plug(B.row('cam', 'up/laptop'), a, 'vcam'); ok('the second takes the camera of the first', r and r[0], r); await asyncio.sleep(1.5); ok('real pictures in its virtual camera', os.path.exists(T + '/cam2.mkv') and os.path.getsize(T + '/cam2.mkv') > 20000); ok('the board of the second says so', await eventually(lambda: any(n['on'] for n in B.row('cam', 'up/laptop')['now']))); r = await B.do('unplug', B.row('cam', 'up/laptop')['now'][0]['key']); ok('and can end it', r and r[0] and await eventually(lambda: not B.row('cam', 'up/laptop')['now']), r)
        f = asyncio.ensure_future(A.plug(A.row('cam', 'pc-'), 'laptop', 'vcam')); r = await asyncio.wait_for(f, 14) if True else 0; print('     asked on the second:', r); 
        kb = Dev('KNITSECOND keys', [*range(1, 120), 125]); ok('a keyboard at the second appears on the first', await eventually(lambda: A.row('keys', 'pc-'))); open(T + '/cfg2/knit/settings.json', 'a').close()
        kb1 = Dev('KNITTEST keys', [*range(1, 120), 125]); await eventually(lambda: A.row('keys', 'laptop')); r = await A.plug(A.row('keys', 'laptop'), 'pc-', 'hands'); ok('the keyboard of the first on the second', r and r[0], r); await asyncio.sleep(.3); kb1.do((1, 30, 1)); kb1.do((1, 30, 0)); ok('types there, by a real virtual keyboard', await eventually(lambda: '1 30 0' in open(T + '/keys2').read()), open(T + '/keys2').read()); ok('and not here', '1 30' not in open(T + '/keys').read()); kb1.close(); kb.close()
        c = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['KNIT_SOCKET']), limit=wire.LIMIT); l = wire.Line(*c); await l.send({'ch': 'screen', 'of': a, 'fps': 30, 'rate': 8000}); fr = []; end = time.monotonic() + 8
        while time.monotonic() < end and not any(x[0] for x in fr):
            try: x = await asyncio.wait_for(l.get(), 4)
            except asyncio.TimeoutError: break
            if not x: break
            fr.append(x)
        ok('the screen of the second in a window of the first', any(x[0] for x in fr) and any(x[0] == 0 and 'size' in x[1] for x in fr), [x[1] if x[0] == 0 else 'pic' for x in fr][:4]); l.close()
        import hashlib, shutil; shutil.rmtree(T + '/down2', ignore_errors=True); os.makedirs(T + '/down2'); d = os.urandom(9 << 20); sha = hashlib.sha256(d).hexdigest()
        async def give(sock, to):
            c = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], sock), limit=wire.LIMIT); l = wire.Line(*c); await l.send({'ch': 'file', 'to': to, 'name': 'big ü.bin', 'size': len(d), 'mime': '', 'count': 1, 'left': 0}); g = await asyncio.wait_for(l.get(), 15)
            if not g or not g[1].get('ok'): return g
            for n in range(0, len(d), 1 << 18): await l.send(d[n:n + (1 << 18)])
            await l.send({'end': 1, 'sha': sha}); g = await asyncio.wait_for(l.get(), 20); l.close(); return g
        has = lambda p: [f for b, _, fs in os.walk(p) for f in fs if hashlib.sha256(open(os.path.join(b, f), 'rb').read()).hexdigest() == sha]
        for name, sock, to, p in (('a file to the second computer', os.environ['KNIT_SOCKET'], a, T + '/down2'), ('and one back', 'knit-test2.sock', 'up/laptop', os.environ['KNIT_DOWNLOADS'])): g = await give(sock, to); ok(name, g and g[1].get('ok') and await eventually(lambda: has(p)), g)
        async def at(w, to, act, v): w.n += 1; n = w.n; w.l.put({'t': 'do', 'to': to, 'act': act, 'v': v, 'n': n}); w.full = getattr(w, 'full', {}); return await eventually(lambda: w.full.get(n), 15) or {}
        for w, to, mine, theirs, name in ((A, a, os.environ['KNIT_DOWNLOADS'], T + '/down2', 'the second computer'), (B, 'up/laptop', T + '/down2', os.environ['KNIT_DOWNLOADS'], 'the first, from the second')):
            os.makedirs(theirs + '/Pics/in', exist_ok=True); open(theirs + '/Pics/in/x.bin', 'wb').write(d); r = await at(w, to, 'ls', {}); q = r.get('d') or []; ok('folders of ' + name, any(x['path'] == theirs for x in q), r); r = await at(w, to, 'ls', {'path': theirs + '/Pics'}); ok('and inside', [x['name'] for x in r.get('d') or []] == ['in'], r)
            r = await at(w, 'laptop', 'copy', {'from': to, 'to': 'laptop', 'folder': mine, 'items': [{'path': theirs + '/Pics', 'name': 'Pics', 'dir': True}]}); f = mine + '/Pics/in/x.bin'; ok('a folder from ' + name, r.get('ok') and await eventually(lambda: os.path.exists(f) and hashlib.sha256(open(f, 'rb').read()).hexdigest() == sha, 12), r)
            r = await at(w, 'laptop', 'copy', {'from': 'laptop', 'to': to, 'folder': theirs, 'items': [{'path': mine + '/Pics', 'name': 'Pics', 'dir': True}]}); f = theirs + '/Pics (2)/in/x.bin'; ok('a folder to ' + name, r.get('ok') and await eventually(lambda: os.path.exists(f) and hashlib.sha256(open(f, 'rb').read()).hexdigest() == sha, 12), r); [shutil.rmtree(x, ignore_errors=True) for x in (mine + '/Pics', theirs + '/Pics', theirs + '/Pics (2)')]
        h.terminate(); h.wait(5); ok('the second is switched off: its things go', await eventually(lambda: not A.row('mic', 'pc-'))); h = subprocess.Popen([sys.executable, '-m', 'knit', 'service'], env=env, stdout=log, stderr=log); ok('and come back by themselves', await eventually(lambda: A.row('mic', 'pc-'), 10))
    finally: h.terminate(); h.wait(5); print(open(T + '/hub2.log').read()[-600:]); print(f'{good} good, {bad} bad')
asyncio.run(main())

"""Storage of every device: a real drive in the laptop (a loop device), two phones with folders, and a browser."""
from fake import *; from cdp import Page; import errno, shutil, subprocess, time
good = bad = 0; OUT = os.path.dirname(os.environ['KNIT_DEAF']); DOWN = os.environ['KNIT_DOWNLOADS']; URL = 'https://127.0.0.1:47910'
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else i, flush=True)
def sh(*a): return subprocess.run(a, capture_output=True, text=True, timeout=40)
async def eventually(f, t=8):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if (r := f()): return r
        await asyncio.sleep(.05)
    return f()
class Store(Phone):
    """A phone that keeps files."""
    def begin(self): self.root = f'{OUT}/store-{self.id}'; shutil.rmtree(self.root, ignore_errors=True); os.makedirs(self.root + '/Pics'); self.quiet = []; self.slow = 0; return self
    async def live(self):
        self.m, _ = await self.ch('main'); self.free = 1 << 40
        while (f := await self.m.get()):
            x = f[1]
            if x.get('t') == 'ping': self.m.put({'t': 'pong', 'v': x['v']})
            elif x.get('t') == 'do': asyncio.ensure_future(self.do(x))
    def row(self, p): s = os.stat(p); return {'path': p, 'name': os.path.basename(p), 'dir': os.path.isdir(p), 'size': 0 if os.path.isdir(p) else s.st_size, 'when': int(s.st_mtime)}
    async def do(self, x):
        v = x.get('v') or {}; done = lambda ok=True, say='', d=None: self.m.put({'t': 'done', 'n': x.get('n'), 'ok': ok, 'say': say, 'd': d}); a = x['act']
        if a == 'ls': done(d=[self.row(e.path) for e in os.scandir(v['path'])] if v.get('path') else [{**self.row(self.root), 'root': True, 'free': self.free, 'space': 1 << 41}])
        elif a == 'mkdir': p = os.path.join(v['path'], v['name']); os.mkdir(p); done(d=p)
        elif a == 'trash': shutil.rmtree(v['path']) if os.path.isdir(v['path']) else os.remove(v['path']); done()
        elif a == 'fetch':
            done(); d = open(v['path'], 'rb').read(); l, g = await self.ch('file', to=v['for'], name=os.path.basename(v['path']), size=len(d), **{k: v[k] for k in ('folder', 'haul') if k in v})
            if g.get('go'):
                for i in range(0, len(d), 1 << 17): await l.send(d[i:i + (1 << 17)]); self.slow and await asyncio.sleep(self.slow)
                await l.send({'end': 1, 'sha': hashlib.sha256(d).hexdigest()}); await asyncio.wait_for(l.get(), 20)
            l.close()
        elif a == 'read':
            d = open(v['path'], 'rb').read(); l = await self.open({'ch': 'take', 'sid': v['sid']}); await l.send({'ok': True, 'size': len(d), 'name': os.path.basename(v['path'])})
            for i in range(v['from'], len(d), 1 << 17): await l.send(d[i:i + (1 << 17)])
            await l.send({'end': 1, 'sha': ''}); await l.get(); l.close()
        elif a == 'take':
            self.quiet.append(x.get('quiet')); l = await self.open({'ch': 'take', 'sid': x['sid']}); h = hashlib.sha256(); p = os.path.join(x.get('folder') or self.root, x['name'])
            with open(p, 'wb') as o:
                while (f := await l.get()):
                    if f[0]: h.update(f[1]); o.write(f[1])
                    else: good = h.hexdigest() == f[1]['sha']; await l.send({'ok': good, 'say': 'kept'}); break
            await asyncio.sleep(.1); l.close()
def clean():
    for l in sh('losetup', '-n', '-O', 'NAME,BACK-FILE').stdout.splitlines():
        if 'stick.img' in l: sh('udisksctl', 'unmount', '-b', l.split()[0], '--no-user-interaction'); sh('udisksctl', 'loop-delete', '-b', l.split()[0], '--no-user-interaction')
async def main():
    clean(); img = OUT + '/stick.img'; os.path.exists(img) and os.remove(img); sh('truncate', '-s', '300M', img); sh('mkfs.vfat', '-n', 'KNITTEST', img); r = sh('udisksctl', 'loop-setup', '-f', img, '--no-user-interaction'); dev = r.stdout.strip().rstrip('.').split()[-1] if r.returncode == 0 else ''; print('   ', r.stdout.strip() or r.stderr.strip()); await asyncio.sleep(.5); r = sh('udisksctl', 'mount', '-b', dev, '--no-user-interaction'); stick = next((x['path'] for x in __import__('knit.drives').drives.listing(True) if x['name'] == 'KNITTEST'), None); ok('a drive is in the laptop', stick, r.stderr)
    w = await local(); await w.get(); state, done, num = {}, {}, [0]
    async def look():
        while (f := await w.get()):
            if f[0] == 0: state[f[1].get('t')] = f[1]; f[1].get('t') == 'done' and done.__setitem__(f[1]['n'], f[1])
    asyncio.ensure_future(look())
    async def ask(act, **v): num[0] += 1; n = num[0]; w.put({'t': 'do', 'to': 'laptop', 'act': act, 'v': v, 'n': n}); return await eventually(lambda: done.get(n), 25)
    async def pair(p): state.pop('invite', None); w.put({'t': 'invite'}); a = await p.pair((await eventually(lambda: state.get('invite')))['v']); asyncio.ensure_future(p.live()); return p
    async def haul(src, items, dst, folder, wait=40, **k):
        a = await ask('copy', **{'from': src, 'items': items, 'to': dst, 'folder': folder, **k})
        if not a['ok'] or a['say'] == 'Moved': return a['ok'], a['say']
        await asyncio.sleep(.15); j = await eventually(lambda: (x := [j for j in (state['all'].get('jobs') or []) if j['id'][0] == 'h']) and x[-1]['state'] != 'on' and x[-1], wait); return (j['state'] == 'ok', j['say']) if j else (False, 'never ended')
    a = await pair(Store('p1', 'Phone').begin()); b = await pair(Store('p2', 'Tablet').begin()); await eventually(lambda: sum(d['on'] for d in state['all']['devices']) == 3)
    l = (await ask('ls'))['d']; s = next((x for x in l if x['name'] == 'KNITTEST'), None); ok('it is among the storages, with its space', s and s['kind'] == 'drive' and s['eject'] and s['space'] > 290e6 and s['free'] > 0, l); ok('the disk inside the laptop is not shared by itself', not any(x['path'].endswith('/hdd') for x in l), l); ok('phones hear of it', await eventually(lambda: any(d['id'] == 'laptop' and any(x['name'] == 'KNITTEST' for x in d['state'].get('drives', [])) for d in state['all']['devices'])))
    os.makedirs(stick + '/Trip/Day 1'); os.makedirs(stick + '/Trip/empty'); one, two = os.urandom(30 << 20), os.urandom(3 << 20); open(stick + '/Trip/film.mp4', 'wb').write(one); open(stick + '/Trip/Day 1/ä photo.jpg', 'wb').write(two); open(stick + '/Trip/.secret', 'w').write('x'); T = lambda p: open(p, 'rb').read() if os.path.exists(p) else None
    t = time.monotonic(); r = await haul('laptop', [{'path': stick + '/Trip', 'name': 'Trip', 'dir': True}], 'p1', a.root); ok(f'a whole folder from the drive to the phone ({33 / (time.monotonic() - t):.0f} MB/s)', r[0] and T(a.root + '/Trip/film.mp4') == one and T(a.root + '/Trip/Day 1/ä photo.jpg') == two and os.path.isdir(a.root + '/Trip/empty'), r); ok('without hidden files, and without a message for each', not os.path.exists(a.root + '/Trip/.secret') and all(a.quiet), a.quiet)
    r = await haul('p1', [{'path': a.root + '/Trip', 'name': 'Trip', 'dir': True}], 'p2', b.root + '/Pics'); ok('the folder from the phone to the tablet', r[0] and T(b.root + '/Pics/Trip/film.mp4') == one, r)
    r = await haul('p2', [{'path': b.root + '/Pics/Trip', 'name': 'Trip', 'dir': True}], 'laptop', stick); ok('from the tablet onto the drive, beside the one that is there', r[0] and T(stick + '/Trip (2)/film.mp4') == one and T(stick + '/Trip/film.mp4') == one, (r, os.listdir(stick)))
    r = await haul('laptop', [{'path': stick + '/Trip (2)', 'name': 'Trip (2)', 'dir': True}], 'laptop', ''); ok('from the drive into Downloads', r[0] and T(DOWN + '/Trip (2)/film.mp4') == one, (r, os.listdir(DOWN)))
    r = await haul('p1', [{'path': a.root + '/Trip/film.mp4', 'name': 'film.mp4', 'size': len(one)}], 'laptop', stick, move=True); ok('moving: there, and gone here', r[0] and T(stick + '/film.mp4') == one and not os.path.exists(a.root + '/Trip/film.mp4'), r)
    r = await haul('laptop', [{'path': stick + '/Trip', 'name': 'Trip', 'dir': True}], 'laptop', stick + '/Trip'); ok('a folder does not go into itself', not r[0], r); open(DOWN + '/large', 'wb').truncate(400 << 20); r = await haul('laptop', [{'path': DOWN + '/large', 'name': 'large', 'size': 400 << 20}], 'laptop', stick); ok('too large is said before', not r[0] and 'space' in r[1], r); os.remove(DOWN + '/large')
    a.slow = .02; open(a.root + '/big', 'wb').write(one * 2); r0 = await ask('copy', **{'from': 'p1', 'items': [{'path': a.root + '/big', 'name': 'big', 'size': 60 << 20}], 'to': 'laptop', 'folder': stick}); await asyncio.sleep(1); j = next((j for j in state['all']['jobs'] if j['id'][0] == 'h' and j['state'] == 'on'), {'done': 0, 'size': 0, 'id': ''}); ok('progress is seen', 0 < j['done'] < j['size'] == 60 << 20, j); w.put({'t': 'stop', 'id': j['id']}); await asyncio.sleep(1); ok('Stop leaves nothing behind', not [x for x in os.listdir(stick) if x.startswith('big')], os.listdir(stick)); a.slow = 0
    g, h = await a.ch('get', of='p2', path=b.root + '/Pics/Trip/film.mp4', **{'from': 1000}); d = b''
    while (f := await g.get()) and f[0]: d += f[1]
    ok('the phone reads a file of the tablet from the middle', d == one[1000:], (h, len(d)))
    r = await ask('copy', **{'from': 'p2', 'items': [{'path': b.root + '/Pics/Trip/Day 1', 'name': 'Day 1', 'dir': True}], 'to': 'laptop', 'folder': OUT}); ok('the owner may choose any folder of the laptop', r['ok'] and await eventually(lambda: T(OUT + '/Day 1/ä photo.jpg') == two), r); shutil.rmtree(OUT + '/Day 1', ignore_errors=True)
    for i, v in enumerate(({'to': 'laptop', 'folder': OUT}, {'to': 'laptop', 'folder': OUT, 'quiet': 1, 'own': 1}, {'to': 'laptop', 'folder': OUT, 'haul': 'h1', 'quiet': 1})): l, g = await a.ch('file', name='evil', size=1, **v); ok(f'a phone cannot write elsewhere ({i})', not (g or {}).get('go') and not os.path.exists(OUT + '/evil'), g); l.close()
    os.symlink('/etc', DOWN + '/out'); os.makedirs(DOWN + '/.keys', exist_ok=True); open(DOWN + '/.keys/k', 'w').write('x'); r = [(await ask('ls', path=p))['ok'] for p in (DOWN + '/out', DOWN + '/.keys', '/run/media', stick + '/../hdd', '/etc')]; ok('nothing outside, nothing hidden', not any(r), r)
    # a browser
    w.put({'t': 'inviteweb'}); v = (await eventually(lambda: state.get('inviteweb')))['v']; P = await Page().begin(1, URL + '/#' + v['code']); await P.until("$('code').value"); await P.js("$('me').value='Friend'; $('f').requestSubmit()"); ok('the browser sees the storages', await P.until("$('stores').children.length==3"), (P.log, await P.js("$('say').textContent+'|'+$('code').value+'|'+$('stores').children.length+'|'+$('name').textContent")))
    B = (await eventually(lambda: [d['id'] for d in state['all']['devices'] if d['what'] == 'browser']))[0]; w.put({'t': 'right', 'id': B, 'right': 'disk', 'v': 'no'}); await asyncio.sleep(.3); q = json.loads(await P.js("ask('ls',{path:''}).then(JSON.stringify)")); q2 = json.loads(await P.js("ask('ls',{path:''},'p1').then(JSON.stringify)")); ok('and nothing in them without the right', not q['ok'] and not q2['ok'], (q, q2)); w.put({'t': 'right', 'id': B, 'right': 'disk', 'v': 'yes'}); await asyncio.sleep(.3)
    await P.js("knit.go(devs.find(d=>d.id=='laptop'))"); ok('opens the laptop', await P.until("knit.list.some(x=>x.name=='KNITTEST')"), P.log); await P.shot(OUT + '/web-roots.png'); await P.js("[...document.querySelectorAll('#flist .row')].find(r=>r.textContent.includes('KNITTEST')).click()"); ok('opens the drive', await P.until("knit.list.some(x=>x.name=='film.mp4')"), P.log)
    q = (lambda s: json.loads(s) if s and s[0] == '[' else (s, P.log))(await P.js("knit.link(knit.list.find(x=>x.name=='film.mp4')).then(u=>fetch(u,{headers:{Range:'bytes=5000-'}})).then(async r=>JSON.stringify([r.status,r.headers.get('content-range'),[...new Uint8Array(await crypto.subtle.digest('SHA-256',await r.arrayBuffer()))].map(x=>x.toString(16).padStart(2,'0')).join('')]))")); ok('downloads, from any place', q == [206, f'bytes 5000-{len(one) - 1}/{len(one)}', hashlib.sha256(one[5000:]).hexdigest()], q)
    await P.js("knit.upload([new File([new Uint8Array(3000000).fill(7)],'from browser.bin')])"); ok('uploads onto the drive', await P.until("knit.list.some(x=>x.name=='from browser.bin')") and T(stick + '/from browser.bin') == b'\x07' * 3000000, P.log)
    await P.js("knit.chosen.add(knit.list.find(x=>x.name=='from browser.bin')); bar()"); await P.shot(OUT + '/web-files.png'); await P.js("knit.lift([...knit.chosen],false); knit.go(devs.find(d=>d.id=='p2'))"); await P.until("knit.list.length==1"); await P.js("document.querySelector('#flist .row').click()"); await P.until("knit.at.way.length==1 && knit.list.length"); await P.shot(OUT + '/web-carry.png'); await P.js("knit.put()"); ok('copies from the drive to the tablet, from the browser', await eventually(lambda: T(b.root + '/from browser.bin') == b'\x07' * 3000000), P.log); await P.js("knit.upload([new File(['hi'],'hi.txt')])"); ok('uploads to the tablet', await eventually(lambda: T(b.root + '/hi.txt') == b'hi'), await P.js("$('fsay').textContent")); print('    page:', P.log[:3]); P.close()
    r = await ask('eject', path=stick); ok('taken out safely', r['ok'] and not os.path.ismount(stick), r); await asyncio.sleep(2); l = (await ask('ls'))['d']; ok('and gone from the list', not any(x['name'] == 'KNITTEST' for x in l), l); r = await ask('ls', path=stick); ok('and shut', not r['ok'], r)
    dev and sh('udisksctl', 'unmount', '-b', dev, '--no-user-interaction'); dev and sh('udisksctl', 'loop-delete', '-b', dev, '--no-user-interaction'); print(f'{good} good, {bad} bad')
try: asyncio.run(main())
finally: clean()

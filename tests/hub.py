"""The hub from outside. Runs with its own settings, the hidden screen and the silent sound system."""
import asyncio, glob, hashlib, os, struct, subprocess, sys, time, fcntl, statistics; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *
good = bad = 0
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else i, flush=True)
async def main():
    w = await local(); ok('the window reaches the hub', (await w.get())[1]['ok']); w.put({'t': 'invite'}); qr = (await until(w, lambda m: m.get('t') == 'invite'))['v']; print('   ', qr[:70] + '…')
    p = Phone(); x = Phone('evil', 'Evil'); a = await x.pair(qr.replace('&t=', '&t=A')); ok('wrong token is refused', not a['ok']); a = await p.pair(qr); ok('and has used up the code', not a['ok']); w.put({'t': 'invite'}); qr = (await until(w, lambda m: m.get('t') == 'invite'))['v']; a = await p.pair(qr); ok('pairing', a['ok'] and len(a['key']) == 64, a); x.key = 'nonsense'; l, a = await x.ch('main'); ok('unknown device stays out', not a['ok'] and a['forgotten']); l, a = await x.ch('screen'); ok('also from the screen', not a['ok'])
    m, a = await p.ch('main'); ok('main line', a['ok']); m.put({'t': 'state', 'v': {'battery': 77}}); a = await until(w, lambda m: m.get('t') == 'all' and any(d['id'] == 'p1' and d['state'].get('battery') == 77 for d in m['devices'])); ok('the window sees the phone\'s battery', a); L = next(d for d in a['devices'] if d['id'] == 'laptop'); ok('and the laptop\'s own state', 'cpu' in L['state'], L)
    async def do(**k): do.n += 1; m.put({'t': 'do', 'to': 'laptop', 'n': do.n, **k}); a = await until(m, lambda x, n=do.n: x.get('t') == 'done' and x['n'] == n, 10); return a and (a['ok'], a['say'])
    do.n = 0; subprocess.run(['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0']); ok('volume', (await do(act='volume', v=40))[0]); ok('volume is right', '0.40' in subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'], capture_output=True, text=True).stdout); ok('text to the clipboard', (await do(act='clip', v='from the phone ✓'))[0]); a = await do(act='clipget'); ok('and back', a == (True, 'from the phone ✓'), a); a = await do(act='link', v='file:///etc/passwd'); ok('only web links', not a[0]); a = await do(act='run', v='nothing'); ok('unknown command', not a[0]); a = await do(act='bogus'); ok('unknown order', not a[0])
    # orders from the window to the phone
    w.put({'t': 'do', 'to': 'p1', 'act': 'ring', 'n': 5}); a = await until(m, lambda x: x.get('t') == 'do'); ok('order reaches the phone', a and a['act'] == 'ring'); m.put({'t': 'done', 'n': a['n'], 'ok': True, 'say': 'rings'}); a = await until(w, lambda x: x.get('t') == 'done'); ok('answer comes back', a and a['say'] == 'rings' and a['n'] == 5)
    # screen
    for mode, size in (('screen', None), ('extra', (1600, 900))):
        l, a = await p.ch('screen', mode=mode, w=size and size[0], h=size and size[1], rate=12000); ok(f'{mode}: opens', a and a['ok'], a); T = []; B = 0; dim = None; end = time.monotonic() + 5; late = []; keys = 0
        async def wave():
            import math
            for i in range(600): l.put(['p', .5 + .3 * math.cos(i / 9), .5 + .3 * math.sin(i / 9)]); await asyncio.sleep(.008)
        t = asyncio.ensure_future(wave())
        while time.monotonic() < end:
            try: f = await asyncio.wait_for(l.get(), 3)
            except asyncio.TimeoutError: break
            if f is None: break
            if f[0] == 0: dim = f[1].get('size', dim)
            else: k, ts = struct.unpack('>BQ', f[1][:9]); keys += k; T.append(time.monotonic()); late.append(T[-1] * 1000 - ts / 1000); B += len(f[1]); l.put(['ack', 1])
        t.cancel(); T2 = [x for x in T if x > T[0] + 1] if T else []; f = len(T2) / (T2[-1] - T2[0]) if len(T2) > 2 else 0; ok(f'{mode}: pictures of the right size', dim == [1920, 1080] if mode == 'screen' else dim == [1600, 900], dim); ok(f'{mode}: moves ({f:.0f} a second, {B * 8 / 5e6:.1f} Mbit/s, {statistics.median(late) if late else 0:.1f} ms from encoder to phone)', f > 55, f); l.put(['idr']); g = None
        for _ in range(90):
            l.put(['p', .2 + _ / 300, .2]); g = await asyncio.wait_for(l.get(), 3)
            if g[0] and g[1][0]: break
        ok(f'{mode}: fresh picture on demand', g[0] and g[1][0]); 
        if mode == 'screen':   # a slow network: do not acknowledge
            l.put(['ack', 999]); n = 0; t = asyncio.ensure_future(wave()); end = time.monotonic() + 2
            while time.monotonic() < end:
                try: f = await asyncio.wait_for(l.get(), .3); n += f[0]
                except asyncio.TimeoutError: pass
            t.cancel(); ok(f'slow network: it stops piling up ({n} pictures without answer)', n < 12, n); l.put(['ack', 999]); t = asyncio.ensure_future(wave()); end = time.monotonic() + 1.5; first = None
            while time.monotonic() < end:
                f = await asyncio.wait_for(l.get(), 2)
                if f[0]: first = f[1][0] if first is None else first; l.put(['ack', 1])
            t.cancel(); ok('and starts again', first is not None, first)
        l.close(); await asyncio.sleep(.8)
    ok('no film process is left', not subprocess.run(['pgrep', '-f', 'knit.eyes'], capture_output=True).stdout)
    # files
    os.makedirs(os.environ['KNIT_DOWNLOADS'], exist_ok=True); data = os.urandom(30 << 20); sha = hashlib.sha256(data).hexdigest()
    async def send(to, line, name, d, sum_, **k):
        l, a = await line.ch('file', to=to, name=name, size=len(d), **k)
        if not a.get('go'): return a
        for i in range(0, len(d), 1 << 18): await l.send(d[i:i + (1 << 18)])
        await l.send({'end': 1, 'sha': sum_}); a = await asyncio.wait_for(l.get(), 20); l.close(); return a[1]
    t = time.time(); a = await send('laptop', p, '../../evil\x00name.bin', data, sha); s = 30 / (time.time() - t); got = glob.glob(os.environ['KNIT_DOWNLOADS'] + '/*'); ok(f'file to the laptop ({s:.0f} MB/s)', a['ok'] and len(got) == 1 and open(got[0], 'rb').read() == data, (a, got)); ok('its name cannot lead elsewhere', got and os.path.dirname(got[0]) == os.environ['KNIT_DOWNLOADS'], got); a = await send('laptop', p, os.path.basename(got[0]), b'x', hashlib.sha256(b'x').hexdigest()); ok('same name twice: both stay', a['ok'] and len(glob.glob(os.environ['KNIT_DOWNLOADS'] + '/*')) == 2); a = await send('laptop', p, 'broken', b'abc', 'wrong'); ok('damaged file is thrown away', not a['ok'] and len(glob.glob(os.environ['KNIT_DOWNLOADS'] + '/*')) == 2); a = await send('laptop', p, 'empty.txt', b'', hashlib.sha256(b'').hexdigest()); ok('empty file', a['ok'], a); a = await send('nobody', p, 'a', b'abc', ''); ok('to nobody', not a['ok'])
    w.put({'t': 'invite'}); qr = (await until(w, lambda m: m.get('t') == 'invite'))['v']; p2 = Phone('p2', 'Tablet'); await p2.pair(qr); m2, _ = await p2.ch('main')
    async def taker():
        a = await until(m2, lambda x: x.get('act') == 'take'); l = await p2.open({'ch': 'take', 'sid': a['sid']}); h = hashlib.sha256()
        while (f := await l.get()):
            if f[0]: h.update(f[1])
            else: await l.send({'ok': h.hexdigest() == f[1]['sha'], 'say': 'kept'}); await asyncio.sleep(.2); return a['name']
    t = asyncio.ensure_future(taker()); a = await send('p2', p, 'photo.jpg', data[:5 << 20], hashlib.sha256(data[:5 << 20]).hexdigest()); ok('phone to tablet, through the laptop', a['ok'] and await t == 'photo.jpg', a)
    # the tablet looks at the phone
    async def caster():
        a = await until(m, lambda x: x.get('act') == 'cast'); m.put({'t': 'done', 'n': a['n'], 'ok': True}); l = await p.open({'ch': 'cast', 'sid': a['sid']}); l.put({'size': [720, 1600]}); l.put(b'\x01' + bytes(8) + b'picture'); return (await l.get())[1]
    t = asyncio.ensure_future(caster()); l, a = await p2.ch('screen', of='p1'); s = (await l.get())[1]; d = (await l.get())[1]; l.put(['t', 0, 'd', .5, .5]); ok('tablet sees and touches the phone', a['ok'] and s['size'] == [720, 1600] and d.endswith(b'picture') and await t == ['t', 0, 'd', .5, .5], (a, s)); l.close()
    async def no(): a = await until(m, lambda x: x.get('act') == 'cast'); m.put({'t': 'done', 'n': a['n'], 'ok': False, 'say': 'No, thanks.'})
    t = asyncio.ensure_future(no()); l, a = await p2.ch('screen', of='p1'); ok('a refusal is told', not a['ok'] and a['say'] == 'No, thanks.', a)
    # microphone and sound
    l, a = await p.ch('mic'); import math; tone = b''.join(struct.pack('<h', int(12000 * math.sin(i / 48000 * 2 * math.pi * 440))) for i in range(48000))
    async def sing():
        for _ in range(6):
            for i in range(0, 96000, 1920): l.put(tone[i:i + 1920]); await asyncio.sleep(.0195)
    t = asyncio.ensure_future(sing()); await asyncio.sleep(1.2); r = await asyncio.to_thread(subprocess.run, ['timeout', '1.8', 'pw-cat', '--record', '--raw', '--format', 's16', '--rate', '48000', '--channels', '1', '--target', 'knit_mic', '-'], capture_output=True); v = struct.unpack(f'<{len(r.stdout) // 2}h', r.stdout[:len(r.stdout) // 2 * 2]); v = v[len(v) // 2:]; cross = sum(a < 0 <= b for a, b in zip(v, v[1:])) / max(1, len(v)) * 48000; ok(f'the phone is a microphone here (hears {cross:.0f} Hz, sent 440)', abs(cross - 440) < 12 and max(v or [0]) > 8000, (len(v), max(v or [0]))); t.cancel(); l.close()
    tp = subprocess.Popen(['ffmpeg', '-v', 'quiet', '-re', '-f', 'lavfi', '-i', 'sine=f=600:d=8,volume=8', '-f', 'pulse', 'x']); await asyncio.sleep(.5); l, a = await p.ch('sound'); b = b''; end = time.monotonic() + 2.2
    while time.monotonic() < end:
        try: b += (await asyncio.wait_for(l.get(), .5))[1]
        except asyncio.TimeoutError: pass
    tp.kill(); v = struct.unpack(f'<{len(b) // 4 * 2}h', b[:len(b) // 4 * 4])[::2]; v = v[len(v) // 2:]; cross = sum(a < 0 <= b for a, b in zip(v, v[1:])) / max(1, len(v)) * 48000; ok(f'the phone hears the laptop ({cross:.0f} Hz of 600)', abs(cross - 600) < 15, (len(b), cross)); l.close(); l, a = await p.ch('cam'); ok('camera without set-up says what to do', not a['ok'] and 'Set up' in a['say'], a)
    # the kernel keyboard: read back from the device itself, held so that nothing reaches the desktop
    if os.environ.get('HANDS'):
        from knit.hands import Hands; os.environ.pop('KNIT_DEAF', None); h = Hands(); await asyncio.sleep(.02); dev = {}
        for n in glob.glob('/sys/class/input/event*/device/name'):
            t = open(n).read().strip()
            if t.startswith('Knit'): dev[t] = '/dev/input/' + n.split('/')[4]
        fds = {}
        for t, d in dev.items():
            for _ in range(50):
                try: fds[t] = os.open(d, os.O_RDONLY | os.O_NONBLOCK); fcntl.ioctl(fds[t], 0x40044590, 1); break
                except OSError: time.sleep(.01)
        ok('the kernel has a new keyboard and mouse', len(fds) == 2, dev)
        if len(fds) == 2:
            rest = h.text('Hi, 5% ok?\nनम'); h.order(['m', 3.6, -2]); h.order(['m', .6, 0]); h.order(['b', 1, True]); h.order(['b', 1, False]); h.order(['s', 0, 15]); time.sleep(.4); ev = {t: [struct.unpack('llHHi', e) for b in [os.read(f, 1 << 16)] for e in (b[i:i + 24] for i in range(0, len(b), 24))] for t, f in fds.items()}; k = [(c, v) for *_, t, c, v in ev['Knit phone keyboard'] if t == 1]; ok('typing arrives as keys', k[:4] == [(42, 1), (35, 1), (35, 0), (42, 0)] and (28, 1) in k, k[:8]); ok('letters no keyboard has are handed on', rest == 'नम', rest); mm = ev['Knit phone mouse']; ok('mouse way adds up', sum(v for *_, t, c, v in mm if (t, c) == (2, 0)) == 4 and sum(v for *_, t, c, v in mm if (t, c) == (2, 1)) == -2); ok('click and wheel', (272, 1) in [(c, v) for *_, t, c, v in mm if t == 1] and (8, -1) in [(c, v) for *_, t, c, v in mm if t == 2], mm)
        h.close()
    # noise
    import ssl, socket, random
    for i in range(60):
        try:
            c = ssl._create_unverified_context(); s = c.wrap_socket(socket.create_connection(('127.0.0.1', trust.PORT), 3)); s.settimeout(1); s.send(random.choice([os.urandom(200), struct.pack('>IB', 0xffffffff, 0), struct.pack('>IB', 3, 0) + b'abc', struct.pack('>IB', 2, 0) + b'[]', struct.pack('>IB', 2, 0) + b'{}'])); s.close()
        except OSError: pass
    ok('60 nonsense connections: still there', (await do(act='mute'))[0]); w.put({'t': 'forget', 'id': 'p2'}); await asyncio.sleep(.3); l, a = await p2.ch('main'); ok('forgotten means locked out', not (a and a['ok'])); print(f'{good} good, {bad} bad')
asyncio.run(main())

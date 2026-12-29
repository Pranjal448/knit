"""The real app on the emulator with other devices around it: every wire to and from the phone."""
from lender import *; from fake import local, until; import subprocess, sys, adb as A
from adb import sh, check, shot, tap, wait, find; T = asyncio.to_thread; APK = os.path.expanduser('~/knit/out/Knit-debug.apk'); P = 'io.github.knit'; KEYS = os.environ['KNIT_DEAF']
def Q(i, k, n): return {'id': i, 'kind': k, 'name': n, 'main': True}
async def ev(f, t=8):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if (r := f()): return r
        await asyncio.sleep(.1)
    return f()
KB = [30, 31, 32, 48, 46, 29, 56, 37, 28, 57, *range(16, 26), 42]
def device(name, i, keys, rel=()):
    p = subprocess.Popen([A.ADB, 'shell', 'uinput', '-'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True); c = [{'type': 100, 'data': [1, 2] if rel else [1]}, {'type': 101, 'data': keys}] + ([{'type': 102, 'data': list(rel)}] if rel else []); p.stdin.write(json.dumps({'id': i, 'command': 'register', 'name': name, 'vid': 0x1234, 'pid': 0x5670 + i, 'bus': 'usb', 'configuration': c}) + '\n'); p.stdin.flush(); return p
def press(p, i, *e): p.stdin.write(json.dumps({'id': i, 'command': 'inject', 'events': [x for t in e for x in (*t, 0, 0, 0)]}) + '\n'); p.stdin.flush()
async def main():
    w = await local(); state = {}; done = {}; only = sys.argv[1:]; part = lambda n: not only or n in only
    async def look():
        while (f := await w.get()): f[0] == 0 and (state.__setitem__(f[1].get('t'), f[1]), f[1].get('t') == 'done' and done.__setitem__(f[1]['n'], (f[1]['ok'], f[1].get('say'))))
    asyncio.ensure_future(look())
    async def ask(act, v, t=14): ask.n += 1; n = ask.n; w.put({'t': 'do', 'to': 'laptop', 'act': act, 'v': v, 'n': n}); return await ev(lambda: done.get(n), t)
    ask.n = 100; plug = lambda a, b: ask('plug', {'from': a, 'to': b}); un = lambda a, b: ask('unplug', '>'.join((*a, *b))); row = lambda d, i: next((r for r in (state.get('board') or {}).get('v', []) if r['from'] == [d, i]), None); on = lambda d, i: (r := row(d, i)) and any(x['on'] for x in r['now'])
    async def code(): state.pop('invite', None); w.put({'t': 'invite'}); return (await ev(lambda: state.get('invite')))['v']
    g = Gear(1, [Q('mic:1', 'mic', 'Microphone'), Q('cam:0', 'cam', 'Back camera'), Q('speaker:1', 'speaker', 'Loudspeaker'), Q('show', 'show', 'Screen'), Q('hands', 'hands', 'touch')]); g.what = 'computer'; await g.pair(await code()); await g.go()
    print((await T(A.adb, 'install', '-r', APK, t=90)).strip()[-20:]); sh('pm', 'clear', P); sh('cmd statusbar collapse'); 'closed' in only and sh('pm', 'grant', P, 'android.permission.POST_NOTIFICATIONS'); sh('logcat', '-c'); sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1.5); sh("am start -a android.intent.action.VIEW -d '" + await code() + "'"); await T(tap, 'Pair'); n = await T(wait, 'ALLOW', 6); n and await T(tap, n); check('connected', await T(wait, 'Control', 10))
    b = await ev(lambda: next((r for r in (state.get('board') or {}).get('v', []) if r['from'][0] not in ('laptop', g.id)), None)); I = b['from'][0]; mine = [r for r in state['board']['v'] if r['from'][0] == I]; print('     phone gives:', ', '.join(r['name'] for r in mine)); port = lambda k, n=0: [I, [r for r in mine if r['kind'] == k][n]['from'][1]]; can = [c for c in row('g1', 'mic:1')['can'] if c['to'][0] == I]; print('     phone takes:', [c['text'] for c in can]); sp = next(c['to'] for c in can if c['kind'] == 'speaker'); check('microphone, cameras, sound, screen, glass', {'mic', 'cam', 'sound', 'screen', 'mouse'} <= {r['kind'] for r in mine})
    await T(tap, 'Connections'); await asyncio.sleep(1); await T(shot, 'plug-1'); check('its page shows the other device', await T(wait, 'Device 1', 4, False))
    if part('mic'):
        r = await plug(port('mic'), ['g1', 'speaker:1']); print('     ', r); await T(shot, 'plug-2-ask'); await T(tap, 'Allow'); n = await T(find, 'While using the app') or await T(find, 'WHILE USING THE APP'); await T(shot, 'plug-3-right')
        if n: await T(tap, n)
        check('phone microphone on another device', await ev(lambda: g.got.get('speaker:1', {}).get('n', 0) > 60), (row(*port('mic')), g.got.get('speaker:1', {}).get('n'))); n = g.got['speaker:1']['n']; await asyncio.sleep(2); n = g.got['speaker:1']['n'] - n; check(f'without gaps ({n} pieces in 2 s)', 180 < n < 220); r = await plug(port('mic'), ['laptop', 'vmic']); check('and at the same time microphone of the laptop', r[0] and await ev(lambda: 'knit_mic_' in subprocess.run(['pw-dump'], capture_output=True, text=True).stdout), r); check('Android shows it', 'types=0x' in sh(f'dumpsys activity services {P}') and 'is used by' in sh('dumpsys notification --noredact'))
        await un(port('mic'), ['laptop', 'vmic']); await un(port('mic'), ['g1', 'speaker:1']); check('unplugged', await ev(lambda: not g.got['speaker:1']['on']))
    if part('speaker'):
        r = await plug(['g1', 'mic:1'], sp); check('another microphone on the phone\'s loudspeaker', r[0] and await ev(lambda: 'mic:1' in g.lent), r); await asyncio.sleep(1.5); s = sh('dumpsys audio | grep -i "AudioPlaybackConfiguration" | grep started'); check('Android plays it', 'started' in s, s); await un(['g1', 'mic:1'], sp); r = await plug(['laptop', 'sound'], sp); check('what the laptop plays, too', r[0], r); await un(['laptop', 'sound'], sp)
    if part('cam'):
        r = await plug(port('cam'), ['laptop', 'vcam']); print('     ', r); await T(tap, 'Allow'); n = await T(find, 'While using the app') or await T(find, 'WHILE USING THE APP')
        if n: await T(tap, n)
        check('phone camera is a camera of the laptop', await ev(lambda: on(*port('cam'))), row(*port('cam'))); await asyncio.sleep(3); c = os.path.dirname(KEYS) + '/cam.mkv'; check('its pictures arrive', os.path.exists(c) and os.path.getsize(c) > 50000, os.path.exists(c) and os.path.getsize(c)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-1', '-i', c, '-frames:v', '1', A.OUT + '/plug-cam.png'], capture_output=True) if os.path.exists(c) else None
        if len([r for r in mine if r['kind'] == 'cam']) > 1:
            x = asyncio.ensure_future(g.ch('screen', of=I, port=port('cam', 1)[1])); await asyncio.sleep(1.5); await T(lambda: find('Allow') and tap('Allow')); v, a = await asyncio.wait_for(x, 20); f = [await asyncio.wait_for(v.get(), 12) for _ in range(8)] if a and a.get('ok') else []; check('the front lens at the same time, or a clear no', (len(f) == 8 and all(f) and on(*port('cam'))) or (a and 'once' in str(a.get('say'))), (a, len(f))); print('     second lens:', a, 'pictures' if len(f) == 8 else ''); v.close()
        await un(port('cam'), ['laptop', 'vcam'])
    if part('show'):
        r = await plug(['laptop', 'cam:test'], [I, 'show']); check('the laptop\'s camera on the phone\'s screen', r[0], r); await asyncio.sleep(4); await T(shot, 'plug-4-show'); A.back(); A.back() if not await T(find, 'Connections') else 0
        n = await T(find, 'Connections')
    if part('touch'):
        sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); r = await plug(port('mouse'), ['laptop', 'hands']); check('glass as mouse of the laptop', r[0], r); await asyncio.sleep(1); await T(shot, 'plug-5-touch'); z = os.path.getsize(KEYS) if os.path.exists(KEYS) else 0; sh('input swipe 300 1200 700 1500 400'); await asyncio.sleep(.6); check('the mouse of the laptop moves', os.path.exists(KEYS) and os.path.getsize(KEYS) > z); r = await plug(port('mouse'), ['g1', 'hands']); await ask('point', {'from': port('mouse'), 'to': 'g1'}); sh('input swipe 300 1200 700 1500 400'); check('or of another computer', await ev(lambda: any(o[0] in 'mp' for o in g.orders), 3), (r, g.orders[:5])); A.back(); check('closing the page unplugs it', await ev(lambda: not row(*port('mouse'))['now'], 4), row(*port('mouse')))
    if part('keys'):
        k = device('Test Keyboard', 1, KB); m = device('Test Mouse', 2, [272, 273, 274], (0, 1, 8)); f = lambda n: next((r for r in state['board']['v'] if r['from'][0] == I and r['name'] == n), None); check('a keyboard plugged into the phone appears', await ev(lambda: f('Test Keyboard')), k.poll() is not None and k.stderr.read()); check('and a mouse', await ev(lambda: f('Test Mouse'))); await asyncio.sleep(.6)
        if f('Test Keyboard'):
            sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); a = f('Test Keyboard')['from']; c = f('Test Mouse')['from']; g.orders.clear(); r = await plug(a, ['g1', 'hands']); q = await plug(c, ['g1', 'hands']); check('both go to another computer', r[0] and q[0], (r, q)); await asyncio.sleep(1.5); await T(shot, 'plug-6-keys'); await T(press, k, 1, (1, 30, 1), (1, 30, 0)); await T(press, m, 2, (2, 0, 40), (2, 1, 12)); await T(press, m, 2, (1, 272, 1)); await T(press, m, 2, (1, 272, 0)); await asyncio.sleep(1); print('     ', g.orders[:8]); check('A typed there', ['c', 30, True] in g.orders and ['c', 30, False] in g.orders); check('mouse moves there', any(o[0] == 'm' for o in g.orders)); check('mouse clicks there', ['b', 1, True] in g.orders and ['b', 1, False] in g.orders)
        k.stdin.close(); m.stdin.close(); await asyncio.sleep(.5); check('pulled out: gone from the list', await ev(lambda: not f('Test Keyboard') or f('Test Keyboard').get('away')))
    if part('page'):
        sh('am', 'start', '-n', P + '/.PlugActivity'); sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); await T(tap, 'Connections'); await asyncio.sleep(1); n = await T(tap, 'Back camera'); await asyncio.sleep(.6); await T(shot, 'plug-7-where')
    if part('sound'):
        sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); x = asyncio.ensure_future(plug(port('sound'), ['g1', 'speaker:1'])); await asyncio.sleep(2)
        for _ in range(3):
            n = None
            for w1 in ('While using the app', 'WHILE USING THE APP', 'START', 'Start now', 'Start', 'Next', 'Share screen'): n = n or await T(find, w1)
            if n: await T(tap, n); await asyncio.sleep(1)
        g.got.pop('speaker:1', None) if False else 0; check('what the phone plays, on another device', await ev(lambda: g.got.get('speaker:1', {}).get('n', 0) > 40 and g.got['speaker:1']['head'].get('ch') == 2), (row(*port('sound')), g.got.get('speaker:1', {}).get('head'))); await un(port('sound'), ['g1', 'speaker:1'])
    if part('closed'):
        sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); await plug(port('mic'), ['g1', 'speaker:1']); await asyncio.sleep(1)
        for w1 in ('Allow', 'While using the app', 'WHILE USING THE APP'):
            if (n := await T(find, w1)): await T(tap, n)
        check('microphone runs', await ev(lambda: g.got.get('speaker:1', {}).get('on'))); sh('cmd statusbar expand-notifications'); await asyncio.sleep(1.2); await T(shot, 'plug-8-note'); n = await T(find, 'Unplug') or await T(find, 'UNPLUG')
        if not n: await T(tap, 'Expand', 3) if await T(find, 'Expand') else None; n = await T(find, 'Unplug')
        n and await T(tap, n); check('"Unplug" in the notification ends it for good', n and await ev(lambda: not row(*port('mic'))['now'] and not g.got['speaker:1']['on']), (n, row(*port('mic')))); sh('cmd statusbar collapse'); sh('input keyevent 3'); await asyncio.sleep(1)
        g.got.clear(); x = asyncio.ensure_future(plug(port('mic'), ['g1', 'speaker:1'])); await asyncio.sleep(2); sh('cmd statusbar expand-notifications'); await asyncio.sleep(1); await T(shot, 'plug-9-asks'); n = await T(find, 'wants to use', None, False); check('app closed: a notification asks', n); n and await T(tap, n); await asyncio.sleep(1); n = await T(find, 'Allow'); n and await T(tap, n); check('a tap, and it runs', await ev(lambda: g.got.get('speaker:1', {}).get('n', 0) > 30), g.got.keys()); await un(port('mic'), ['g1', 'speaker:1'])
    if part('turned'):
        from knit import ports
        async def lend(m, p):
            f = await ports.Film(os.environ['KNIT_FAKE_CAMERA']).begin(); l = await g.open({'ch': 'wire', 'sid': m['sid']}); await l.send({'size': f.head['size'], 'turn': 90})
            async def ears():
                while (q := await l.get()): q[1] == ['idr'] and f.order(['idr'])
            asyncio.ensure_future(ears())
            while not l.shut and (x := await f.get()): l.put(x[1])
            f.close()
        g.lend = lend; sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); r = await plug(['g1', 'cam:0'], [I, 'show']); check('another phone\'s camera here', r[0], r); await asyncio.sleep(4); await T(shot, 'plug-10-turned'); A.back()
    if part('pad'):
        k = device('Test Pad', 3, [304, 305, 307, 308, 310, 311, 314, 315]); f = lambda: next((r for r in state['board']['v'] if r['from'][0] == I and r['name'] == 'Test Pad'), None); check('a controller appears', await ev(f)); print('     ', f()['kind'], [c['text'] for c in f()['can']]); sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1); k.stdin.close()
    c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c, c[:1800]); print(A.good, 'good', A.bad, 'bad')
def ansh(_): return None
try: asyncio.run(main())
finally: subprocess.run(['sh', '-c', f'{A.ADB} logcat -d -s Knit | tail -25'])

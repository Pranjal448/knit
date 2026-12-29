"""Without the laptop: the emulator's phone stands in, a tablet made of Python goes on with it. PART=a files, screen, sound; b two real apps on two emulators (ADB2)."""
import asyncio, json, os, subprocess, sys, hashlib, base64; os.environ['PART'] = os.environ.get('PART', 'a'); sys.argv = sys.argv[:1]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app10.py')).read().rsplit("asyncio.run(main())", 1)[0]; exec(compile(src, 'app10.py', 'exec'))
def hub(on):
    if on: return subprocess.Popen([sys.executable, '-c', 'import sys; from knit.hub import main; sys.exit(main())'], stdout=open(RUN + '/hub2.log', 'w'), stderr=subprocess.STDOUT)
    import re; m = re.search(r'pid=(\d+)', subprocess.run(['ss', '-ltnp', 'sport', '=', ':' + os.environ['KNIT_PORT']], capture_output=True, text=True).stdout); os.kill(int(m[1]), 15)
class Tab(Fake):
    """The same tablet, which now goes to the phone."""
    def take(self, m): self.all = {}; self.kin = None
    async def ears(self):
        while (f := await self.m.get()):
            x = f[1]
            if f[0]: continue
            if x.get('t') == 'kin': self.kin = x['v']
            if x.get('t') == 'all': self.all = x
            if x.get('t') == 'board': self.board = x['v']
            if x.get('t') == 'done': self.back[x['n']] = x
            if x.get('t') == 'ping': self.m.put({'t': 'pong', 'v': x['v']})
            if x.get('t') == 'do':
                self.does.append(x['act']); self.m.put({'t': 'done', 'n': x['n'], 'ok': True, 'say': '', **({'d': '/T/new'} if x['act'] == 'mkdir' else {})}); x['act'] == 'borrow' and asyncio.ensure_future(self.borrow(x['sid'])); x['act'] == 'take' and asyncio.ensure_future(self.took(x))
    kin = None; all = {}; board = []; n = 0
    async def took(self, x):
        l = await self.open({'ch': 'take', 'sid': x['sid']}); b = b''
        while (f := await l.get()):
            if f[0]: b += f[1]
            else: good = f[1].get('sha') == hashlib.sha256(b).hexdigest(); self.got[x['name']] = (good, len(b), x.get('folder')); await l.send({'ok': good, 'say': x['name']}); break
    async def ask(self, act, v=None, to='laptop', t=25): self.n += 1; n = self.n; self.m.put({'t': 'do', 'to': to, 'act': act, 'v': v, 'n': n}); return await eventually(lambda: self.back.get(n), t) or {'ok': False, 'say': 'no answer'}
    def ports(self): self.m.put({'t': 'state', 'v': {'battery': 50, 'ports': [{'id': 'show', 'kind': 'show', 'name': 'screen', 'main': True}, {'id': 'speaker:2', 'kind': 'speaker', 'name': 'Loudspeaker', 'main': True}]}})
def adb_kv(): return sh('run-as', P, 'cat', 'shared_prefs/knit.xml')
async def a():
    W = World(); await W.begin(); X = Tab(); X.back, X.got = {}, {}; await X.go(W); X.m.put({'t': 'kin', 'v': {'pin': base64.b64encode(bytes(32)).decode(), 'port': 47814, 'hosts': ['10.0.2.2'], 'away': ''}}); sh(START); check('helper', await eventually(lambda: W.reach() == 1))
    k = await eventually(lambda: X.kin and next((x for x in X.kin if x['id'] == W.i), None)); check('the laptop introduces them', k and len(k['key']) == 64 and k['pin'] and k['hosts'], k); await eventually(lambda: 'tab1' in adb_kv()); check('the phone keeps it', 'tab1' in adb_kv()); sh('am start -n ' + P + '/.MainActivity'); await T(tap, 'Settings'); await T(tap, 'When I am not near it'); await asyncio.sleep(.4); await T(tap, 'Tablet'); back(); await eventually(lambda: W.reach() == 2, 5)
    sh('rm -rf /sdcard/Download/box; mkdir -p /sdcard/Download/box/deep; echo hallo > /sdcard/Download/box/one.txt; head -c 3000000 /dev/urandom > /sdcard/Download/box/deep/two.bin; appops set ' + P + ' MANAGE_EXTERNAL_STORAGE allow'); await T(tap, 'Settings'); await T(tap, 'Shared folders'); await T(tap, 'Whole storage'); back(); A.adb('forward', 'tcp:47814', 'tcp:47814'); t = time.monotonic(); hub(False); await asyncio.sleep(.5); X.m.close(); X.port, X.pin, X.key = 47814, trust.b64(base64.b64decode(k['pin'])), k['key']
    async def join():
        for _ in range(60):
            try:
                m = await X.open({'ch': 'main'}); r = await m.get()
                if r and r[1].get('ok'): return m
            except (OSError, asyncio.IncompleteReadError): pass
            await asyncio.sleep(.25)
    X.m = await join(); check(f'the phone stands in after {time.monotonic() - t:.1f} s', X.m); asyncio.ensure_future(X.ears()); X.ports()
    good = X.key; X.key = 'f' * 64; r = await (await X.open({'ch': 'main'})).get(); check('a wrong key is refused', r and not r[1].get('ok'), r); X.key = good
    d = lambda i: next((x for x in X.all.get('devices', []) if x['id'] == i), {}); check('both are there, the laptop is not', await eventually(lambda: d(W.i).get('on') and d('tab1').get('on') and d('laptop').get('on') is False, 12), X.all); await T(shot, 't1'); check('the phone says it', await T(find, 'is not there', None, False))
    r = await X.ask('ls', {'path': ''}, W.i); check('its folders', r['ok'] and r['d'], r); root = r['d'][0]['path']; r = await X.ask('ls', {'path': root + '/Download'}, W.i); check('what is in them', r['ok'] and any(x['name'] == 'box' for x in r['d']), str(r)[:300])
    l = await X.open({'ch': 'get', 'of': W.i, 'path': root + '/Download/box/deep/two.bin'}); h = (await l.get())[1]; b = b''
    while (f := await l.get()) and f[0]: b += f[1]
    check('a file from the phone', len(b) == 3000000 and f[1].get('sha') == hashlib.sha256(b).hexdigest(), (h, len(b), f)); l.close()
    c = os.urandom(5_000_000); l = await X.open({'ch': 'file', 'to': W.i, 'name': 'from-tablet.bin', 'size': len(c), 'folder': root + '/Download/box'}); g = await l.get(); [await l.send(c[i:i + 200000]) for i in range(0, len(c), 200000)]; await l.send({'end': 1, 'sha': hashlib.sha256(c).hexdigest()}); r = await asyncio.wait_for(l.get(), 20); check('a file to the phone', r and r[1]['ok'] and hashlib.sha256(c).hexdigest() in sh('sha256sum /sdcard/Download/box/from-tablet.bin'), (g, r))
    r = await X.ask('copy', {'from': W.i, 'to': 'tab1', 'folder': '/T', 'items': [{'path': root + '/Download/box', 'name': 'box', 'dir': True}]}); await eventually(lambda: len(X.got) == 3, 15); check('a whole folder to the tablet', r['ok'] and len(X.got) == 3 and all(x[0] for x in X.got.values()) and X.got['two.bin'][1] == 3000000, (r, X.got, X.all.get('jobs')))
    r = await X.ask('clip', 'From the tablet'); check('orders for the laptop are refused kindly', not r['ok'] and 'laptop' in r['say'], r); r = await X.ask('clip', 'From the tablet', W.i); check('the clipboard of the phone', r['ok'], r)
    asyncio.ensure_future(X.view(W.i)); ok = await eventually(lambda: X.pics > 0, 10); r = await X.ask('plug', {'from': [W.i, 'sound'], 'to': ['tab1', 'main'], 'brief': True}); X.l2.put(['g', 'home']); await asyncio.sleep(.8); check('its screen without a tap', ok and 'auncher' in focus(), (X.pics, getattr(X, 'ans', None), focus())); check('and its sound', await eventually(lambda: X.sound > 50000, 5), (r, X.sound)); X.l2.close(); await X.ask('unplug', 'brief:' + W.i); await asyncio.sleep(1); check('all quiet after that', not X.all['live'], X.all['live'])
    p = hub(True); sh('am start -n ' + P + '/.MainActivity'); t = time.monotonic(); W2 = World()
    for _ in range(20):
        await asyncio.sleep(.3)
        try: await W2.begin(False); break
        except OSError: pass
    W2.i = W2.i or (await eventually(W2.phone, 25) or {}).get('id'); check(f'the laptop takes over again ({time.monotonic() - t:.0f} s)', W2.i == W.i); await asyncio.sleep(.5); check('the door of the phone is shut', '47814' not in sh('ss -ltn')); p.terminate()
def one(): os.environ['ANDROID_SERIAL'] = 'emulator-5554'
def two(): os.environ['ANDROID_SERIAL'] = 'emulator-5556'
async def b():
    """Two real apps: a tablet sees and touches the phone, with the laptop off."""
    two(); sh('settings put global device_name Tablet; wm size 1600x1000; wm density 200; settings put secure immersive_mode_confirmations confirmed; settings put system accelerometer_rotation 0; input keyevent 224; wm dismiss-keyguard'); P + '\n' in sh('pm list packages ' + P) and sh('am force-stop ' + P); A.adb('install', '-r', APK, t=90)
    one(); W = World(); await W.begin(); sh(START); await eventually(lambda: W.reach() == 1); two(); sh('pm', 'clear', P); sh('pm', 'grant', P, 'android.permission.POST_NOTIFICATIONS'); W.w.put({'t': 'invite'}); W.state.pop('invite', None); u = (await eventually(lambda: W.state.get('invite')))['v']; sh('am', 'start', '-a', 'android.intent.action.VIEW', '-d', "'" + u + "'", P); await T(wait, 'Pair', 8); await asyncio.sleep(.5); await T(tap, 'Pair')
    t2 = await eventually(lambda: next((d for d in W.state['all']['devices'] if d['on'] and d['name'] == 'Tablet'), None), 25); check('both paired', t2 and t2['what'] == 'tablet', W.state['all']['devices']); await eventually(lambda: W.i in adb_kv() and 'pin' in adb_kv()); one(); await T(tap, 'Settings'); await T(tap, 'When I am not near it'); await asyncio.sleep(.4); await T(tap, 'Tablet'); back(); first = W.i < t2['id']; one() if first else two(); A.adb('forward', 'tcp:47814', 'tcp:47814'); print('    stands in:', 'phone' if first else 'tablet')
    hub(False); t = time.monotonic(); two(); ok = await eventually(lambda: (lambda n: find('is not there', n, False) and find('Control', n))(tree()), 30); check(f'they find each other ({time.monotonic() - t:.0f} s)', ok); await T(shot, 'b1'); await T(tap, 'Control'); await asyncio.sleep(3); await T(shot, 'b2'); check('the tablet shows the phone', 'ViewActivity' in focus(), focus())
    one(); sh('am start -n ' + P + '/.MainActivity'); await T(wait, 'Settings'); q = await T(find, 'Settings'); w, h = [int(x) for x in re.findall(r'\d+', sh('wm size'))[-2:]]; x, y = (q['b'][0] + q['b'][2]) / 2 / w, (q['b'][1] + q['b'][3]) / 2 / h; two(); wide = 1000 * w / h; sh(f'input tap {int((1600 - wide) / 2 + x * wide)} {int(y * 1000)}'); await asyncio.sleep(1.2); one(); check('a tap on the tablet works on the phone', await T(find, 'When I am not near it'), focus()); back(); two(); back()
async def c():
    """Over the internet, to the phone itself, with the laptop off."""
    W = World(); await W.begin(); X = Tab(); X.back, X.got = {}, {}; await X.go(W); X.m.put({'t': 'kin', 'v': {'pin': base64.b64encode(bytes(32)).decode(), 'port': 47814, 'hosts': [], 'away': ''}}); await eventually(lambda: 'tab1' in adb_kv()); await T(tap, 'Settings'); [sh('input swipe 500 1800 500 300 200') for _ in range(4)]; await T(tap, 'Without the laptop, also over the internet'); k = await eventually(lambda: next((x for x in X.kin or [] if x['away']), None), 25); check('the phone has a name of its own', k, X.kin); hub(False); X.m.close(); A.adb('forward', '--remove-all')
    await eventually(lambda: '47814' in sh('ss -ltn'), 15); e = {x: y for x, y in os.environ.items() if x != 'RUST_LOG'}; d = subprocess.Popen([os.path.expanduser('~/knit/linux/knit/pipe/dumbpipe'), 'connect-tcp', '--addr', '127.0.0.1:47931', k['away']], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); X.port, X.pin, X.key = 47931, trust.b64(base64.b64decode(k['pin'])), k['key']; t = time.monotonic(); r = None
    while time.monotonic() - t < 40 and not r:
        try: X.m = await X.open({'ch': 'main'}); r = await asyncio.wait_for(X.m.get(), 10)
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError): r = None; await asyncio.sleep(.5)
    check(f'reached over the internet after {time.monotonic() - t:.1f} s', r and r[1].get('ok'), r); asyncio.ensure_future(X.ears()); X.ports(); await eventually(lambda: any(x['id'] == W.i and x['on'] for x in X.all.get('devices', [])), 12); r = await X.ask('clip', 'far', W.i); check('orders go there and back', r['ok'], r); d.terminate()
asyncio.run(main())

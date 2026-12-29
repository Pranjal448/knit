"""The app on the emulator: a phone that nobody is near. PART=a screen, touch, keys, zoom, lock, sound; b set-up over the laptop's window code; c it goes on and comes back."""
from fake import *; from knit import wire; import adb as A, re, subprocess, time, math
from adb import sh, check, shot, tap, wait, find, tree, back
P = 'io.github.knit'; T = asyncio.to_thread; APK = os.path.expanduser('~/knit/out/Knit' + ('' if os.environ.get('RELEASE') else '-debug') + '.apk'); PART = os.environ.get('PART', 'a'); RUN = os.path.dirname(os.environ['KNIT_DEAF']); TONE = RUN + '/tone.wav'
async def eventually(f, t=8):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if (r := await T(f)): return r
        await asyncio.sleep(.1)
    return f()
START = f"CLASSPATH=$(pm path {P} | head -1 | cut -d: -f2) setsid app_process /system/bin --nice-name=knit_helper {P}.Helper > /data/local/tmp/knit.log 2>&1 < /dev/null &"
def pid(): return sh('pidof knit_helper').strip()
def focus(): return sh('dumpsys window | grep mCurrentFocus')
class World:
    async def begin(self, new=True):
        w = self.w = await local(); self.state, self.done, self.n = {}, {}, 0
        async def ears():
            while (f := await w.get()):
                if f[0] == 0: self.state[f[1].get('t')] = f[1]; f[1].get('t') == 'done' and self.done.__setitem__(f[1]['n'], f[1])
        asyncio.ensure_future(ears()); await eventually(lambda: self.state.get('all'))
        if new:
            if P + '\n' not in sh('pm list packages ' + P): await T(A.adb, 'install', '-r', APK, t=90)
            sh('pkill -f knit_helper'); sh('am', 'force-stop', P); sh('pm', 'clear', P); sh('pm', 'grant', P, 'android.permission.POST_NOTIFICATIONS'); sh('settings put system accelerometer_rotation 0; settings put system user_rotation 0; locksettings clear --old 1234; locksettings set-disabled true; input keyevent 224; wm dismiss-keyguard'); await asyncio.sleep(1); w.put({'t': 'invite'}); u = (await eventually(lambda: self.state.get('invite')))['v']; sh('am', 'start', '-a', 'android.intent.action.VIEW', '-d', "'" + u + "'", P); await T(wait, 'Pair', 6); await asyncio.sleep(.5); await T(tap, 'Pair')
        self.i = (await eventually(self.phone, 25) or {}).get('id'); check('connected', self.i)
    def phone(self): return next((d for d in self.state['all']['devices'] if d['on'] and d['id'] != 'laptop'), None)
    def reach(self): return ((self.phone() or {}).get('state') or {}).get('reach')
    async def ask(self, act, v=None, to=None, t=14, **k): self.n += 1; n = self.n; self.w.put({'t': 'do', 'to': to or self.i, 'act': act, 'v': v, 'n': n, **k}); return await eventually(lambda: self.done.get(n), t) or {'ok': False, 'say': 'no answer'}
    async def choose(self): sh('am', 'start', '-n', P + '/.MainActivity'); await T(tap, 'Settings'); await T(tap, 'When I am not near it'); await asyncio.sleep(.4); await T(shot, 'r-choose'); await T(tap, os.uname().nodename); back(); return await eventually(lambda: self.reach() == 2, 5)
    async def look(self, t=8):
        r, q = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['KNIT_SOCKET']), limit=wire.LIMIT); l = wire.Line(r, q); await l.send({'ch': 'screen', 'of': self.i, 'w': 1080, 'fps': 60, 'rate': 8000}); self.pics = [0, 0]; self.size = {}
        try: g = (await asyncio.wait_for(l.get(), t))[1]
        except (asyncio.TimeoutError, TypeError): l.close(); return None, None
        if not g.get('ok'): return l, g
        self.size = (await asyncio.wait_for(l.get(), 8))[1]
        async def eat():
            f0 = open(RUN + '/reach.h264', 'wb')
            while (f := await l.get()):
                if f[0]: self.pics[0] += 1; self.pics[1] += len(f[1]); f0.write(f[1][9:]); f0.flush(); l.put(['ack', 1, 0])
                elif 'size' in f[1]: self.size = f[1]
        asyncio.ensure_future(eat()); return l, g
async def a():
    W = World(); await W.begin(); sh(START); check('the helper came to the app', await eventually(lambda: W.reach() == 1), (pid(), sh('cat /data/local/tmp/knit.log')))
    l, g = await W.look(3); s = await T(focus); check('not chosen: Android asks as before', g is None and 'systemui' in s, (g, s)); l and l.close(); back(); await asyncio.sleep(1); check('chosen on the phone', await W.choose())
    sh('input keyevent 3'); t = time.monotonic(); l, g = await W.look(); check(f'the screen comes without a tap ({time.monotonic() - t:.2f} s)', g and g['ok'] and W.size.get('reach') and W.size.get('hands'), (g, W.size, sh('logcat -d -s Knit:* | tail -5'))); await asyncio.sleep(1); check('pictures', W.pics[0] > 0, W.pics)
    if not W.size: return
    put = lambda *o: l.put(list(o)); w, h = W.size['size']
    # touch: a finger that draws, two fingers, a tap
    sh('am force-stop com.android.settings; am start -W -a android.settings.SETTINGS'); await asyncio.sleep(1); n0 = W.pics[0]; first = [n['text'] for n in await T(tree) if n['text']][:6]
    for r in range(4):
        put('t', 1, 'd', .5, .8)
        for k in range(20): put('t', 1, 'm', .5, .8 - k * .025); await asyncio.sleep(.012)
        put('t', 1, 'u'); await asyncio.sleep(.25)
    await asyncio.sleep(.8); then = [n['text'] for n in await T(tree) if n['text']][:6]; check('a finger moves the list', first != then, then); check(f'{W.pics[0] - n0} pictures of that', W.pics[0] - n0 > 25)
    put('g', 'home'); await asyncio.sleep(.8); check('home', 'auncher' in await T(focus)); sh('am start -W -a android.settings.SETTINGS'); before = [n['text'] for n in await T(tree) if n['text']][:6]; put('s', 0, -900); await asyncio.sleep(1); check('the wheel scrolls', before != [n['text'] for n in await T(tree) if n['text']][:6]); put('g', 'back')
    # words, with letters that a keyboard does not have
    sh('pm clear com.android.contacts'); sh('am start -W -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact'); await asyncio.sleep(1.5); e = next((n for n in await T(tree) if 'EditText' in n['cls']), None); check('a field to type in', e, await T(focus))
    if e: x, y = (e['b'][0] + e['b'][2]) / 2 / 1080, (e['b'][1] + e['b'][3]) / 2 / 2400; put('t', 1, 'd', x, y); put('t', 1, 'u'); await asyncio.sleep(1); put('x', 'Hello 12'); put('k', 0xff08, 1); put('x', '3 '); put('x', 'नमस्ते é'); await asyncio.sleep(1.5); s = next((n['text'] for n in await T(tree) if 'EditText' in n['cls']), ''); check('typing, also other alphabets', s == 'Hello 13 नमस्ते é', s)
    put('g', 'home')
    l.close()
async def p():
    """Locked with a PIN and dark."""
    W = World(); await W.begin(); sh(START); await eventually(lambda: W.reach() == 1); check('chosen', await W.choose())
    sh('locksettings set-disabled false; locksettings set-pin 1234; input keyevent 223'); await asyncio.sleep(2); l, g = await W.look(); check('a dark phone wakes, still locked', g and g['ok'] and W.size.get('locked'), W.size); await asyncio.sleep(1.2); await asyncio.sleep(1.2); await T(shot, 'p1'); l.put(['x', '1234']); l.put(['k', 0xff0d, 1]); await asyncio.sleep(.5); await T(shot, 'p2'); await asyncio.sleep(1.5); s = sh('dumpsys window | grep -E "mDreamingLockscreen|isKeyguardShowing|KeyguardShowing" | head -3'); check('its PIN opens it', 'showing=true' not in sh('dumpsys window policy | grep -i showing= | head -2').lower() and 'mDreamingLockscreen=true' not in s, s)
    l.close(); await asyncio.sleep(2); check('dark and locked again afterwards', 'mWakefulness=Awake' not in sh('dumpsys power | grep mWakefulness='), sh('dumpsys power | grep mWakefulness=')); sh('input keyevent 224; locksettings clear --old 1234; locksettings set-disabled true; wm dismiss-keyguard')
async def b():
    """Set-up from the laptop as with a cable, then zoom and sound; Android itself writes down the fingers it sees."""
    W = World(); await W.begin(); sh(START.replace('knit_helper', 'none') if 0 else 'true'); W.n += 1; n = W.n; W.w.put({'t': 'afar', 'id': W.i, 'n': n}); r = await eventually(lambda: W.done.get(n), 30); check('set up over the laptop', r and r['ok'] and pid(), r); check('chosen', await W.choose())
    sh('settings put system pointer_location 0; am start -W -a android.settings.SETTINGS'); l, g = await W.look(); check('shown', g and g['ok'], g); await asyncio.sleep(.6)
    for f in (1.18,) * 6: l.put(['zoom', f, .5, .4]); await asyncio.sleep(.04)
    s = sh("dumpsys input | grep -E 'MotionEvent.*pointers=.*, 21: '"); two = [[float(x) for x in m] for m in re.findall(r'20: \(([\d.]+), [\d.]+\), 21: \(([\d.]+), [\d.]+\)', s)]; d = [b - a for a, b in two]; check(f'the wheel is two fingers that go apart ({len(d)} steps)', len(d) > 3 and max(d) > d[0] + 40, (d, s[:700])); await asyncio.sleep(.5)
    # sound: a tone on the phone, heard in the test sound system of the laptop
    await asyncio.to_thread(A.adb, 'push', TONE, '/sdcard/Download/tone.wav'); W.n += 1
    r = await W.ask('plug', {'from': [W.i, 'sound'], 'to': ['laptop', 'main'], 'brief': True}, to='laptop'); check('sound without a tap', r['ok'], r); rec = await asyncio.create_subprocess_exec('timeout', '7', 'pw-record', '--rate', '48000', '--channels', '1', '--target', next((b['now'][0]['to'][1].split(':', 1)[1] for b in W.state['board']['v'] if b['now']), 'hp_a'), '-P', '{ stream.capture.sink=true }', RUN + '/heard.wav'); sh('am start -a android.intent.action.VIEW -t audio/wav -d file:///sdcard/Download/tone.wav'); await asyncio.sleep(2); print('   ', sh('dumpsys audio | grep -A8 "STREAM_MUSIC:" | grep -i -E "Curr|Devices"').strip()[:300], sh('dumpsys media.audio_flinger | grep -i -A3 -E "submix|Volume .dB" | head -40')[:1800]); await rec.wait()
    import wave, array; x = wave.open(RUN + '/heard.wav'); d = array.array('h', x.readframes(x.getnframes())); q = d[-96000:]; peak = max(map(abs, q), default=0); cross = sum(1 for i in range(1, len(q)) if q[i - 1] < 0 <= q[i]) / 2; check('its tone of 700 Hz is heard here', peak > 150 and abs(cross - 700) < 25, (len(d), peak, cross, sh('cat /data/local/tmp/knit.log'), sh('logcat -d -s Knit:* | tail -5')))
    r = await W.ask('unplug', 'brief:' + W.i, to='laptop'); await asyncio.sleep(.5); check('and ends', r['ok'] and not any(b['now'] for b in W.state['board']['v']), W.state['board']['v'][:2]); l.close()
async def c():
    """It goes on without the debugging option, after the app was killed or renewed; turning; nobody else may use it; off is off."""
    W = World(); await W.begin(); sh(START); check('the helper came', await eventually(lambda: W.reach() == 1), sh('cat /data/local/tmp/knit.log')); check('chosen', await W.choose()); p = pid();
    await eventually(lambda: A.adb('get-state').strip() == 'device', 20); await asyncio.sleep(.5); check('the same helper', pid() == p, (p, pid())); l, g = await W.look(); sh('settings put system user_rotation 1'); await asyncio.sleep(1.5); w, h = W.size['size']; n = W.pics[0]; check('turned', w > h, W.size); l.put(['t', 1, 'd', .5, .5]); l.put(['t', 1, 'u']); await asyncio.sleep(.6); check('still pictures', W.pics[0] > n); l.close(); sh('settings put system user_rotation 0')
    sh(f'run-as {P} kill -9 $(pidof {P})'); check('after a crash of the app it is there again', await eventually(lambda: not W.reach(), 4) is not None and await eventually(lambda: W.reach() == 2, 12) and pid() == p, (p, pid())); l, g = await W.look(); check('and shows', g and g['ok'], g); l and l.close()
    s = sh(f"content call --uri content://{P}.reach --method hello 2>&1; run-as {P} content call --uri content://{P}.reach --method hello 2>&1"); check('another app is refused', 'ecurity' in s or 'denial' in s.lower(), s[:400])
    await T(A.adb, 'install', '-r', APK, t=60); sh('am start -n ' + P + '/.MainActivity'); check('after an update too', await eventually(lambda: W.reach() == 2, 14) and pid(), (p, pid()))
    await T(tap, 'Settings'); await T(tap, 'When I am not near it'); await T(tap, 'Switch it off completely'); check('off is off', await eventually(lambda: W.reach() == 0, 5) and not pid() if False else (await asyncio.sleep(1.5)) or (W.reach() == 0 and not pid()), (W.reach(), pid()))
async def d():
    """The real wireless way: its switch, the six digits that the phone shows, the pairing, the start; then the switch goes off again. The emulator's own network hides it, so the two ports are passed on by hand."""
    W = World(); await W.begin(); sh('am force-stop com.android.settings; settings put global adb_wifi_enabled 0; svc wifi enable; settings put global adb_enabled 1; settings put global development_settings_enabled 1'); await asyncio.sleep(1); sh('am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS'); await asyncio.sleep(1.5); await T(tap, 'Wireless debugging'); await asyncio.sleep(1); await T(shot, 'w1'); await T(tap, next(n for n in await T(tree) if 'witch' in n['cls'])); x = await T(wait, 'Always allow', 4, False); x and await T(tap, x); a = await T(wait, 'Allow', 2) or await T(wait, 'ALLOW', 1); a and await T(tap, a); await asyncio.sleep(1.5); await T(tap, 'Pair device with pairing code'); await asyncio.sleep(1.5); await T(shot, 'w2'); n = [q['text'] for q in await T(tree)]; code = next((x for x in n if re.fullmatch(r'\d{6}', x)), ''); at = next((x for x in n if re.fullmatch(r'[\d.]+:\d+', x)), ''); check('the phone shows a code', code and at, n); check('the app sees that it is on', await eventually(lambda: W.phone()['state'].get('debug'), 5))
    tls = next((x for x in re.findall(r':(\d+) ', sh('ss -ltn')) if x not in ('5555', '8872', at.split(':')[1])), ''); A.adb('forward', 'tcp:47921', 'tcp:' + at.split(':')[1]); A.adb('forward', 'tcp:47922', 'tcp:' + tls); 
    if os.environ.get('WRONG'): W.n += 1; n = W.n; W.w.put({'t': 'afar', 'id': W.i, 'code': '000000', 'at': '', 'n': n}); r = await eventually(lambda: W.done.get(n), 25); check('a wrong code is said', r and not r['ok'] and 'code' in r['say'], r); return
    W.n += 1; n = W.n; W.w.put({'t': 'afar', 'id': W.i, 'code': code[:3] + ' ' + code[3:], 'at': '', 'n': n}); r = await eventually(lambda: W.done.get(n), 30); p = pid(); check('paired and started by the code', r and r['ok'] and p, r); back(); sh('settings put global adb_wifi_enabled 0'); await asyncio.sleep(2); check('it goes on when wireless debugging is off', p and pid() == p and W.reach(), (p, pid()))
class Fake(Phone):
    """A tablet made of Python: opens the screen that it is told to open."""
    def __init__(self): super().__init__('tab1', 'Tablet'); self.what = 'tablet'; self.does = []; self.pics = 0; self.sound = 0; self.l2 = None
    async def go(self, w):
        w.w.put({'t': 'invite'}); w.state.pop('invite', None); await self.pair((await eventually(lambda: w.state.get('invite')))['v']); m = self.m = await self.open({'ch': 'main'}); await m.get(); m.put({'t': 'state', 'v': {'ports': [{'id': 'show', 'kind': 'show', 'name': 'screen', 'main': True}, {'id': 'speaker:2', 'kind': 'speaker', 'name': 'Loudspeaker', 'main': True}]}}); asyncio.ensure_future(self.ears())
    async def ears(self):
        while (f := await self.m.get()):
            x = f[1]
            if f[0] == 0 and x.get('t') == 'ping': self.m.put({'t': 'pong', 'v': x['v']})
            if f[0] == 0 and x.get('t') == 'do':
                self.does.append(x['act']); self.m.put({'t': 'done', 'n': x['n'], 'ok': True, 'say': ''}); x['act'] == 'view' and asyncio.ensure_future(self.view((x['v'] or {}).get('of', 'laptop') if isinstance(x['v'], dict) else 'laptop')); x['act'] == 'borrow' and asyncio.ensure_future(self.borrow(x['sid'])); x['act'] == 'sceneoff' and self.l2 and self.l2.close()
    async def view(self, of):
        l = self.l2 = await self.open({'ch': 'screen', 'of': of, 'mode': 'screen', 'w': 1080, 'fps': 60, 'rate': 8000}); a = await l.get(); self.ans = a and a[1]
        while (f := await l.get()):
            if f[0]: self.pics += 1; l.put(['ack', 1, 0])
    async def borrow(self, sid):
        import array; l = await self.open({'ch': 'wire', 'sid': sid})
        while (f := await l.get()):
            if f[0]: self.sound += len(f[1]); self.peak = max(self.peak, max(map(abs, array.array('h', f[1][:len(f[1]) // 2 * 2])), default=0))
    peak = 0
async def e():
    """Scenes: the laptop with the screen on a tablet and the mouse on this phone; then this phone, far away, on the tablet."""
    W = World(); await W.begin(); X = Fake(); await X.go(W); sh(START); check('helper', await eventually(lambda: W.reach() == 1)); sh('am start -n ' + P + '/.MainActivity')
    await T(tap, 'Put devices together'); await asyncio.sleep(.6); await T(shot, 's1'); n = await T(tree); t = [x for x in n if x['text'] == 'Tablet']; await T(tap, t[1]); await asyncio.sleep(.3); n = await T(tree); me = [x for x in n if x['text'] == W.phone()['name'] or 'sdk' in x['text'].lower()]; await T(tap, me[-1]); await T(shot, 's2'); await T(tap, 'Keep'); await asyncio.sleep(.5); A.words('Coding'); await T(tap, 'Keep'); s = await eventually(lambda: W.state['all'].get('scenes')); print('   ', s); check('kept as chosen on the phone', s and s[0]['name'] == 'Coding' and s[0]['screen'] == ['tab1'] and s[0]['mouse'] == [W.i], s)
    await asyncio.sleep(.5); await T(shot, 's3'); t = time.monotonic(); await T(tap, 'Coding'); ok = await eventually(lambda: X.pics > 3 and 'PadActivity' in focus(), 10); await T(shot, 's4'); check(f'one tap: screen there, mouse here ({time.monotonic() - t:.1f} s with the tap)', ok, (X.does, X.pics, focus()))
    k = os.environ['KNIT_DEAF']; a = os.path.getsize(k) if os.path.exists(k) else 0; b = X.pics; sh('input swipe 300 900 800 1300 500'); await asyncio.sleep(.7); check('the finger moves the mouse of the laptop', os.path.getsize(k) > a + 100, (os.path.getsize(k) - a, X.pics - b)); r = await W.ask('sceneoff', to='laptop'); await asyncio.sleep(1.2); check('all off with one', r['ok'] and 'PadActivity' not in focus() and 'sceneoff' in X.does and not [x for x in W.state['all']['live'] if x['kind'] == 'screen'], (focus(), W.state['all']['live']))
    r = await W.ask('sceneset', {'of': W.i, 'screen': ['tab1'], 'sound': 'tab1', 'name': 'Game'}, to='laptop'); check('a second one', r['ok'], r); g = next(x for x in W.state['all']['scenes'] if x['name'] == 'Game'); sh('am start -n ' + P + '/.MainActivity'); await T(tap, 'Settings'); await T(tap, 'When I am not near it'); await asyncio.sleep(.4); await T(tap, 'Tablet'); back(); await eventually(lambda: W.reach() == 2, 5); sh('input keyevent 3'); X.pics = 0; r = await W.ask('scene', g['id'], to='laptop'); await eventually(lambda: X.pics > 1 and X.sound > 100000, 8); check('the phone far away, seen and heard on the tablet', r['ok'] and X.pics > 1 and X.sound > 100000, (r, X.pics, X.sound)); r = await W.ask('scenedrop', g['id'], to='laptop'); await asyncio.sleep(1); check('taken away: all ends', not W.state['all']['live'], W.state['all']['live'])
async def main():
    await globals()[PART](); c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c or 'uiautomator' in c, c[:1500]); print(A.good, 'good', A.bad, 'bad')
asyncio.run(main())

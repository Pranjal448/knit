"""The real app on the emulator, paired by app1.py (run with KEEP=1). Part 3: this phone shown and touched, microphone, camera, sound"""
import asyncio, os, sys, time, subprocess, hashlib, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *; import adb as A
from adb import sh, check, shot, tap, wait, find, tree, back
P = 'io.github.knit'; T = asyncio.to_thread
async def begin():
    w = await local(); a = {'all': [], 'last': None, 'n': 100}
    async def ears():
        while (x := await w.get()):
            a['all'].append(x[1])
            if x[1].get('t') == 'all': a['last'] = x[1]
    asyncio.ensure_future(ears()); sh('am', 'force-stop', P); sh('logcat', '-c'); sh('am', 'start', '-n', P + '/.MainActivity'); await T(wait, 'Control', 10); a['i'] = next(d['id'] for d in a['last']['devices'] if d['id'] != 'laptop')
    async def ask(act, v=None, t=14, **k):
        a['n'] += 1; n = a['n']; w.put({'t': 'do', 'to': a['i'], 'act': act, 'v': v, 'n': n, **k}); end = time.time() + t
        while time.time() < end:
            for x in a['all']:
                if x.get('t') == 'done' and x.get('n') == n: return x['ok'], x['say']
            await asyncio.sleep(.1)
    return w, a, ask
def finish(): c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c, c[:1500]); print(A.good, 'good', A.bad, 'bad')
async def main():
    w, a, ask = await begin(); H = P + '/' + P + '.Hands'; sh('settings delete secure enabled_accessibility_services'); await asyncio.sleep(.5); sh('settings put secure enabled_accessibility_services ' + H); sh('settings put secure accessibility_enabled 1'); sh('settings put system accelerometer_rotation 0; settings put system user_rotation 0'); await asyncio.sleep(3); sh('input keyevent 3')
    async def look(yes=True):
        r, w_ = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['KNIT_SOCKET']), limit=wire.LIMIT); l = wire.Line(r, w_); await l.send({'ch': 'screen', 'of': a['i'], 'w': 1080, 'fps': 60, 'rate': 8000}); await asyncio.sleep(1.5); await T(shot, 'c1-ask'); await T(tap, 'START' if yes else 'CANCEL'); return l, (await asyncio.wait_for(l.get(), 10))[1]
    l, g = await look(False); check('refused on the phone', not g['ok'] and 'not allowed' in g['say'], g); l.close(); l, g = await look(); check('allowed', g['ok'], g); s = (await asyncio.wait_for(l.get(), 10))[1]; print('   ', s); check('may be touched', s.get('hands'), s); raw = open('/run/media/pranjal/hdd/claude-night/knit/cast.h264', 'wb'); n = [0, 0, 0]
    async def eat():
        while (f := await l.get()):
            if f[0]: n[0] += 1; n[1] += len(f[1]); n[2] += f[1][0]; raw.write(f[1][9:])
            else: print('   ', f[1])
    t = asyncio.ensure_future(eat()); await asyncio.sleep(1); W, H_ = s['size']; m = [0]
    def put(*o): l.put(list(o))
    async def drag(x0, y0, x1, y1, t=.35):
        put('t', 0, 'd', x0, y0); k = int(t * 60)
        for i in range(1, k + 1): put('t', 0, 'm', x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k); await asyncio.sleep(1 / 60)
        put('t', 0, 'u')
    sh('am force-stop com.android.settings; am start -a android.settings.SETTINGS'); await asyncio.sleep(1.5); q = {x['text'] for x in tree()}; b = n[0]; await drag(.5, .8, .5, .25); await asyncio.sleep(1); z = {x['text'] for x in tree()}; await T(shot, 'c2-list'); check(f'a finger scrolls ({n[0] - b} pictures)', len(q - z) > 2 and len(z - q) > 2, (q, z)); q = z; put('s', 0, -40); await asyncio.sleep(1); z = {x['text'] for x in tree()}; check('the wheel too', len(z - q) > 0, z); put('g', 'home'); await asyncio.sleep(.6); check('the button for home', await T(find, 'Gallery'))
    sh('pm clear com.android.contacts; am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact'); await asyncio.sleep(2.5); f = await T(find, 'First name'); 
    if not f: f = next((x for x in tree() if 'EditText' in x['cls']), None)
    x, y = (f['b'][0] + f['b'][2]) / 2 / 1080, (f['b'][1] + f['b'][3]) / 2 / 2340 if f else 0; put('t', 0, 'd', x, y); await asyncio.sleep(.05); put('t', 0, 'u'); await asyncio.sleep(1.2); put('x', 'Zoë नमस्ते'); put('k', 0xff08, 1); await asyncio.sleep(.8); await T(shot, 'c3-typed'); q = [x['text'] for x in tree()]; check('typed on the phone from the laptop', 'Zoë नमस्त' in q, q[:14]); put('g', 'back'); put('g', 'home'); await asyncio.sleep(.5); await T(shot, 'c4'); [await T(tap, z, 1) for z in ('Discard',) if await T(find, z)]; put('g', 'home')
    # turn the phone
    b = n[2]; sh('am start -n ' + P + '/.MainActivity'); sh('settings put system accelerometer_rotation 0; settings put system user_rotation 1'); await asyncio.sleep(2.5); check('turned: a whole picture in the new shape', n[2] > b, n); sh('settings put system user_rotation 0'); await asyncio.sleep(1); l.close(); raw.close(); await asyncio.sleep(1.5); r = subprocess.run('ffprobe -v error -count_frames -show_entries stream=nb_read_frames,width,height -of csv=p=0 /run/media/pranjal/hdd/claude-night/knit/cast.h264', shell=True, capture_output=True, text=True); check(f'the film can be read ({r.stdout.strip()})', r.stdout and int(r.stdout.split(',')[2]) > n[0] * .9 and len(r.stderr) < 300, (r, n)); s = sh('dumpsys media_projection'); check('and Android says it has ended', 'null' in s or 'MediaProjection' not in s, s[:300]); sh('settings delete secure enabled_accessibility_services'); finish()
asyncio.run(main())

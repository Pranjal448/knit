"""The real app on the emulator, paired by app1.py (run with KEEP=1). Part 4: microphone, camera, sound"""
import asyncio, os, sys, time, subprocess, hashlib, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *; import adb as A
from adb import sh, check, shot, tap, wait, find, tree, back
P = 'io.github.knit'; T = asyncio.to_thread
async def begin():
    w = await local(); a = {'all': [], 'last': None, 'n': 100}
    async def ears():
        while (x := await w.get()):
            a['all'].append(x[1])
            if x[1].get('t') == 'all': a['last'] = x[1]
    asyncio.ensure_future(ears()); sh('am', 'force-stop', P); sh('settings put system accelerometer_rotation 0; settings put system user_rotation 0'); sh('logcat', '-c'); sh('am', 'start', '-n', P + '/.MainActivity'); await T(wait, 'Control', 10); a['i'] = next(d['id'] for d in a['last']['devices'] if d['id'] != 'laptop')
    async def ask(act, v=None, t=14, **k):
        a['n'] += 1; n = a['n']; w.put({'t': 'do', 'to': a['i'], 'act': act, 'v': v, 'n': n, **k}); end = time.time() + t
        while time.time() < end:
            for x in a['all']:
                if x.get('t') == 'done' and x.get('n') == n: return x['ok'], x['say']
            await asyncio.sleep(.1)
    return w, a, ask
def finish(): c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c, c[:1500]); print(A.good, 'good', A.bad, 'bad')
async def main():
    w, a, ask = await begin(); sh(f'am start -n {P}/.MainActivity'); await asyncio.sleep(1.5); await T(tap, 'Apps'); await asyncio.sleep(4); await T(shot, 'r0-apps'); seen = set()
    for n in ('Anyform', 'Castaloud', 'Cueline', 'Downpour', 'Earmark', 'Notekeep', 'Paintbox', 'Short texts', 'Shift VPN', 'Ubuntu Doctor'):
        try: await T(tap, n)
        except RuntimeError as e: print('FAIL', n, str(e)[:200]); continue
        await asyncio.sleep(5); await T(shot, 'r-' + n.replace(' ', '')); t = [x['text'] for x in tree() if x['text']]; print('ok  ', n, len(t), t[:7]); back(); await asyncio.sleep(1)
        [sh('input swipe 540 800 540 1900 150') for _ in range(2)]
    finish()
asyncio.run(main())

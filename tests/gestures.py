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
def fingers(x0, y0, x1, y1, n=3, steps=8, wait=.012):
    """Real touches of several fingers, written to the test phone's touch screen (needs adb root)."""
    dev = '/dev/input/' + sh("for i in /sys/class/input/event*; do case \"$(cat $i/device/name)\" in *multi_touch_1) basename $i;; esac; done").split()[0]; w, h = 1080, 2340
    m = [int(v) for v in __import__('re').findall(r'(\d+)x(\d+)', sh('wm size'))[-1]]; w, h = m; q = lambda t, c, v: out.append(f'sendevent {dev} {t} {c} {v}'); out = []
    for f in range(n): q(3, 47, f); q(3, 57, 100 + f); q(3, 53, int((x0 + f * 130) * 32767 / w)); q(3, 54, int(y0 * 32767 / h)); q(3, 58, 50)
    q(1, 330, 1); q(0, 0, 0)
    for s in range(1, steps + 1) if (x0, y0) != (x1, y1) else ():
        for f in range(n): q(3, 47, f); q(3, 53, int((x0 + (x1 - x0) * s / steps + f * 130) * 32767 / w)); q(3, 54, int((y0 + (y1 - y0) * s / steps) * 32767 / h))
        q(0, 0, 0)
    for f in range(n): q(3, 47, f); q(3, 57, -1)
    q(1, 330, 0); q(0, 0, 0); subprocess.run([A.ADB, 'shell', '; '.join(out)], capture_output=True, timeout=30)
async def main():
    w, a, ask = await begin(); K = os.environ['KNIT_DEAF']; new = lambda: open(K).read().split('\n')[len(old):] if os.path.exists(K) else []; old = []
    def mark(): nonlocal old; old = open(K).read().split('\n')[:-1] if os.path.exists(K) else []
    await T(tap, 'Touchpad'); await asyncio.sleep(2)
    for name, p in (('up', (300, 1300, 300, 800)), ('left', (700, 1100, 200, 1100)), ('tap', (400, 1000, 400, 1000))): mark(); await T(fingers, *p); await asyncio.sleep(1); print('usual', name, new())
    await T(tap, 'Touchpad settings'); await T(tap, 'Your own gestures'); await asyncio.sleep(.6); await T(shot, 'g1'); check('five gestures', await T(wait, 'Tap with three fingers', 4) and await T(wait, 'Middle button', 2)); await T(tap, 'Tap with three fingers'); await T(tap, 'Paste'); await asyncio.sleep(.6); check('shown', await T(wait, 'Paste', 4)); await T(tap, 'Three fingers up'); await T(tap, 'Copy'); await asyncio.sleep(.6); await T(shot, 'g2'); back(); await asyncio.sleep(1)
    for name, p in (('up', (300, 1300, 300, 800)), ('left', (700, 1100, 200, 1100)), ('tap', (400, 1000, 400, 1000))): mark(); await T(fingers, *p); await asyncio.sleep(1); print('own', name, new())
    finish()
asyncio.run(main())

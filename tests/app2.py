"""The real app on the emulator, paired by app1.py (run with KEEP=1). Part 2: touchpad and keyboard, the laptop's screen"""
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
    sh('settings put system accelerometer_rotation 0; settings put system user_rotation 0'); w, a, ask = await begin()
    # touchpad and keyboard
    sh('input keyevent 4') if not await T(find, 'Touchpad') else 0; await T(tap, 'Touchpad'); await asyncio.sleep(2.5); n = max((x for x in tree() if x['says'] == 'Touchpad'), key=lambda x: (x['b'][2] - x['b'][0]) * (x['b'][3] - x['b'][1])); await T(shot, '6-pad'); x0, y0, x1, y1 = n['b']; k = os.environ['KNIT_DEAF']; sh(f'input swipe {x0 + 100} {y0 + 100} {x0 + 120} {y0 + 120} 200'); await asyncio.sleep(2.5); sh(f'input swipe {x0 + 100} {y0 + 100} {x0 + 400} {y0 + 400} 300'); await asyncio.sleep(.5); sh(f'input tap {x0 + 300} {y0 + 300}'); await asyncio.sleep(.8); e = open(k).read().split('\n') if os.path.exists(k) else []; mx = sum(int(q.split()[2]) for q in e if q.startswith('2 0 ')); check(f'touchpad moves the mouse ({mx} to the right)', mx > 50, e[:9]); check('and clicks', '1 272 1' in e and '1 272 0' in e, e[-9:]); await T(tap, 'Keyboard'); await asyncio.sleep(1); await T(shot, '7-keys'); open(k, 'w').close(); A.words('Hi 5'); await asyncio.sleep(.8); e = open(k).read().split('\n'); check('typing', [q for q in e if q.endswith(' 1')] == ['1 42 1', '1 35 1', '1 23 1', '1 57 1', '1 6 1'], e); open(k, 'w').close(); await T(tap, 'Ctrl'); A.words('c'); await asyncio.sleep(.6); e = [q for q in open(k).read().split('\n') if q and q[0] == '1' and q[-1] != '2']; check('Ctrl and C', e == ['1 29 1', '1 46 1', '1 46 0', '1 29 0'], e); sh('input keyevent 24'); back(); back()
    # see the laptop
    x = subprocess.Popen(['ffplay', '-v', 'quiet', '-an', '-fs', '-f', 'lavfi', 'testsrc2=s=1280x720:r=60'], env={**os.environ, 'SDL_VIDEODRIVER': 'wayland'}); await T(tap, 'Control'); await asyncio.sleep(5); await T(shot, '8-view'); sh('run-as io.github.knit true'); await T(tap, 'Menu'); await T(tap, 'Picture'); await T(tap, 'Show speed and delay'); sh('input keyevent 4'); await asyncio.sleep(5); await T(shot, '9-speed'); x.kill(); lg = sh('logcat -d -s Knit:*'); print('\n'.join(q[60:] for q in lg.split('\n') if 'numbers' in q)); check('pictures come', re.search(r'numbers: [1-9]\d', lg), lg[-600:]); 
    finish()
if __name__ == "__main__": asyncio.run(main())

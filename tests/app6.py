"""The real app on the emulator, paired by app1.py (run with KEEP=1). Part 6: volume buttons, and coming back after a restart of the laptop part, microphone, camera, sound"""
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
ADB = os.path.expanduser('~/app-builder/tools/android-sdk/platform-tools/adb')
import os, signal, subprocess, sys, time
def vol(): return float(subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'], capture_output=True, text=True).stdout.split()[1])
async def main():
    sh('am start -n ' + P + '/.MainActivity'); w, a, ask = await begin(); subprocess.run(['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '0.4']); await asyncio.sleep(1); await T(tap, 'Volume buttons'); await asyncio.sleep(1); sh('input keyevent 3'); await asyncio.sleep(.5); v = vol(); [sh('input keyevent 24') for _ in range(3)]; await asyncio.sleep(1); u = vol(); check(f'volume buttons, app not in front ({v} to {u})', u > v + .05); sh('input keyevent 223'); await asyncio.sleep(2.5); print(sh('dumpsys power | grep -m1 mWakefulness=')); sh('logcat -c'); k = re.findall(r'(/dev/input/event\d+)', sh('getevent -pl').split('KEY_VOLUMEDOWN')[0])[-1]; [sh(f'sendevent {k} 1 114 {d}; sendevent {k} 0 0 0') for _ in range(4) for d in (1, 0)]; await asyncio.sleep(1); x = vol(); check(f'and with a dark screen ({u} to {x})', x < u - .05); sh('input keyevent 224; wm dismiss-keyguard; am start -n ' + P + '/.MainActivity'); await asyncio.sleep(1.5); await T(tap, 'Volume buttons')
    for wait in (1, 9):
        p = [int(x) for x in subprocess.run(['pgrep', '-f', 'from knit.hub import main; sys.exit'], capture_output=True, text=True).stdout.split()]; [os.kill(x, signal.SIGKILL) for x in p]; await asyncio.sleep(wait); t = time.time(); h = subprocess.Popen([sys.executable, '-c', 'import sys; from knit.hub import main; sys.exit(main())'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); await asyncio.sleep(.8); w = await local(); on = False
        while time.time() - t < 40 and not on: x = (await w.get()); on = x[1].get('t') == 'all' and any(d.get('on') and d['id'] != 'laptop' for d in x[1]['devices'])
        check(f'connected again {time.time() - t:.1f} s after the laptop part came back (it was away {wait} s)', time.time() - t < 14)
    sh('svc wifi disable; svc data disable'); await asyncio.sleep(8); sh('svc wifi enable; svc data enable'); t = time.time(); on = False; off = False; m = await local()
    while time.time() - t < 40 and not on:
        try: x = (await asyncio.wait_for(m.get(), 1))[1]
        except asyncio.TimeoutError: continue
        if x.get('t') == 'all': st = any(d.get('on') for d in x['devices'] if d['id'] != 'laptop'); on = st and time.time() - t > .5
    check(f'and after losing the network ({time.time() - t:.1f} s)', on); h.kill(); finish()
asyncio.run(main())

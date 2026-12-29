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
    w, a, ask = await begin()
    # microphone, camera, sound
    sh('am start -n ' + P + '/.MainActivity'); sh(f'pm grant {P} android.permission.RECORD_AUDIO; pm grant {P} android.permission.CAMERA'); await asyncio.sleep(1); await T(tap, 'Microphone'); await asyncio.sleep(2); q = subprocess.run(['wpctl', 'status'], capture_output=True, text=True).stdout; check('the laptop has a new microphone', 'microphone' in q, q[-600:]); await T(tap, 'Camera'); await asyncio.sleep(3); f = os.environ['KNIT_CAMERA'].split('location=')[1].split()[0]; g = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f], capture_output=True, text=True); check('the camera sends pictures', '1280,720' in g.stdout, (g, os.path.exists(f) and os.path.getsize(f))); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-frames:v', '1', A.OUT + '/cam.png']); await T(tap, 'Loudspeaker'); await asyncio.sleep(1.5); check('both are live', len(a['last']['live']) == 3, a['last']['live']); await T(shot, 'c5-live'); await T(tap, 'Microphone'); await T(tap, 'Loudspeaker'); await T(tap, 'Camera'); await asyncio.sleep(1); check('and off again', not a['last']['live'], a['last']['live']); finish()
asyncio.run(main())

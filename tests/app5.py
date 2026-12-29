"""The real app on the emulator, paired by app1.py (run with KEEP=1). Part 5: extra screen, and another device seen from the phone"""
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
def film():
    """Pictures of an H.264 file, one by one."""
    subprocess.run('ffmpeg -v error -y -f lavfi -i testsrc2=s=720x1280:r=30:d=20 -c:v libx264 -preset ultrafast -tune zerolatency -bsf:v h264_mp4toannexb,h264_metadata=aud=insert -g 30 -f h264 /run/media/pranjal/hdd/claude-night/knit/t.h264', shell=True); d = open('/run/media/pranjal/hdd/claude-night/knit/t.h264', 'rb').read(); return [b'\0\0\0\1\x09' + x for x in d.split(b'\0\0\0\1\x09')[1:]]
async def main():
    w, a, ask = await begin(); w.put({'t': 'invite'}); await asyncio.sleep(.5); qr = next(x['v'] for x in a['all'] if x.get('t') == 'invite'); t2 = Phone('tab1', 'My tablet'); t2.what = 'tablet'; r = await t2.pair(qr); m, _ = await t2.ch('main'); m.put({'t': 'state', 'v': {'battery': 81, 'free': 30 << 30, 'volume': 20}}); touched = []; got = []
    async def tablet():
        while (x := await m.get()):
            x = x[1]
            if x.get('t') != 'do': continue
            got.append(x['act'])
            if x['act'] == 'cast':
                m.put({'t': 'done', 'n': x['n'], 'ok': True}); l = await t2.open({'ch': 'cast', 'sid': x['sid']}); l.put({'size': [720, 1280], 'hands': True})
                async def ears():
                    while (y := await l.get()): touched.append(y[1])
                asyncio.ensure_future(ears())
                async def play():
                    for f in frames: l.put((b'\1' if b'\0\0\1\x67' in f[:200] else b'\0') + bytes(8) + f); await asyncio.sleep(1 / 30)
                asyncio.ensure_future(play())
            elif x.get('n'): m.put({'t': 'done', 'n': x['n'], 'ok': True, 'say': ''})
    frames = await T(film); asyncio.ensure_future(tablet()); await asyncio.sleep(2); sh('input swipe 540 1900 540 600 200'); await asyncio.sleep(1); await T(shot, 'e1-tablet'); check('the tablet is on the phone', await T(find, 'My tablet')); n = [x for x in tree() if x['says'] == 'Control']; await T(tap, n[-1]); await asyncio.sleep(4); await T(shot, 'e2-seen'); sh('input tap 540 1170'); await asyncio.sleep(.5); q = [x for x in touched if x and x[0] == 't']; check('and can be seen and touched', len([x for x in touched if x[0] == 'ack']) > 20 and q and q[0][2] == 'd' and abs(q[0][3] - .5) < .02 and abs(q[0][4] - .5) < .02, touched[-5:]); await T(tap, 'Menu'); await T(tap, 'Keyboard'); await asyncio.sleep(.8); A.words('abc'); await asyncio.sleep(.5); check('and typed on', [x for x in touched if x[0] == 'x'], touched[-4:]); await T(shot, 'e3-keys'); back(); back(); back(); await T(wait, 'My tablet', 4) or sh('am start -n ' + P + '/.MainActivity')
    # extra screen
    sh('am start -n ' + P + '/.MainActivity'); sh('input swipe 540 600 540 1900 200'); await asyncio.sleep(.8); await T(tap, 'Extra screen'); await T(tap, 'Start'); await asyncio.sleep(4); check('the laptop has one more screen', any('extra screen' in x['text'] for x in a['last']['live']), a['last']['live']); r = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.DisplayConfig', '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method', 'org.gnome.Mutter.DisplayConfig.GetCurrentState'], capture_output=True, text=True).stdout; print('   ', re.findall(r"\('(\d+x\d+@[\d.]+)'", r)); await T(shot, 'e4-extra'); sh('input keyevent 3'); t = time.time()
    while a['last']['live'] and time.time() - t < 20: await asyncio.sleep(.1)
    print('    gone after', round(time.time() - t, 1)); check('and has it no more when the phone does something else', not a['last']['live'] and time.time() - t < 5, a['last']['live']); finish()
asyncio.run(main())

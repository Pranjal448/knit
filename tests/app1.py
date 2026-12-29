"""The real app on the emulator with the real hub. Part 1: pairing, orders, files, view, touchpad."""
import asyncio, os, sys, time, subprocess, hashlib, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *; import adb as A
from adb import sh, check, shot, tap, wait, find, tree, back
APK = os.path.expanduser('~/knit/out/Knit-debug.apk'); P = 'io.github.knit'; T = asyncio.to_thread
async def main():
    w = await local(); print((await T(A.adb, 'install', '-r', APK, t=90)).strip()[-40:]); sh('am', 'force-stop', P); sh('pm', 'clear', P); sh('logcat', '-c'); w.put({'t': 'invite'}); qr = (await until(w, lambda m: m.get('t') == 'invite'))['v']; a = {}
    async def ears():
        while (x := await w.get()): a.setdefault('all', []).append(x[1]); a['last'] = x[1] if x[1].get('t') == 'all' else a.get('last')
    asyncio.ensure_future(ears()); sh('am', 'start', '-n', P + '/.MainActivity'); await asyncio.sleep(1.5); await T(shot, '1-first'); check('first page', await T(wait, 'Scan the code')); sh("am start -a android.intent.action.VIEW -d '" + qr + "'"); check('a link asks first', await T(wait, 'Pair', 6)); await T(shot, '2-ask'); await T(tap, 'Pair'); await T(tap, 'ALLOW', 8); check('connected', await T(wait, 'Control', 10)); await asyncio.sleep(3.5); await T(shot, '3-home')
    phone = next((d for d in a['last']['devices'] if d['id'] != 'laptop'), None); check('the laptop knows its battery', phone and phone['on'] and phone['state'].get('battery', -1) >= 0, phone); i = phone['id']
    async def do(act, v=None, **k): do.n += 1; w.put({'t': 'do', 'to': i, 'act': act, 'v': v, 'n': do.n, **k}); end = time.time() + 14; \
        nn = do.n
    do.n = 100
    async def ask(act, v=None, t=14):
        await do(act, v); n = do.n; end = time.time() + t
        while time.time() < end:
            for x in a['all']:
                if x.get('t') == 'done' and x.get('n') == n: return x['ok'], x['say']
            await asyncio.sleep(.1)
    r = await ask('clip', 'hello from the laptop'); check('clipboard to the phone', r and r[0], r); await T(tap, 'Clipboard'); check('and there it is', await T(wait, 'hello from the laptop', 5)); await T(tap, "Put into its clipboard"); await asyncio.sleep(1.2); from knit import clip; r = await T(clip.get); check('clipboard to the laptop', r == 'hello from the laptop', r)
    r = await ask('volume', 30); s = sh('dumpsys audio | grep -A6 "STREAM_MUSIC:" | grep streamVolume'); check('volume of the phone', r[0] and ':5' in s.replace(' ', '') or ':4' in s, (r, s)); r = await ask('ring'); check('ring', r and r[0], r); await T(shot, '4-ring'); await ask('quiet'); r = await ask('link', 'file:///sdcard/x'); check('only web links', r and not r[0], r); r = await ask('keys', [['g', 'home']]); r = await ask('lock'); check('without the right no touching', r and not r[0], r)
    # files both ways
    d = os.urandom(12 << 20); l = await local(); l.close(); r_, w_ = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['KNIT_SOCKET']), limit=wire.LIMIT); l = wire.Line(r_, w_); await l.send({'ch': 'file', 'to': i, 'name': 'big ü.bin', 'size': len(d), 'mime': '', 'count': 1, 'left': 0}); g = (await l.get())[1]; t = time.time()
    for n in range(0, len(d), 1 << 18): await l.send(d[n:n + (1 << 18)])
    await l.send({'end': 1, 'sha': hashlib.sha256(d).hexdigest()}); g = (await asyncio.wait_for(l.get(), 30))[1]; s = 12 / (time.time() - t); m = sh('sha256sum /sdcard/Download/Knit/*'); check(f'file to the phone ({s:.0f} MB/s)', g['ok'] and hashlib.sha256(d).hexdigest() in m, (g, m)); f = os.environ['KNIT_DOWNLOADS']; before = set(os.listdir(f)); sh("rm -f '/sdcard/Download/Knit/big ü.bin'")
    sh("echo from the phone > /sdcard/Download/note.txt; am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/note.txt"); sh(f"am start -n {P}/.MainActivity -a android.intent.action.SEND -t text/plain --eu android.intent.extra.STREAM content://media/external/file/1"); await asyncio.sleep(1.5); check('a file that cannot be read: told, no crash', 'FATAL' not in sh('logcat -d -s AndroidRuntime:E')); await T(tap, 'Send files'); await asyncio.sleep(1.5); await T(shot, '5-picker'); n = await T(find, 'note.txt')
    if not n: await T(tap, 'Show roots'); await T(tap, 'Downloads')
    await T(tap, 'note.txt'); await asyncio.sleep(2.5); new = set(os.listdir(f)) - before; check('chosen file arrives on the laptop', [x for x in new if open(f + '/' + x).read().strip() == 'from the phone'], new); await T(shot, '5-sent')
    c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c, c[:1500]); print(A.good, 'good', A.bad, 'bad')
asyncio.run(main())

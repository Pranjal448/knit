"""The app on the emulator with the real hub: pairing by digits, the four pages, terminal, files, pen, controller, presenter, panels."""
import asyncio, os, sys, time, json, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *; import adb as A
from adb import sh, check, shot, tap, wait, find, tree, back
APK = os.path.expanduser('~/knit/out/Knit-debug.apk'); P = 'io.github.knit'; T = asyncio.to_thread; D = os.environ['KNIT_DOWNLOADS']; L = os.environ['APPLINKS']
os.path.exists(L + '/v') and os.remove(L + '/v'); open(L + '/demo.json', 'w').write(json.dumps({'id': 'demo', 'name': 'Demo player', 'icon': 'music', 'call': ['python3', L + '/demo.py']}))
open(L + '/demo.py', 'w').write('''import json, sys, os
f = os.path.dirname(__file__) + '/v'; v = json.load(open(f)) if os.path.exists(f) else {'vol': 30, 'on': True, 'mode': 'b', 'c': '#ff0000'}
if sys.argv[1] == 'act': i, x = sys.argv[2], json.loads(sys.argv[3]); v[i] = x; json.dump(v, open(f, 'w')); print(json.dumps({'ok': True, 'say': 'Set ' + i if i != 'vol' else ''}))
else: print(json.dumps({'title': 'Demo player', 'rows': [{'k': 'head', 't': 'Sound'}, {'k': 'text', 't': 'Now: a song', 'sub': 'by somebody'}, {'k': 'bar', 't': 'Done', 'sub': '40 %', 'v': .4}, {'k': 'slider', 'id': 'vol', 't': 'Volume', 'v': v['vol'], 'min': 0, 'max': 100}, {'k': 'switch', 'id': 'on', 't': 'Noise filter', 'v': v['on']}, {'k': 'choice', 'id': 'mode', 't': 'Mode', 'v': v['mode'], 'of': [['a', 'Fast'], ['b', 'Balanced'], ['c', 'Secure']]}, {'k': 'button', 'id': 'go', 't': 'Repair', 'ask': 'This changes something.'}, {'k': 'head', 't': 'More'}, {'k': 'entry', 'id': 'url', 't': 'Address', 'hint': 'https://', 'go': 'Add'}, {'k': 'colours', 'id': 'c', 'v': v['c'], 'of': ['#ff0000', '#00aa00', '#0000ff', '#ffffff', '#000000']}, {'k': 'tools', 'id': 'tool', 'v': 'pen', 'of': [['pen', 'Pen'], ['rubber', 'Rubber'], ['fill', 'Fill']]}]}))
''')
async def home(n=0): sh('am', 'start', '-n', P + '/.MainActivity', '-f', '0x14000000', '--ei', 'tab', str(n)); await asyncio.sleep(.8)
async def main():
    from knit import trust; w = await local(); a = {}; digits = []
    async def ears():
        while (x := await w.get()):
            x = x[1]; a.setdefault('all', []).append(x)
            if x.get('t') == 'all': a['last'] = x
            if x.get('t') == 'near' and x.get('digits'): digits.append(x)
    asyncio.ensure_future(ears()); sh('logcat', '-c'); part = os.environ.get('PART', 'abc')
    if 'a' in part:
        print((await T(A.adb, 'install', '-r', APK, t=90)).strip()[-40:]); sh('am', 'force-stop', P); sh('pm', 'clear', P); sh('pm', 'grant', P, 'android.permission.POST_NOTIFICATIONS'); w.put({'t': 'near'}); sh('am', 'start', '-n', P + '/.MainActivity'); await T(tap, 'Find it without a code'); await T(tap, 'Type its address', 8); await asyncio.sleep(.5); A.words('10.0.2.2:47910'); await T(tap, 'Connect'); n = await T(wait, 'Compare the numbers', 8); await asyncio.sleep(.3); t = [x['text'].replace(' ', '') for x in tree()]; check('both show the same six digits', digits and digits[-1]['digits'] in t, (digits, t)); await T(shot, 'b1-digits'); await T(tap, 'The same'); w.put({'t': 'same', 'id': digits[-1]['id'], 'yes': True}); check('paired without a code', await T(wait, 'Control', 10)); w.put({'t': 'uninvite'}); i = digits[-1]['id']; await asyncio.sleep(2); await T(shot, 'b2-home')
        for r in trust.RIGHTS: w.put({'t': 'right', 'id': i, 'right': r, 'v': 'yes'})
        names = [x['text'] or x['says'] for x in tree()]; check('everything is offered', all(x in names for x in ('Storage', 'Terminal', 'Pen', 'Controller', 'Presenter', 'Home', 'Apps', 'Workspaces', 'Inbox')), names)
        # terminal
        await T(tap, 'Terminal'); await asyncio.sleep(2.5); A.words('echo $((6*7))-$COLUMNS'); A.key(66); await asyncio.sleep(1); await T(shot, 'b3-term'); from knit import trust as _; m = [x for x in a['all'] if x.get('t') == 'done']; await home()
        # files
        os.makedirs(D + '/Papers', exist_ok=True); open(D + '/Papers/read me.txt', 'w').write('from the laptop'); open(D + '/notes.md', 'w').write('x'); await T(tap, 'Storage'); await T(tap, __import__('socket').gethostname()); await T(tap, os.path.basename(D), 6) if not await T(find, 'Papers') else None; check('shared folder is seen', await T(wait, 'Papers', 6)); await T(shot, 'b4-files'); await T(tap, 'Papers'); await T(tap, 'read me.txt', hold=True); await T(tap, next(x for x in tree() if x['text'] == 'More')); await T(shot, 'b5-menu'); await T(tap, 'Bring here'); await asyncio.sleep(1.5); s = sh('cat "/sdcard/Download/Knit/read me.txt"'); check('a file is fetched', 'from the laptop' in s, s); await T(tap, 'New folder'); A.words('neu'); await T(tap, 'Make it'); await asyncio.sleep(1); check('new folder on the laptop', os.path.isdir(D + '/Papers/neu'), os.listdir(D + '/Papers')); await T(tap, 'neu', hold=True); await T(tap, next(x for x in tree() if x['text'] == 'More')); await T(tap, 'Rename'); [A.key(67) for _ in range(3)]; A.words('alt'); await T(tap, 'Keep'); await asyncio.sleep(1); check('renamed', os.path.isdir(D + '/Papers/alt'), os.listdir(D + '/Papers')); await home()
    if 'b' in part:
        await home(); await T(wait, 'Control', 10)
        # apps and panels
        await T(tap, 'Apps'); check('remote controls', await T(wait, 'Demo player', 8)); await asyncio.sleep(3); await T(shot, 'b6-apps'); await T(tap, 'Demo player'); check('the panel', await T(wait, 'Noise filter', 8)); await asyncio.sleep(.5); await T(shot, 'b7-panel'); await T(tap, 'Secure'); await T(tap, 'Noise filter'); await asyncio.sleep(1.5); v = json.load(open(L + '/v')); check('orders arrive', v['mode'] == 'c' and v['on'] is False, v); await T(tap, 'Repair'); check('what changes something asks', await T(wait, 'This changes something.', 4)); await T(tap, 'Cancel'); check('and does nothing without yes', 'go' not in json.load(open(L + '/v'))); await home()
        # workspaces, inbox
        await T(tap, 'Workspaces'); check('workspaces', await T(wait, 'Research', 6)); await T(shot, 'b8-spaces'); await T(tap, 'Research'); await asyncio.sleep(.5); await T(shot, 'b9-space'); back(); await T(tap, 'Inbox'); await T(tap, 'Files'); check('the file is in the inbox', await T(wait, 'read me.txt', 6)); await T(shot, 'b10-inbox'); await T(tap, 'Clipboard'); await asyncio.sleep(1.5); await T(shot, 'b11-clips'); await home()
    if 'c' in part:
        await home(); await T(wait, 'Control', 10)
        # pen, controller, presenter
        F = os.environ['KNIT_DEAF']; keys = lambda: open(F).read() if os.path.exists(F) else ''
        await T(tap, 'Pen'); await asyncio.sleep(1); n = len(keys()); sh('input', 'swipe', '300', '900', '700', '1200', '400'); await asyncio.sleep(.6); await T(shot, 'b12-pen'); k = keys()[n:]; check('the pen draws', '330' in k or 'pen' in k.lower() or len(k) > 100, k[:300]); await home(); await T(tap, 'Controller'); await asyncio.sleep(2.5); await T(shot, 'b13-game'); n = len(keys()); s = re.findall(r'\d+', sh('wm size')); W, H = int(s[1]), int(s[0]); sh('input', 'swipe', str(int(W * .14)), str(int(H * .5)), str(int(W * .20)), str(int(H * .5)), '500'); await asyncio.sleep(.5); k = keys()[n:]; check('the stick moves', len(k) > 20, k[:300]); await home(); await asyncio.sleep(1); await T(tap, 'Presenter'); await asyncio.sleep(1); await T(shot, 'b14-show'); n = len(keys()); await T(tap, 'Next'); k = keys()[n:]; check('next slide', '109' in k, k[:200]); back();
    c = sh('logcat -d -s AndroidRuntime:E'); check('no crash', 'FATAL' not in c, c[:1800]); print(A.good, 'good', A.bad, 'bad')
asyncio.run(main())

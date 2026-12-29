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
DEMO = """import json, sys, os
f = os.path.dirname(os.path.abspath(__file__)) + '/said'; a = sys.argv[1:]
main = {'title': 'Demo notes', 'rows': [{'k': 'text', 't': 'The list'}, {'k': 'button', 'id': 'read 1', 't': 'Read'}]}
if a[0] == 'panel': print(json.dumps(main))
elif a[1] == 'read 1': print(json.dumps({'ok': True, 'panel': {'title': 'Note', 'rows': [{'k': 'text', 't': 'All the words of it'}, {'k': 'button', 'id': 'edit 1', 't': 'Change it here'}, {'k': 'button', 'id': 'back', 't': 'All texts'}]}}))
elif a[1] == 'edit 1': print(json.dumps({'ok': True, 'panel': {'title': 'Note', 'inner': True, 'rows': [{'k': 'entry', 'id': 'keep 1', 't': 'Change', 'v': 'line one\\nline two', 'long': True, 'go': 'Keep as a new tab'}]}}))
elif a[1] == 'keep 1': open(f, 'w').write(a[2]); print(json.dumps({'ok': True, 'say': 'Kept', 'panel': main}))
elif a[1] == 'back': print(json.dumps({'ok': True, 'panel': main}))
"""
async def main():
    L = os.environ['APPLINKS']; open(L + '/demo.py', 'w').write(DEMO); json.dump({'id': 'demo', 'name': 'Demo notes', 'icon': 'text', 'call': ['python3', L + '/demo.py']}, open(L + '/demo.json', 'w'))
    w, a, ask = await begin(); await T(tap, 'Apps'); await T(tap, 'Demo notes'); check('the list', await T(wait, 'The list', 8)); await T(tap, 'Read'); await asyncio.sleep(6); check('a page inside stays', await T(wait, 'All the words of it', 2))
    back(); await asyncio.sleep(1.5); check('Back goes one page up', await T(wait, 'The list', 5)); await T(tap, 'Read'); await T(tap, 'Change it here'); await asyncio.sleep(1); await T(shot, 'i1'); check('the text has all its lines', any('line one' in x['text'] and 'line two' in x['text'] for x in tree())); e = next(x for x in tree() if 'EditText' in x['cls']); await T(tap, e); sh('input keyevent 123'); sh('input text more'); await asyncio.sleep(5); await T(shot, 'i2'); check('typing is not wiped', any('more' in x['text'] for x in tree()), [x['text'] for x in tree()]); key = sh('dumpsys input_method | grep mInputShown'); 'true' in key and back(); await asyncio.sleep(.6); await T(tap, 'Keep as a new tab'); await asyncio.sleep(1.5); v = json.load(open(L + '/said')); check('it arrives', 'line one' in v and 'line two' in v and 'more' in v, v); check('and the list is back', await T(wait, 'The list', 5)); back(); await asyncio.sleep(1); check('Back leaves the app', await T(wait, 'Used last', 5) or await T(wait, 'Demo notes', 2)); finish()
import json; asyncio.run(main())

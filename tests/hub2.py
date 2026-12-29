"""The hub's newer duties: rights, pairing by digits, files, terminal, history, rules, workspaces, panels."""
import asyncio, base64, glob, hashlib, json, os, secrets, stat, subprocess, sys, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *
good = bad = 0
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else str(i)[:600], flush=True)
D = os.environ['KNIT_DOWNLOADS']; L = os.environ['APPLINKS']
open(L + '/demo.json', 'w').write(json.dumps({'id': 'demo', 'name': 'Demo', 'icon': 'app', 'call': [L + '/demo.sh']})); open(L + '/demo.sh', 'w').write('#!/bin/sh\n[ "$1" = panel ] && echo \'{"title":"Demo","rows":[{"k":"slider","id":"v","t":"Level","v":3},{"k":"nonsense"}]}\' || echo "{\\"ok\\":true,\\"say\\":\\"$2=$3\\",\\"give\\":{\\"path\\":\\"/etc/hostname\\"}}"\n'); os.chmod(L + '/demo.sh', 0o755)
async def main():
    w = await local(); await w.get(); w.put({'t': 'invite'}); qr = (await until(w, lambda m: m.get('t') == 'invite'))['v']; p = Phone(); await p.pair(qr); m, a = await p.ch('main'); m.put({'t': 'state', 'v': {'battery': 50, 'hands': True, 'w': 400, 'h': 800}}); N = [0]
    async def do(act, v=None, t=10, l=None, to='laptop'): N[0] += 1; n = N[0]; (l or m).put({'t': 'do', 'to': to, 'act': act, 'v': v, 'n': n}); a = await until(l or m, lambda x: x.get('t') == 'done' and x['n'] == n, t); return (a['ok'], a['say'], a.get('d')) if a else (None, 'nothing', None)
    # pairing by digits
    async def near(q, liar=False, yes=True, win=True):
        l = await q.open({'near': hashlib.sha256(mine := secrets.token_bytes(32)).hexdigest()}); a = (await l.get())[1]
        if not a['ok']: return a, None
        await l.send({'nonce': (secrets.token_bytes(32) if liar else mine).hex()})
        if liar: return (await l.get())[1], None
        n = await until(w, lambda m: m.get('t') == 'near'); from knit import trust; own = trust.Trust.digits(trust.fingerprint(), mine, bytes.fromhex(a['nonce']), q.id); w.put({'t': 'same', 'id': q.id, 'yes': win}); await l.send({'yes': yes}); r = await asyncio.wait_for(l.get(), 5); return r and r[1], (own, n['digits'])
    q = Phone('p9', 'Digit phone'); a, _ = await near(q); ok('without "Add a device" nobody pairs', not a['ok'], a); w.put({'t': 'near'}); await asyncio.sleep(.1)
    import socket as so; s = so.socket(so.AF_INET, so.SOCK_DGRAM); s.settimeout(1); s.sendto(b'knit*', ('127.0.0.1', trust.PORT + 1)); a = await asyncio.to_thread(s.recv, 100); ok('the laptop shows itself while it is open', a.startswith(b'knit*') and so.gethostname().encode() in a, a)
    a, _ = await near(q, liar=True); ok('who changes the number is refused', not a['ok']); a, _ = await near(q, win=False); ok('refused on the laptop', not a['ok']); a, d = await near(q); ok('both see the same digits', d and d[0] == d[1] and len(d[0]) == 6, d); q.key = a.get('key'); l9, b = await q.ch('main'); ok('and are paired', b and b['ok']); w.put({'t': 'uninvite'}); await asyncio.sleep(.1); s.sendto(b'knit*', ('127.0.0.1', trust.PORT + 1))
    try: a = await asyncio.to_thread(s.recv, 100)
    except TimeoutError: a = b''
    ok('afterwards it is silent again', a == b''); w.put({'t': 'forget', 'id': 'p9'})
    # rights
    r = await do('ls'); ok('shared folders', r[0] and r[2][0]['path'] == D, r); w.put({'t': 'right', 'id': 'p1', 'right': 'disk', 'v': 'no'}); await asyncio.sleep(.1); r = await do('ls'); ok('a right taken away', not r[0] and 'does not allow' in r[1], r); w.put({'t': 'right', 'id': 'p1', 'right': 'disk', 'v': 'yes'}); l, a = await p.ch('term'); ok('no terminal unless allowed', not a['ok'], a); l, a = await p.ch('screen'); ok('screen allowed', a['ok']); await asyncio.sleep(.6); w.put({'t': 'right', 'id': 'p1', 'right': 'screen', 'v': 'no'})
    async def ends(l):
        while await l.get(): pass
    try: await asyncio.wait_for(ends(l), 3); e = True
    except asyncio.TimeoutError: e = False
    ok('taking the right away ends the picture', e); w.put({'t': 'right', 'id': 'p1', 'right': 'screen', 'v': 'yes'})
    # disk
    open(D + '/one.txt', 'w').write('hello'); os.symlink('/etc', D + '/way-out'); r = await do('mkdir', {'path': D, 'name': 'box'}); ok('new folder', r[0] and os.path.isdir(D + '/box'), r); r = await do('move', {'path': D + '/one.txt', 'to': D + '/box'}); ok('move', os.path.exists(D + '/box/one.txt'), r); r = await do('rename', {'path': D + '/box/one.txt', 'name': 'two.txt'}); ok('rename', os.path.exists(D + '/box/two.txt'), r); r = await do('find', {'words': 'TWO'}); ok('search', r[0] and [x['name'] for x in r[2]] == ['two.txt'], r)
    for what, v in (('ls', {'path': '/etc'}), ('ls', {'path': D + '/way-out'}), ('ls', {'path': D + '/../..'}), ('rename', {'path': D, 'name': 'x'}), ('mkdir', {'path': D, 'name': '..'}), ('trash', {'path': D}), ('move', {'path': D + '/box/two.txt', 'to': '/tmp'}), ('openfile', {'path': '/etc/passwd'})): r = await do(what, v); ok(f'no way out: {what} {str(list(v.values())[-1])[-18:]}', r[0] is False, r)
    async def get(path): 
        l, a = await p.ch('get', path=path)
        if not a or not a.get('ok'): return a
        b = b''
        while (f := await asyncio.wait_for(l.get(), 5)):
            if f[0]: b += f[1]
            else: l.put({'ok': True}); return b, f[1]['sha'] == hashlib.sha256(b).hexdigest(), a
    big = os.urandom(9 << 20); open(D + '/box/big.bin', 'wb').write(big); r = await get(D + '/box/big.bin'); ok('fetch a file', r[0] == big and r[1], str(r)[:200]); r = await get('/etc/passwd'); ok('but not any file', isinstance(r, dict) and not r['ok'], str(r)[:200]); r = await get(D + '/way-out/passwd'); ok('nor through a link', isinstance(r, dict)); r = await get(D + '/box'); ok('a folder comes packed', isinstance(r, tuple) and r[1] and r[0][:2] == b'PK' and r[2]['name'] == 'box.zip', str(r)[:200]); ok('and nothing is left behind', not glob.glob('/var/tmp/knit-*'))
    l, a = await p.ch('file', to='laptop', name='up.txt', size=3, folder=D + '/box'); await l.send(b'abc'); await l.send({'end': 1, 'sha': hashlib.sha256(b'abc').hexdigest()}); a = await l.get(); ok('upload into a folder', os.path.exists(D + '/box/up.txt'), a); l, a = await p.ch('file', to='laptop', name='up.txt', size=3, folder='/tmp'); ok('not into others', a and not a.get('ok'), a); subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-f', 'lavfi', '-i', 'testsrc=s=640x480:d=3', '-frames:v', '60', D + '/box/film.mp4']); r = await do('small', {'path': D + '/box/film.mp4'}); ok('little picture of a film', r[0] and base64.b64decode(r[2])[:2] == b'\xff\xd8', str(r)[:100])
    # terminal
    w.put({'t': 'right', 'id': 'p1', 'right': 'term', 'v': 'yes'}); await asyncio.sleep(.1); l, a = await p.ch('term', cols=60, rows=20); ok('a terminal, once allowed', a and a['ok'], a)
    async def see(l, what, t=5):
        b = b''; end = time.monotonic() + t
        while time.monotonic() < end and what not in b:
            try: f = await asyncio.wait_for(l.get(), 1)
            except asyncio.TimeoutError: continue
            if not f: break
            b += f[1] if f[0] else b''
        return b
    l.put(b'stty size; echo x$((6*7))x\n'); b = await see(l, b'x42x'); ok('commands work, size is right', b'x42x' in b and b'20 60' in b, b[-200:]); l.put({'cols': 100, 'rows': 30}); l.put(b'stty size\n'); b = await see(l, b'30 100'); ok('it can be resized', b'30 100' in b, b[-200:]); l.put(b'sleep 50 &\necho stay\n'); await see(l, b'stay\r\n'); l.close(); await asyncio.sleep(.3); r = await do('shells'); ok('it stays when nobody looks', r[0] and len(r[2]) == 1 and r[2][0]['seen'] == 0, r); l, a = await p.ch('term', n=a['n'], cols=80, rows=24); b = await see(l, b'stay\r\n'); ok('and shows its last page again', b'x42x' in b); l.put(b'for i in $(seq 60000); do echo line $i; done; echo fertig\n'); t = time.monotonic(); b = await see(l, b'\nfertig', 12); ok(f'60000 lines in {time.monotonic() - t:.1f} s', b'\nfertig' in b); await do('shellend', a['n']); await asyncio.sleep(.4); r = await do('shells'); ok('ended', r[2] == [], r)
    # panels, apps
    r = await do('panels'); ok('apps that offer something', r[2] == [{'id': 'demo', 'name': 'Demo', 'icon': 'app', 'about': ''}], r); r = await do('panel', 'demo'); ok('its panel, without nonsense', len(r[2]['rows']) == 1, r); r = await do('act', {'app': 'demo', 'id': 'v', 'v': 7}); ok('an order to it', r[1] == 'v=7' and r[2]['give']['path'] == '/etc/hostname', r); r = await get('/etc/hostname'); ok('what it hands out can be fetched', isinstance(r, tuple), r); r = await do('panel', '../../x'); ok('no other programs', not r[2]['ok'], r); r = await do('apps'); ok('programs of the laptop', len(r[2]) > 10, r); r = await do('start', 'rm -rf'); ok('only real apps start', not r[0]); r = await do('screens'); ok('screens', r[2]['screens'][0]['w'] == 1920, r)
    # clipboard history
    trust.settle(clips=True, clipsync=True); w.put({'t': 'fresh'}); await asyncio.sleep(1.2); await do('clip', 'erster Text'); x = await until(m, lambda x: False, .5)
    from knit import clip
    await asyncio.to_thread(clip.put, 'from another app'); a = await until(m, lambda x: x.get('act') == 'clip', 4); ok('a new text here goes to the phone by itself', a and a['v'] == 'from another app' and a.get('quiet'), a); await asyncio.to_thread(clip.put, 'Tr0ub4dor&3x'); await asyncio.sleep(.6); r = await do('clips'); T = [x['text'] for x in r[2]]; ok('history: newest first, no passwords', T[:2] == ['from another app', 'erster Text'] and len(T) == 2, T); n = r[2][1]['n']; await do('clippin', n); await do('clipclear'); r = await do('clips'); ok('what is pinned stays', [x['text'] for x in r[2]] == ['erster Text'], r); r = await do('clipuse', n); await asyncio.sleep(.4); a = await asyncio.to_thread(clip.get); ok('back into the clipboard', a == 'erster Text', (a, r))
    png = subprocess.run(['ffmpeg', '-v', 'quiet', '-f', 'lavfi', '-i', 'color=red:s=64x64', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True).stdout; l, a = await p.ch('file', to='laptop', name='red.png', size=len(png), mime='image/png', clip=True); await l.send(png); await l.send({'end': 1, 'sha': hashlib.sha256(png).hexdigest()}); a = await l.get(); await asyncio.sleep(.8); r = await do('clips'); ok('a picture arrives for the clipboard', a and a[1]['ok'], a)
    # notifications
    m.put({'t': 'note', 'key': 'k1', 'pkg': 'org.chat', 'app': 'Chat', 'title': 'Asha', 'text': 'see https://example.org/x', 'acts': ['Reply', 'Read'], 'reply': 0}); await asyncio.sleep(.4); r = await do('notes', {'words': 'asha'}); ok('notifications are kept and found', r[2] and r[2][0]['link'] == 'https://example.org/x', r); w.put({'t': 'answer', 'i': r[2][0]['n'], 'do': 'reply', 'text': 'Yes!'}); a = await until(m, lambda x: x.get('act') == 'note', 3); ok('an answer goes back', a and a['v'] == {'key': 'k1', 'do': 'reply', 'i': 0, 'text': 'Yes!'}, a); await do('noteoff', 'org.chat'); m.put({'t': 'note', 'key': 'k2', 'pkg': 'org.chat', 'title': 'hidden', 'text': 'x'}); await asyncio.sleep(.2); r = await do('notes', {'words': 'hidden'}); ok('a silenced app is left out', r[2] == [], r); f = os.environ['KNIT_DATA'] + '/shelf/notes.json'; await asyncio.sleep(3.2); ok('only for its owner', os.path.exists(f) and stat.S_IMODE(os.stat(f).st_mode) == 0o600 and stat.S_IMODE(os.stat(os.path.dirname(f)).st_mode) == 0o700)
    # rules and workspaces
    json.dump([{'when': 'low', 'of': 'p1', 'n': 20, 'do': [{'act': 'say', 'v': 'charge me'}]}, {'when': 'time', 'is': time.strftime('%H:%M'), 'do': [{'act': 'volume', 'v': 33}]}, {'when': 'on', 'is': 'p1', 'active': False, 'do': [{'act': 'say', 'v': 'never'}]}], open(trust.file('rules.json'), 'w')); json.dump([{'id': 'r', 'name': 'Research', 'do': [{'act': 'volume', 'v': 61}, {'act': 'file', 'v': '/nowhere'}, {'act': 'extra', 'v': 'left'}]}], open(trust.file('spaces.json'), 'w')); m.put({'t': 'state', 'v': {'battery': 15, 'hands': True, 'w': 400, 'h': 800}}); a = await until(m, lambda x: x.get('act') == 'say', 8); ok('rule: battery low', a and a['v'] == 'charge me', a); r = await do('rules'); ok('rules in words', r[2][0]['said'] == 'Test phone: battery below 20 %' and not r[2][2]['on'], r); await asyncio.sleep(.5); v = subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'], capture_output=True, text=True).stdout; ok('rule: at a time', '0.33' in v, v); r = await do('spaces'); ok('a workspace shows what it will do', r[2]['spaces'][0]['does'][1] == {'say': 'Open nowhere', 'can': False}, r)
    async def answer(): a = await until(m, lambda x: x.get('act') == 'view', 6); m.put({'t': 'done', 'n': a['n'], 'ok': True}); return a
    N[0] += 1; n = N[0]; m.put({'t': 'do', 'to': 'laptop', 'act': 'space', 'v': 'r', 'n': n}); a = await answer(); r = await until(m, lambda x: x.get('t') == 'done' and x['n'] == n, 8); ok('and does it, and tells what failed', a['v'] == 'extra' and a['side'] == 'left' and r['ok'] and '1 step ' in r['say'], (a, r)); r = await do('spaceback'); v = subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'], capture_output=True, text=True).stdout; ok('the way back', '0.33' in v, (v, r))
    # covers
    l, a = await p.ch('screen'); await until(l, lambda x: 'size' in x, 3); w.put({'t': 'pause', 'on': True}); a = await until(l, lambda x: 'veil' in x, 3); ok('pause covers the picture', a and 'paused' in a['veil'], a); w.put({'t': 'pause', 'on': False}); a = await until(l, lambda x: 'veil' in x, 3); ok('and uncovers it', a and a['veil'] == '', a); trust.settle(private=['sleep']); z = subprocess.Popen(['sleep', '20']); a = await until(l, lambda x: 'veil' in x, 3); ok('a private app covers it by itself', a and 'sleep' in a['veil'], a); z.kill(); z.wait(); subprocess.run(['pkill', '-x', '-n', 'sleep']) if False else None; trust.settle(private=[]); a = await until(l, lambda x: 'veil' in x, 3); ok('until it is closed', a and a['veil'] == '', a)
    # edge
    trust.settle(edges={'right': 'p1'}); w.put({'t': 'fresh'}); await asyncio.sleep(1.2)
    from knit.mutter import Remote; R = Remote(); R.start(); await asyncio.sleep(.3); R.point; [R.move(-3000, -3000), R.move(300, 300)]; await asyncio.sleep(.1); [R.move(100, 0) for _ in range(30)]; a = await until(m, lambda x: x.get('t') == 'mouse' and x['v'][0] == 'p', 3); ok('the mouse walks onto the phone', a and a['v'][1] < .3, a); R.button(272, True); R.button(272, False); a = await until(m, lambda x: x.get('t') == 'mouse' and x['v'][0] == 'b', 3); ok('and clicks there', a and a['v'] == ['b', 1, True], a); [R.key(30, x) for x in (True, False)]; a = await until(m, lambda x: x.get('t') == 'mouse' and x['v'][0] == 'x', 3); ok('and types', a and a['v'] == ['x', 'a'], a); R.move(-900, 0); a = await until(m, lambda x: x.get('t') == 'mouse' and x['v'][0] == 'out', 3); ok('and goes back', a, a); R.stop()
    # film, cut
    await asyncio.sleep(.2); R = None; r = await do('film', {'on': True}); ok('record the screen', r[0], r); [l.put(['p', i / 60, .5]) or await asyncio.sleep(.03) for i in range(50)]; r = await do('film', {'on': False}); await asyncio.sleep(1.5); f = glob.glob(D + '/Knit/*.mp4'); ok('the film is there', len(f) == 1 and os.path.getsize(f[0]) > 5000, f)
    l2, a = await p.ch('speed', n=8); t = time.monotonic(); n = 0
    while (f := await l2.get()) and f[0]: n += len(f[1])
    ok(f'speed test: {n * 8 / 1e6 / (time.monotonic() - t):.0f} Mbit/s', n == 8 << 20); w.put({'t': 'cut'})
    try: await asyncio.wait_for(ends(l), 3); e = True
    except asyncio.TimeoutError: e = False
    ok('"cut" ends everything', e); r = await do('film', {'on': True}); ok('and keeps it closed', not r[0], r); print(f'{good} good, {bad} bad')
asyncio.run(main())

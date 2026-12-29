"""Much at once, and often."""
import os, sys, time, random, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fake import *
good = bad = 0
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else i, flush=True)
def hub(): p = subprocess.run(['pgrep', '-f', 'from knit.hub import main; sys.exit'], capture_output=True, text=True).stdout.split(); return max(((int(open(f'/proc/{x}/statm').read().split()[1]) * 4 // 1024, len(os.listdir(f'/proc/{x}/fd'))) for x in p if os.path.exists(f'/proc/{x}/fd')), default=(0, 0))
async def main():
    import json; d = os.environ['XDG_CONFIG_HOME'] + '/knit'; os.makedirs(d, exist_ok=True); json.dump({'smooth': len(sys.argv) > 1}, open(d + '/settings.json', 'w'))
    cnt = lambda: subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.DisplayConfig', '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method', 'org.gnome.Mutter.DisplayConfig.GetCurrentState'], capture_output=True, text=True).stdout.count("'MetaVendor'"); n0 = cnt()
    w = await local(); P = []
    async def drain():
        while await w.get(): pass
    for i in range(4): w.put({'t': 'invite'}); p = Phone(f's{i}', f'Phone {i}'); await p.pair((await until(w, lambda m: m.get('t') == 'invite'))['v']); P.append(p)
    asyncio.ensure_future(drain()); a = hub()
    async def again(p):
        for _ in range(25): m, r = await p.ch('main'); assert r['ok']; m.put({'t': 'state', 'v': {'battery': 5}}); await asyncio.sleep(random.random() * .05); m.close()
        return True
    t = time.time(); r = await asyncio.gather(*map(again, P)); ok(f'100 times gone and back ({time.time() - t:.1f} s)', all(r)); M = [(await p.ch('main'))[0] for p in P]
    async def keep(m):
        while (x := await m.get()): m.put({'t': 'ping'}) if random.random() < .1 else 0
    [asyncio.ensure_future(keep(m)) for m in M]
    async def file(p, i, cut=False):
        d = os.urandom(random.choice([0, 1, 5000, 300000])); l, g = await p.ch('file', to='laptop', name='same.txt', size=len(d)); assert g['go'], g
        if cut: l.put(d[:10]); l.close(); return True
        for z in range(0, len(d), 70000): l.put(d[z:z + 70000])
        await l.send({'end': 1, 'sha': hashlib.sha256(d).hexdigest()}); r = (await asyncio.wait_for(l.get(), 20))[1]; l.close(); return r['ok']
    t = time.time(); r = []
    for k in range(5): r += await asyncio.gather(*(file(P[i % 4], i, i % 10 == 9) for i in range(40)))
    await asyncio.sleep(.5); f = os.listdir(os.environ['KNIT_DOWNLOADS']); ok(f'200 files at once, 20 of them cut off ({time.time() - t:.1f} s): 180 are there, no rests', all(r) and len(f) == 180 and not [x for x in f if x.endswith('.part')], (len(f), f[:4]))
    async def look(p, ms):
        l, r = await p.ch('screen', mode='screen', rate=8000); n = 0; end = time.time() + ms
        while time.time() < end:
            try: x = await asyncio.wait_for(l.get(), .5)
            except asyncio.TimeoutError: l.put(['p', random.random(), random.random()]); continue
            if not x: break
            n += x[0]; l.put(['ack', 1, 0]); l.put(random.choice([['p', random.random(), random.random()], ['idr'], ['rate', random.randint(500, 20000)], ['t', 3, 'm', .1, .1], ['zzz'], [], ['k'], ['b', 1, True]]))
        l.close(); return n
    r = []
    for i in range(6): r.append(await look(P[i % 4], .9 if i % 2 else 2)); await asyncio.sleep(.3)
    ok(f'screen opened and closed 6 times, with nonsense orders ({r} pictures)', all(x > 0 for x in r), r); r = await asyncio.gather(look(P[0], 5), look(P[1], 5)); ok(f'two look at the same time ({r})', all(x > 30 for x in r), r); await asyncio.sleep(1.5); ok('no screen process is left', not subprocess.run(['pgrep', '-f', 'knit.eyes'], capture_output=True).stdout); n = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.DisplayConfig', '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method', 'org.gnome.Mutter.DisplayConfig.GetCurrentState'], capture_output=True, text=True).stdout.count("'MetaVendor'"); ok('and no extra screen', n == n0, (n0, n))
    sizes = [hub()[0]]
    for k in range(4):
        for j in range(4): await asyncio.gather(*(file(P[i % 4], i, i % 10 == 9) for i in range(40)))
        await asyncio.sleep(.5); sizes.append(hub()[0])
    [m.close() for m in M]; await asyncio.sleep(1); b = hub(); ok(f'the hub does not keep growing: {a[0]} MB at first, then {sizes} MB, {a[1]} to {b[1]} open files', sizes[-1] < sizes[1] + 15 and b[1] <= a[1] + 6, (a, b)); print(good, 'good', bad, 'bad')
asyncio.run(main())

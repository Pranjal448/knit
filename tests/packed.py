"""The laptop's sound, packed for the internet: rate, and whether the tone is in it."""
from fake import *; import time, subprocess, math, tempfile
async def main():
    w = await local(); w.put({'t': 'invite'}); q = (await until(w, lambda m: m.get('t') == 'invite'))['v']; p = Phone(); await p.pair(q); m, _ = await p.ch('main')
    for o in (False, True):
        t = subprocess.Popen(['ffmpeg', '-v', 'quiet', '-re', '-f', 'lavfi', '-i', 'sine=f=600:d=70,volume=8', '-f', 'pulse', 'x']); await asyncio.sleep(.5); l, a = await p.ch('sound', opus=o); n = b = 0; t0 = time.monotonic(); L = []
        while time.monotonic() - t0 < 4:
            try: f = await asyncio.wait_for(l.get(), 1)
            except asyncio.TimeoutError: print('nothing came'); break
            n += 1; b += len(f[1]); L.append(f[1])
        t.kill(); l.close(); print(a, n, 'pieces', round(b * 8 / 4000), 'kbit/s', 'loudest', max(abs(x[0]) for d in L[50:52] for x in struct.iter_unpack('<h', d)) if not o else set(d[0] for d in L), set(len(d) for d in L) if len(set(len(d) for d in L)) < 6 else '')
asyncio.run(main())

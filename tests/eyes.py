"""The camera process alone: pieces, sizes, several screens, placing an extra one. Hidden screen only."""
import json, os, struct, subprocess, sys, threading, time; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux')); from knit import desk
from knit.mutter import V
def ok(t, y, i=''): print('ok  ' if y else 'FAIL', t, '' if y else i, flush=True)
class E:
    def __init__(self, **a):
        self.sizes, self.n, self.b, self.said = [], 0, 0, []; self.p = subprocess.Popen([sys.executable, '-m', 'knit.eyes', json.dumps(a)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, 'PYTHONPATH': sys.path[0]}); threading.Thread(target=self.read, daemon=True).start(); self.t = threading.Thread(target=self.wave, daemon=True); self.go = True; self.t.start()
    def read(self):
        while (h := self.p.stdout.read(5)) and len(h) == 5:
            n, k = struct.unpack('>IB', h); d = self.p.stdout.read(n)
            if k: self.n += 1; self.b += n
            else: x = json.loads(d); self.said.append(x); 'size' in x and self.sizes.append(x['size'])
    def put(self, *o):
        try: self.p.stdin.write(json.dumps(o).encode() + b'\n'); self.p.stdin.flush()
        except OSError: pass
    def wave(self):
        i = 0
        while self.go: i += 1; self.put('p', .3 + (i % 50) / 125, .5); time.sleep(.016)
    def end(self): self.go = False; self.t.join(); self.p.stdin.close(); self.p.wait(5)
where = lambda: json.loads(desk.Gio.bus_get_sync(desk.Gio.BusType.SESSION).call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.gnome.Shell', 'Eval', V('(s)', ('global.get_pointer()',)), None, 0, 2000, None).unpack()[1])
e = E(mode='screen', fps=60, rate=12000); time.sleep(2); ok('whole screen', e.sizes == [[1920, 1080]], e.sizes); e.put('most', 720); time.sleep(.8); ok('smaller picture on order', e.sizes[-1] == [1280, 720], e.sizes); e.put('part', .5, .5, 1, 1); time.sleep(.8); ok('a piece of the screen', e.sizes[-1][1] in (536, 540, 544), e.sizes); e.go = False; e.t.join(); e.put('p', .5, .5); time.sleep(.4); w = where(); ok('a touch in the piece hits the right place', abs(w[0] - 1440) < 8 and abs(w[1] - 810) < 8, w); e.put('most', 0); e.put('part'); time.sleep(.6); ok('back to all of it', e.sizes[-1] == [1920, 1080], e.sizes); e.put('veil', True, 'hidden'); time.sleep(.3); n = e.n; [e.put('p', i / 40, .2) for i in range(40)]; time.sleep(.5); ok('covered: no picture, no hands', e.n - n <= 1 and where()[0] == w[0] and e.said[-1] == {'veil': 'hidden'}, (e.n - n, where(), e.said[-1])); e.put('veil', False); time.sleep(.2); e.put('p', .9, .9); time.sleep(.3); ok('uncovered again', e.n > n and where()[0] > 1700); e.end()
for side, first, scale in (('left', False, 1), ('right', True, 1), ('top', False, 1.5), ('bottom', False, 2)):
    e = E(mode='extra', w=1600, h=904, fps=60, rate=12000, side=side, first=first, scale=scale); time.sleep(2.2); l = desk.listing(); x = next((x for x in l if x['virtual'] and x['w'] != 1920), None); m = next(z for z in l if z is not x); good = x and {'left': x['x'] + x['w'] == m['x'], 'right': x['x'] == m['w'], 'top': x['y'] + x['h'] == m['y'], 'bottom': x['y'] == m['h']}[side] and x['first'] == first; ok(f'extra screen {side}{", main" if first else ""}, size {scale}: {x and (x["x"], x["y"], x["w"], x["h"], x["scale"])}', good and e.n > 3, (l, e.n))
    if side == 'left':
        e2 = E(mode='screen', plug='all', fps=30, rate=8000); time.sleep(1.6); ok('both screens in one picture', e2.sizes and e2.sizes[0] == [3520, 1080], e2.sizes); e2.end()
        e3 = E(mode='screen', plug=x['plug'], fps=30, rate=8000); time.sleep(1.6); ok('only the second screen', e3.sizes and e3.sizes[0] == [1600, 904], e3.sizes); e3.end()
    e.end(); time.sleep(.5)
ok('afterwards one screen, as before', [(x['x'], x['y'], x['first']) for x in desk.listing()] == [(0, 0, True)], desk.listing())
from knit import film
f = os.environ.get('OUTFILM', '/tmp/x.mp4'); p = subprocess.Popen([sys.executable, '-m', 'knit.film', json.dumps({'path': f, 'fps': 30})], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, 'PYTHONPATH': sys.path[0]}); p.stdout.readline(); e = E(mode='screen', fps=30, rate=4000); time.sleep(4); e.end(); p.stdin.close(); p.wait(12); r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,width,duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.split(); ok(f'a film with sound: {r}', len(r) == 2 and any(x.startswith('h264,1920') and 3 < float(x.split(',')[2]) < 8 for x in r) and any(x.startswith('aac') for x in r), r)

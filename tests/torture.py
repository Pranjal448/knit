"""torture.py KIND SECONDS   opens and closes screens on the hidden desktop until it dies. Never run this on a real desktop."""
import json, os, random, struct, subprocess, sys, threading, time
assert 'knit-test' in os.environ['KNIT_SOCKET'] and os.environ['S']; kind, secs = sys.argv[1], float(sys.argv[2]); gone = threading.Event(); n = [0, 0]
def alive(): return subprocess.run(['gdbus', 'call', '--session', '--timeout', '4', '--dest', 'org.gnome.Mutter.DisplayConfig', '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method', 'org.gnome.Mutter.DisplayConfig.GetCurrentState'], capture_output=True, text=True)
def one(mode, smooth, stay, kill):
    p = subprocess.Popen([sys.executable, '-m', 'knit.eyes', json.dumps({'mode': mode, 'smooth': smooth, 'w': 1280, 'h': 720})], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(os.environ["KNIT_DOWNLOADS"] + "/../eyes.log", "a")); got = []
    def read():
        while (x := p.stdout.read(5)) and len(x) == 5: a, k = struct.unpack('>IB', x); p.stdout.read(a); k and got.append(1)
    t = threading.Thread(target=read, daemon=True); t.start(); end = time.time() + stay
    while time.time() < end and p.poll() is None: time.sleep(.02)
    p.kill() if kill else p.stdin.close(); n[0] += 1; n[1] += bool(got)
    try: p.wait(12)
    except subprocess.TimeoutExpired: p.kill(); print('did not end')
def many(mode, smooth, kill=False, short=False):
    while time.time() < stop and not gone.is_set(): one(mode, smooth, random.uniform(.05, 1.2) if short else random.uniform(.8, 1.6), kill and random.random() < .5)
stop = time.time() + secs; jobs = {'mirror1': [('screen', True)], 'mirror1short': [('screen', True, True, True)], 'mirror2': [('screen', True)] * 2, 'extra1': [('extra', False, True, True)], 'extra2': [('extra', False, True, True)] * 2, 'plain2': [('screen', False, True, True)] * 2, 'mix': [('screen', True, True, True), ('extra', False, True, True), ('screen', True)]}[kind]
T = [threading.Thread(target=many, args=j) for j in jobs]; t0 = time.time(); [t.start() for t in T]
while any(t.is_alive() for t in T) and not gone.is_set():
    if alive().returncode: time.sleep(.5); alive().returncode and gone.set()
    time.sleep(.3)
pid = subprocess.run(['pgrep', '-f', 'gnome-shell --headless'], capture_output=True, text=True).stdout.split(); [t.join(15) for t in T]; time.sleep(1); r = alive(); print(f'{kind:13}', f'GNOME DIED after {time.time() - t0:.0f} s' if r.returncode else 'fine', f'{n[0]} times opened, {n[1]} with pictures', 'left over:', r.stdout.count("'MetaVendor'") - 1 if not r.returncode else '-', flush=True); print('times process', pid, 'last answer', r.stderr[:200])

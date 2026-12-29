"""Over the edge and back, on the hidden screen."""
import json, os, subprocess, sys, threading, time; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux'))
from knit.mutter import Remote
got = []; p = subprocess.Popen([sys.executable, '-m', 'knit.edge', '{"right":"p1","top":"p2"}'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, 'PYTHONPATH': sys.path[0]}); threading.Thread(target=lambda: [got.append(json.loads(x)) for x in p.stdout], daemon=True).start(); time.sleep(1); r = Remote(); r.start(); time.sleep(.3); r.move(300, 300); time.sleep(.1); r.move(0, 200); time.sleep(.1)
def ok(t, y): print('ok  ' if y else 'FAIL', t, '' if y else got[-12:])
for _ in range(40): r.move(60, 0); time.sleep(.01)
time.sleep(.3); ok('the mouse leaves on the right', any(g[0] == 'in' and g[1] == 'p1' for g in got)); n = len(got); r.move(30, 5); r.button(272, True); r.button(272, False); r.key(30, True); r.key(30, False); r.scroll(0, 10); time.sleep(.4); g = got[n:]; ok('ways, clicks, keys and wheel come', ['b', 1, True] in g and ['b', 1, False] in g and ['c', 30, True] in g and any(x[0] == 'm' for x in g) and any(x[0] == 's' for x in g))
r.key(42, True); time.sleep(.2); p.stdin.write('{"back": 0.5}\n'); p.stdin.flush(); time.sleep(.4); ok('it comes back, and nothing stays pressed', got[-1] == ['out'] and ['c', 42, False] in got[n:]); r.key(42, False); n = len(got); r.move(-200, 0); time.sleep(.3); ok('then the laptop has it again', got[n:] == [])
for _ in range(40): r.move(-5, -60); time.sleep(.01)
time.sleep(.3); ok('another edge, another device', any(g[0] == 'in' and g[1] == 'p2' for g in got[n:])); p.stdin.close(); time.sleep(.6); ok('it ends cleanly', p.poll() == 0); r.stop()

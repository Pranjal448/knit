import subprocess, sys, time, json, struct, os
def mons(): r = subprocess.run(['gdbus','call','--session','--dest','org.gnome.Mutter.DisplayConfig','--object-path','/org/gnome/Mutter/DisplayConfig','--method','org.gnome.Mutter.DisplayConfig.GetCurrentState'],capture_output=True,text=True).stdout; return r.count("'MetaVendor'")//1, r[r.find('], [('):][:200]
a = mons(); 
for how in ('close', 'kill'):
    p = subprocess.Popen([sys.executable, '-m', 'knit.eyes', json.dumps({'mode': 'screen'})], stdin=subprocess.PIPE, stdout=subprocess.PIPE); t = time.time(); first = None
    while time.time() - t < 2.5:
        n, k = struct.unpack('>IB', p.stdout.read(5)); p.stdout.read(n)
        if k and first is None: first = time.time() - t
        p.stdin.write(json.dumps(['p', (time.time() * 3) % 1, .5]).encode() + b'\n'); p.stdin.flush()
    b = mons(); t = time.time(); p.stdin.close() if how == 'close' else p.kill()
    try:
        while p.stdout.read(65536): pass
        p.wait(6)
    except Exception as e: print(e)
    print(how, f'first picture after {first:.2f} s, ended in {time.time() - t:.2f} s'); time.sleep(1); c = mons(); print('  before', a[1][:110]); print('  during', b[1][:170]); print('  after ', c[1][:110], 'same:', a[1] == c[1])

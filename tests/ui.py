"""The window on the laptop, driven from inside, with the real app on the emulator (KEEP=1 after app1.py). Mouse and keyboard come from a virtual pointer."""
import asyncio, os, subprocess, sys, threading, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux'))
from gi.repository import GLib, Gio; from knit import window as w, see, trust, mutter; import adb as A; from adb import sh
O = A.OUT; P = 'io.github.knit'; ok = A.check
def shot(n): yield .5; subprocess.run([os.environ['S'], 'shot', f'{O}/{n}.png'], stdout=subprocess.DEVNULL); yield .1
def wait(f, s=8):
    end = time.time() + s
    while time.time() < end and not f(): yield .1
def side(f):
    """Runs something slow on the phone without stopping the window."""
    out = []; threading.Thread(target=lambda: out.append(f()), daemon=True).start()
    while not out: yield .05
    return out[0]
def story(app):
    sh('settings delete secure enabled_accessibility_services'); sh('am force-stop ' + P); sh('logcat -c'); sh('rm -rf /sdcard/Download/Knit/*'); sh(f'am start -n {P}/.MainActivity'); sh('settings put secure enabled_accessibility_services ' + P + '/' + P + '.Hands'); sh('settings put secure accessibility_enabled 1');
    big = '/var/tmp/knit-test'; os.makedirs(big + '/folder', exist_ok=True); open(big + '/one.txt', 'w').write('1'); open(big + '/folder/two.txt', 'w').write('2'); open(big + '/big.bin', 'wb').write(os.urandom(60 << 20))
    W = w.Window(app, [big + '/one.txt', big + '/folder', big + '/big.bin']); W.present(); yield from wait(lambda: W.jobs, 12); yield .6; yield from shot('u1-sending'); yield from wait(lambda: len(W.jobs) == 3 and all(j['state'] == 'ok' for j in W.jobs), 25); l = sh('ls /sdcard/Download/Knit'); ok('knit send: files and a folder are on the phone', all(x in l for x in ('one.txt', 'folder.zip', 'big.bin')), (l, W.jobs)); subprocess.run(['rm', '-r', big]); yield from shot('u2-list'); d = next(x for x in W.devices if x['id'] != 'laptop'); sh('input keyevent 3')
    W.see(d); yield 1.5; S = next(x for x in app.get_windows() if isinstance(x, see.See)); yield from shot('u3-ask'); yield from side(lambda: A.tap('START')); yield from wait(lambda: S.pictures > 5); ok('the phone is in a window', S.pictures > 5); S.maximize(); yield .8; yield from shot('u4-see')
    r = mutter.Remote(); got = []; r.picture(False, got.append); r.start(); yield from wait(lambda: r.stream); a = S.pic.compute_bounds(S)[1]; pw, ph = S.size; z = min(a.get_width() / pw, a.get_height() / ph); x0, y0 = a.get_x() + (a.get_width() - pw * z) / 2, a.get_y() + (a.get_height() - ph * z) / 2 + 32   # the bar of the desktop
    def at(x, y): r.point(x0 + x * pw * z, y0 + y * ph * z)
    def click(x, y): at(x, y); yield .1; r.button(272, True); yield .06; r.button(272, False); yield .6
    sh('pm clear com.android.contacts'); sh('am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact'); yield 2; f = yield from side(lambda: A.find('First name')); 
    if f: x, y = (f['b'][0] + f['b'][2]) / 2 / 1080, (f['b'][1] + f['b'][3]) / 2 / 2340; sent = []; old = S.put; S.put = lambda *o: (sent.append(o), old(*o)); yield from click(x, y); r.sym(0xffe1, True); r.sym(0xffe1, False); yield .8; [r.text(c) for c in 'Hello world']; yield .5; r.sym(0xff08, True); r.sym(0xff08, False); yield 1; t = yield from side(A.tree); ok('mouse and keyboard work on the phone', any(n['text'] == 'Hello worl' for n in t), ([n['text'] for n in t if n['text']], [o for o in sent if o[0] in 'xk']))
    else: ok('contacts opened', False)
    S.get_clipboard().set(' pasted'); yield .3; r.sym(0xffe3, True); r.sym(ord('v'), True); r.sym(ord('v'), False); r.sym(0xffe3, False); yield 1; t = yield from side(A.tree); ok('Ctrl V', any('pasted' in n['text'] for n in t), [n['text'] for n in t if n['text']]); yield from shot('u5-typed'); sh('am force-stop com.android.settings; am start -a android.settings.SETTINGS'); yield 2; t = yield from side(A.tree); at(.5, .6); yield .1; [r.scroll(0, 10) for _ in range(4)]; yield 1.2; u = yield from side(A.tree); ok('mouse wheel', {n['text'] for n in t} != {n['text'] for n in u}); S.rec.set_active(True); yield .6; n = S.pictures; at(.5, .8); yield .1; r.button(272, True); yield .05
    for i in range(30): at(.5, .8 - i * .018); yield .016
    r.button(272, False); yield .8; n1 = S.pictures; S.rec.set_active(False); from knit import acts; import glob; yield 3; f = glob.glob(acts.films() + '/*.mp4'); q = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_entries', 'stream=codec_name,width,height,nb_read_frames,duration', '-of', 'csv=p=0', f[0]], capture_output=True, text=True) if f else None; ok('its screen as a film', q and not q.stderr and int(q.stdout.split(',')[-1]) > 5, (q, os.listdir(acts.films()))); print('   ', q and q.stdout, f)
    yield .1; ok(f'drag ({S.pictures - n} pictures)', S.pictures - n > 5); r.stop(); S.close(); yield 1; ok('closed: the phone stops showing itself', not W.live, W.live)
    W.pair(); yield 1; ok('pairing code is there', W.dialog and W.dialog.code.rows); yield from shot('u6-pair'); W.dialog.close(); yield .5; W.settings(); yield from shot('u7-settings'); W.set_default_size(360, 600); yield from shot('u8-small'); s = sh('logcat -d -s AndroidRuntime:E'); ok('no crash on the phone', 'FATAL' not in s, s[:900]); print(A.good, 'good', A.bad, 'bad'); app.quit()
app = w.Adw.Application(application_id='io.github.knit.Test')
def drive(a):
    a.hold(); s = story(a)
    def step():
        try: d = next(s)
        except StopIteration: return False
        except Exception: import traceback; traceback.print_exc(); a.quit(); return False
        GLib.timeout_add(int(d * 1000), step); return False
    step()
app.connect('activate', drive); app.run([])

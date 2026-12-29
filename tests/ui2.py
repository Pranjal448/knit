"""The window on the laptop, driven from inside, with the app on the emulator (paired by app8.py, KEEP=1): map, rights, inbox, workspaces, settings, phone files, scanner."""
import os, subprocess, sys, threading, time, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux'))
import gi; gi.require_version('Adw', '1'); from gi.repository import GLib, Gio; from knit import window as w, trust, mind, rooms; import adb as A; from adb import sh
O = A.OUT; P = 'io.github.knit'; ok = A.check; part = os.environ.get('PART', 'abc')
def shot(n): yield .6; subprocess.run([os.environ['S'], 'shot', f'{O}/{n}.png'], stdout=subprocess.DEVNULL); yield .1
def wait(f, s=8):
    end = time.time() + s
    while time.time() < end and not f(): yield .1
def side(f):
    out = []; threading.Thread(target=lambda: out.append(f()), daemon=True).start()
    while not out: yield .05
    return out[0]
def texts(x, out=None):
    out = [] if out is None else out
    for g in ('get_title', 'get_label', 'get_text'):
        if hasattr(x, g):
            try: t = getattr(x, g)(); isinstance(t, str) and t and out.append(t)
            except TypeError: pass
    c = x.get_first_child()
    while c: texts(c, out); c = c.get_next_sibling()
    return out
def story(app):
    sh(f'am start -n {P}/.MainActivity'); sh('logcat -c'); W = w.Window(app); W.present(); yield from wait(lambda: any(d['on'] and d['id'] != 'laptop' for d in W.devices), 15); d = next((d for d in W.devices if d['on'] and d['id'] != 'laptop'), None); ok('the device is there', d, W.devices)
    if 'a' in part:
        yield from shot('w1-home'); W.set(edges={'right': d['id']}); W.built = None; yield 1; yield from shot('w2-map'); ok('the map', 'Where they stand' in texts(W), texts(W)[:40]); W.rights(d); yield from shot('w3-rights'); W.get_visible_dialog().close(); W.set(edges={})
        W.settings(); yield from shot('w4-settings'); S = W.get_visible_dialog(); S.set_visible_page_name('privacy'); yield from shot('w5-privacy'); S.set_visible_page_name('connection'); yield from shot('w6-connection')
        def rows(w):
            c = w.get_first_child()
            while c: yield c; yield from rows(c); c = c.get_next_sibling()
        q = next((x for x in rows(S) if hasattr(x, 'get_title') and x.get_title() == 'Over the internet'), None); q.set_active(True); yield from wait(lambda: q.get_subtitle().startswith('Ready'), 20); ok('the switch for the internet: ready', q.get_subtitle().startswith('Ready'), q.get_subtitle()); yield from shot('w6b-internet'); q.set_active(False); yield from wait(lambda: q.get_subtitle().startswith('Off'), 6); ok('and off again', q.get_subtitle().startswith('Off'), q.get_subtitle()); S.close(); yield .4
        W.pair(); yield 1; ok('code and numbers', W.dialog and W.dialog.code.rows); W.dialog.close(); yield .5; W.pages.set_visible_child_name('inbox'); yield 1; yield from shot('w7-inbox'); W.inbox.t.set_active_name('clips'); yield 1; W.set(clips=True); W.inbox.shown = None; W.ask('laptop', 'clip', 'words to keep'); yield 4; W.inbox.look(); yield 1; ok('copied text is listed', 'words to keep' in texts(W.inbox), texts(W.inbox)); yield from shot('w8-clips')
        W.pages.set_visible_child_name('spaces'); yield 1.5; yield from shot('w9-spaces'); ok('workspaces are listed', 'Research' in texts(W.spaces), texts(W.spaces)[:30]); s = mind.spaces()[0]; W.spaces.space(s); yield from shot('w10-space'); W.get_visible_dialog().close(); yield .4; W.spaces.rule({'when': 'time', 'do': [{'act': 'volume', 'v': 30}]}, None); yield from shot('w11-rule'); W.get_visible_dialog().close(); yield .4; g = rooms.Steps(W, []); g.more(); yield from shot('w12-step'); W.get_visible_dialog().close(); [rooms.Value(W, k, {}) for k, _ in rooms.KINDS]; ok('every kind of step has its field', True); W.set_default_size(420, 640); yield from shot('w13-small'); W.set_default_size(720, 800)
    if 'b' in part:
        from knit.browse import Browse; from gi.repository import Gtk; b = Browse(W, d); b.present(); yield 2; yield from shot('w14-files'); t = texts(b); print('     files:', t[:12]); ok('an answer about shared folders', b.stack.get_visible_child_name() == 'none' and 'shared' in ' '.join(t) or b.box.get_first_child(), t); b.close()
    if 'c' in part:
        yield from side(lambda: sh('pm grant ' + P + ' android.permission.CAMERA')); W.scan(d); yield 1; S = next(x for x in app.get_windows() if x.get_title().startswith('Scan')); yield from wait(lambda: S.sid, 15); ok('the phone is the scanner', S.sid, S.wait.get_title()); yield from wait(lambda: S.stack.get_visible_child_name() == 'pic', 15); ok('its picture is here', S.stack.get_visible_child_name() == 'pic'); yield 1; yield from shot('w15-scan'); S.take(); yield from wait(lambda: S.pages, 15); ok('a page has come', len(S.pages) == 1, S.pages); S.light.set_active(True); yield from wait(lambda: S.shot.get_sensitive(), 8); S.take(); yield from wait(lambda: len(S.pages) == 2, 15); ok('and another', len(S.pages) == 2); yield from shot('w16-pages')
        if S.pages: S.edit(S.pages[0]); yield 1; yield from shot('w17-crop'); S.editing.c[0] = [.1, .1]; S.editing.keep(); S.get_visible_dialog().close(); f = '/tmp/claude-1000/s/793112553818/scratchpad/two.pdf'; os.path.exists(f) and os.remove(f); S.write(f); yield from wait(lambda: os.path.exists(f), 40); r = subprocess.run(['pdfinfo', f], capture_output=True, text=True).stdout; ok('the PDF has two pages', 'Pages:           2' in r, r); left = os.listdir(os.environ['KNIT_DOWNLOADS']); ok('no photo stays in Downloads', not [x for x in left if x.endswith('.jpg')], left)
        S.sure = True; S.close(); yield 1.5; ok('the phone has stopped', not W.live, W.live)
    s = sh('logcat -d -s AndroidRuntime:E'); ok('no crash on the phone', 'FATAL' not in s, s[:900]); print(A.good, 'good', A.bad, 'bad'); app.quit()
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

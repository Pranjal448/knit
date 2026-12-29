"""The page Connections and the pairing screens, driven from inside, with devices made of Python."""
import asyncio, os, subprocess, sys, threading, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux'))
from gi.repository import GLib; from knit import window as w, trust; from lender import Gear; OUT = os.path.dirname(os.environ['KNIT_DEAF']); good = bad = 0
def ok(t, y, i=''): global good, bad; good += bool(y); bad += not y; print('ok  ' if y else 'FAIL', t, '' if y else str(i)[:500], flush=True)
def shot(n): yield .5; subprocess.run([os.environ['S'], 'shot', f'{OUT}/{n}.png'], stdout=subprocess.DEVNULL); yield .1
def wait(f, s=8):
    end = time.time() + s
    while time.time() < end and not f(): yield .1
P = lambda i, k, n, main=False: {'id': i, 'kind': k, 'name': n, 'main': main}
loop = asyncio.new_event_loop(); threading.Thread(target=loop.run_forever, daemon=True).start(); far = lambda c: asyncio.run_coroutine_threadsafe(c, loop)
def every(x):
    yield x; c = x.get_first_child()
    while c: yield from every(c); c = c.get_next_sibling()
def labels(x): return [c.get_label() for c in every(x) if isinstance(c, w.Gtk.Label) and c.get_mapped()]
def press(x, name): b = next((c for c in every(x) if isinstance(c, w.Gtk.Button) and c.get_mapped() and (c.get_label() == name or c.get_tooltip_text() == name or name in labels(c))), None); b and b.emit('clicked'); return b
def story(app):
    W = w.Window(app); W.present(); W.maximize(); yield from wait(lambda: W.stack.get_visible_child_name() == 'empty'); yield from shot('p0-empty'); G = []
    for n, name, what, ports in ((1, 'Galaxy S24', 'phone', [P('mic:1', 'mic', 'Microphone', 1), P('mic:2', 'mic', 'USB microphone'), P('cam:0', 'cam', 'Back camera', 1), P('cam:1', 'cam', 'Front camera'), P('speaker:1', 'speaker', 'Loudspeaker', 1), P('speaker:2', 'speaker', 'Bluetooth earbuds'), P('show', 'show', 'x'), P('hands', 'hands', 'x')]), (2, 'Kitchen tablet', 'tablet', [P('mic:1', 'mic', 'Microphone', 1), P('cam:0', 'cam', 'Camera', 1), P('speaker:1', 'speaker', 'Loudspeaker', 1), P('show', 'show', 'x'), P('hands', 'hands', 'x')]), (3, 'Windows PC', 'browser', [P('mic:1', 'mic', 'Headset', 1), P('cam:0', 'cam', 'Webcam', 1), P('keys', 'keys', 'Keyboard', 1), P('mouse', 'mouse', 'Mouse', 1), P('speaker', 'speaker', 'Loudspeaker', 1), P('show', 'show', 'x')]), (4, 'Old ThinkPad', 'computer', [P('keys:1', 'keys', 'Built-in keyboard', 1), P('screen', 'screen', 'Its screen', 1), P('speaker:1', 'speaker', 'Built-in loudspeaker', 1), P('vcam', 'vcam', 'x'), P('hands', 'hands', 'x'), P('pad:1', 'pad', 'Xbox controller')])):
        if n == 1: press(W.empty, 'Add a device'); yield from wait(lambda: W.dialog and getattr(W.dialog, 'text', '')); yield from shot('p1-pair')
        else: W.pair(); yield from wait(lambda: W.dialog and W.dialog.text)
        g = Gear(n, ports); g.name = name; g.what = what; f = far(g.pair(W.dialog.text)); yield from wait(f.done); far(g.go()); G.append(g); yield from wait(lambda n=n: any(d['id'] == f'g{n}' and d['on'] for d in W.devices)); yield .3
    ok('four devices are listed', len(W.devices) == 5, W.devices); yield from shot('p2-devices'); W.pages.set_visible_child_name('plugs'); yield .5; l = labels(W.plugs); ok('groups and names', all(x in l for x in ('Cameras', 'Microphones', 'Webcam', 'Galaxy S24', 'Xbox controller')), l)
    b = next(c for c in every(W.plugs) if isinstance(c, w.Gtk.MenuButton) and 'USB microphone' in labels(c.get_ancestor(w.Adw.ActionRow))); b.popup(); yield .4; p = W.plugs.menu; l = labels(p); ok('the menu speaks plainly', 'Hear it from' in l and 'Kitchen tablet' in l and any(x.endswith('(this laptop)') for x in l), l); yield from shot('p3-menu'); q = press(p, 'Kitchen tablet'); ok('chosen', q); yield from wait(lambda: 'speaker:1' in G[1].got); yield .6; ok('it sounds there', G[1].got.get('speaker:1', {}).get('n', 0) > 10); l = labels(W.plugs); ok('and is written below it', 'Loudspeaker of Kitchen tablet' in l, l)
    far(G[2].tell()); W.plugs.plug({'from': ['g3', 'keys'], 'can': []}, {'to': ['g4', 'hands'], 'kind': 'hands'}); W.plugs.plug({'from': ['g3', 'mouse']}, {'to': ['g4', 'hands'], 'kind': 'hands'}); W.plugs.plug({'from': ['laptop', 'out']}, {'to': ['g1', 'speaker:2'], 'kind': 'speaker'}); W.plugs.plug({'from': ['g1', 'cam:0']}, {'to': ['laptop', 'vcam'], 'kind': 'vcam'}); yield 1.5; ok('the camera explains itself once', W.get_visible_dialog()); yield from shot('p4-camera'); d = W.get_visible_dialog(); d and press(d, 'Without it'); yield 1.5; ok('and goes on without', 'Camera for programs on ' + __import__('socket').gethostname() in labels(W.plugs), labels(W.plugs)); W.unmaximize(); W.set_default_size(620, 1000); yield from shot('p5-wired')
    x = press(W.plugs, 'Unplug: Loudspeaker of Kitchen tablet'); yield .8; ok('unplugged with the cross', x and not G[1].got['speaker:1']['on'])
    W.pair(); yield .6; press(W.dialog, 'Show how'); yield from wait(lambda: any('https://' in x for x in labels(W.dialog))); ok('address and digits for browsers', any('https://' in x for x in labels(W.dialog))); yield from shot('p6-browser'); W.dialog.close(); yield .5; W.plugs.join(); yield 2.2; yield from shot('p7-join'); W.plugs.joining.close(); W.set_default_size(360, 640); yield from shot('p8-small'); print(good, 'good', bad, 'bad'); app.quit()
app = w.Adw.Application(application_id='io.github.knit.Test')
def go(app):
    s = story(app)
    def step():
        try: GLib.timeout_add(int(next(s) * 1000), step)
        except StopIteration: pass
        except Exception: import traceback; traceback.print_exc(); app.quit()
        return False
    step()
app.connect('activate', go); app.run([])

"""The laptop's screens: which there are, and where an extra one stands."""
from gi.repository import Gio, GLib
DC = 'org.gnome.Mutter.DisplayConfig'; PATH = '/org/gnome/Mutter/DisplayConfig'; V = GLib.Variant
def call(how, args=None, b=None): return (b or Gio.bus_get_sync(Gio.BusType.SESSION)).call_sync(DC, PATH, DC, how, args, None, 0, 5000, None)
def state(b=None):
    serial, mons, logs, props = call('GetCurrentState', None, b).unpack(); real = props.get('layout-mode', 1) == 1; now = {}
    for m in mons: now[m[0][0]] = next((x for x in m[1] if x[6].get('is-current')), None), m
    out = []
    for x, y, s, t, first, c, _ in logs:
        mode, m = now[c[0][0]]
        if not mode: continue
        w, h = (mode[2], mode[1]) if t in (1, 3, 5, 7) else (mode[1], mode[2]); out.append({'plug': c[0][0], 'name': m[2].get('display-name') or c[0][0], 'x': x, 'y': y, 'w': round(w / s) if real else w, 'h': round(h / s) if real else h, 'scale': s, 'turn': t, 'first': first, 'virtual': m[0][1] == 'MetaVendor', 'mode': mode[0], 'modes': m[1], 'plugs': [z[0] for z in c]})
    return serial, out
def listing():
    try: _, l = state()
    except GLib.Error: return []
    return [{k: x[k] for k in ('plug', 'name', 'x', 'y', 'w', 'h', 'scale', 'first', 'virtual')} for x in l]
def spot(others, w, h, side):
    """Where the new screen goes; and by how much the others move, because the whole must begin at 0, 0."""
    x0, y0, x1, y1 = min(o['x'] for o in others), min(o['y'] for o in others), max(o['x'] + o['w'] for o in others), max(o['y'] + o['h'] for o in others)
    p = next((o for o in others if o['first']), others[0])
    if side == 'left': e = min((o for o in others if o['x'] == x0), key=lambda o: o['y']); return x0 - w, e['y']
    if side == 'top': e = min((o for o in others if o['y'] == y0), key=lambda o: o['x']); return e['x'], y0 - h
    if side == 'bottom': e = min((o for o in others if o['y'] + o['h'] == y1), key=lambda o: o['x']); return e['x'], y1
    e = min((o for o in others if o['x'] + o['w'] == x1), key=lambda o: o['y']); return x1, e['y']
def arrange(plug, side='right', scale=1.0, first=False, b=None):
    """Puts the screen `plug` beside the others. For this session only; GNOME's own settings stay as they are."""
    serial, l = state(b); me = next((x for x in l if x['plug'] == plug), None); others = [x for x in l if x['plug'] != plug]
    if not me or not others or any(len(x['plugs']) > 1 for x in l): return False
    mode = next(m for m in me['modes'] if m[0] == me['mode']); s = min(mode[5] or [1.0], key=lambda z: abs(z - float(scale or 1))); w, h = round(mode[1] / s), round(mode[2] / s); x, y = spot(others, w, h, side); dx, dy = -min(0, x, *(o['x'] for o in others)), -min(0, y, *(o['y'] for o in others)); mk = lambda o, x, y, s, f: (x + dx, y + dy, s, o['turn'], f, [(o['plug'], o['mode'], {})])
    conf = [mk(o, o['x'], o['y'], o['scale'], o['first'] and not first) for o in others] + [mk(me, x, y, s, bool(first))]
    call('ApplyMonitorsConfig', V('(uua(iiduba(ssa{sv}))a{sv})', (serial, 1, conf, {})), b); return True

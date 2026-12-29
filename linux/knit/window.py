"""The window on the laptop: all devices, what they are doing, and what can be done with them."""
import json, os, subprocess, sys, threading
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1');
# Only this computer's own graphics driver is loaded, not all ten: the window comes sooner, needs 100 MB less, and the Nvidia chip sleeps on. Taken back at once, so that programs started from here do not get it.
from gi.repository import GLib
if not os.environ.get('VK_LOADER_DRIVERS_SELECT'): os.environ['VK_LOADER_DRIVERS_SELECT'] = '*intel*'; GLib.timeout_add(2000, lambda: os.environ.pop('VK_LOADER_DRIVERS_SELECT', None) and False)
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from . import qr, trust
from .link import Link, send
from .rooms import Inbox, Spaces
from .plugs import Plugs
APP = 'io.github.knit.Knit'; ICON = {'laptop': 'computer-symbolic', 'tablet': 'tablet-symbolic', 'phone': 'phone-symbolic', 'computer': 'computer-symbolic', 'browser': 'web-browser-symbolic'}
CSS = '.qr{background:white;border-radius:18px;padding:18px;} .live{color:@accent_color;font-weight:600;} .drop{outline:3px dashed @accent_color;outline-offset:-3px;} .tool{padding:8px 4px;} .name{font-weight:700;font-size:1.15em;} .slot{border:2px dashed alpha(currentColor,.25);border-radius:12px;} .slot.full{border:2px solid @accent_color;} .desk{border-radius:12px;background:alpha(@accent_color,.14);padding:14px 22px;} .wired{background:alpha(@accent_color,.07);} .digits{font-size:2.6em;font-weight:700;letter-spacing:6px;}'
def button(text, do, icon=None, css=(), tip=None): b = Gtk.Button(css_classes=list(css)); b.set_child(Adw.ButtonContent(icon_name=icon, label=text)) if icon and text else b.set_icon_name(icon) if icon else b.set_label(text); tip and (b.set_tooltip_text(tip), b.update_property([Gtk.AccessibleProperty.LABEL], [tip])); b.connect('clicked', lambda *_: do()); return b
def words(t, *css, **k): return Gtk.Label(label=t, css_classes=list(css), wrap=True, xalign=k.pop('xalign', 0), **k)
def size(n): return next(f'{n / k:.{0 if n / k >= 10 else 1}f} {u}' for k, u in ((1e9, 'GB'), (1e6, 'MB'), (1e3, 'kB'), (1, 'bytes')) if n >= k or k == 1)
NETS = ('192.168.0.0/16', '10.0.0.0/8', '172.16.0.0/12')   # home networks and hotspots only
def firewall():
    """Is there one that keeps devices out? Its rules are not readable without the password, so what was done here is remembered."""
    try: return 'ENABLED=yes' in open('/etc/ufw/ufw.conf').read() and not trust.read('settings.json', {}).get('firewall')
    except OSError: return False
def let_in():
    p = trust.PORT; ok = subprocess.run(['pkexec', 'sh', '-c', 'set -e; ' + '; '.join(f'ufw allow proto {k} from {n} to any port {q} comment Knit' for n in NETS for k, q in (('tcp', p), ('udp', p + 1)))], capture_output=True).returncode == 0
    if ok: trust.write('settings.json', json.dumps({**trust.read('settings.json', {}), 'firewall': True}))
    return ok
class Code(Gtk.Picture):
    """Black on white, so that every camera reads it."""
    def __init__(self): super().__init__(halign=Gtk.Align.CENTER, can_shrink=False, css_classes=['qr']); self.rows = []; self.update_property([Gtk.AccessibleProperty.LABEL], ['Pairing code']); self.set_size_request(320, 320)
    def show(self, text): self.rows = qr.make(text); n = len(self.rows); z = max(3, 300 // n); d = b''.join(b''.join((b'\0\0\0' if x else b'\xff\xff\xff') * z for x in row) * z for row in self.rows); self.set_paintable(Gdk.MemoryTexture.new(n * z, n * z, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(d), n * z * 3))
class Window(Adw.ApplicationWindow):
    def __init__(self, app, files=()):
        super().__init__(application=app, title='Knit', default_width=860, default_height=820); self.l = None; self.scenes = []; self.devices = []; self.jobs = []; self.live = []; self.camera_there = False; self.filming = False; self.pause = False; self.n = 0; self.carry = None; self.far = []; self.asks = {}; self.cards = {}; self.rows = {}; self.built = None; self.dialog = None; self.near = None; self.files = list(files); self.tries = 0; self.heard = set(); self.to_answer = None
        p = Gtk.CssProvider(); p.load_from_string(CSS); Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, 600); head = Adw.HeaderBar(); self.add = button(None, self.pair, 'list-add-symbolic', tip='Add a device'); head.pack_start(self.add); self.film = button(None, lambda: self.ask('laptop', 'film', {'on': not self.filming}), 'media-record-symbolic', tip='Record this screen'); head.pack_start(self.film); head.pack_end(button(None, self.settings, 'open-menu-symbolic', tip='Settings')); self.stop = button(None, self.cut, 'process-stop-symbolic', tip='Stop everything and pause'); head.pack_end(self.stop)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=14, margin_bottom=20, margin_start=14, margin_end=14); self.pages = Adw.ViewStack(); roll = lambda w: Gtk.ScrolledWindow(child=Adw.Clamp(child=w, maximum_size=680), hscrollbar_policy=Gtk.PolicyType.NEVER); self.inbox, self.spaces, self.plugs = Inbox(self), Spaces(self), Plugs(self)
        for w, n, t, i in ((self.box, 'devices', 'Devices', 'phone-symbolic'), (self.plugs, 'plugs', 'Connections', 'network-workgroup-symbolic'), (self.inbox, 'inbox', 'Inbox', 'mail-inbox-symbolic'), (self.spaces, 'spaces', 'Workspaces', 'view-grid-symbolic')): self.pages.add_titled_with_icon(roll(w), n, t, i)
        self.pages.connect('notify::visible-child-name', lambda *_: self.turn()); head.set_title_widget(Adw.ViewSwitcher(stack=self.pages, policy=Adw.ViewSwitcherPolicy.WIDE)); self.stack = Gtk.Stack(); self.stack.add_named(self.pages, 'list')
        self.empty = Adw.StatusPage(icon_name=APP, title='Connect your devices', description='Phones, tablets, computers, a TV: what is plugged into one works on the others. Send files, control each other, use a phone as touchpad, microphone, camera or extra screen.'); self.empty.set_child(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)); [self.empty.get_child().append(x) for x in (button('Add a device', self.pair, css=['pill', 'suggested-action']), button('Join another computer', self.plugs.join, css=['pill']))]; self.empty.get_child().set_halign(Gtk.Align.CENTER); self.stack.add_named(self.empty, 'empty'); self.off = Adw.StatusPage(icon_name='network-offline-symbolic', title='Starting…'); self.stack.add_named(self.off, 'off'); self.stack.set_visible_child_name('off')
        self.banner = Adw.Banner(title='Paused: no device can look, listen or steer.', button_label='Go on'); self.banner.connect('button-clicked', lambda *_: self.l and self.l.put({'t': 'pause', 'on': False})); self.toast = Adw.ToastOverlay(child=self.stack); v = Adw.ToolbarView(content=self.toast); v.add_top_bar(head); v.add_top_bar(self.banner); self.set_content(v); self.connect('close-request', lambda *_: self.l and self.l.close() and False); self.join()
    def say(self, t): t and self.toast.add_toast(Adw.Toast(title=GLib.markup_escape_text(t), timeout=4)); return False
    # the hub
    def join(self):
        try: self.l = Link({'ch': 'main'}, self.said, None, self.lost); self.tries = 0
        except OSError:
            self.l = None; self.tries += 1
            if self.tries == 1: subprocess.run(['systemctl', '--user', 'start', 'knit.service'], capture_output=True) if not os.environ.get('KNIT_SOCKET') else None
            if self.tries > 6: self.off.set_title('The background part does not start'); self.off.set_description('In a terminal, this says why:\njournalctl --user -u knit.service')
            GLib.timeout_add(700 if self.tries < 8 else 3000, self.join)
        return False
    def lost(self): self.l = None; self.built = None; self.stack.set_visible_child_name('off'); self.off.set_title('Starting…'); GLib.timeout_add(600, self.join)
    def ask(self, to, act, v=None, then=None, data=None, **k):
        """then(ok, words) or data(ok, words, what was asked for)."""
        if not self.l: return
        self.n += 1; self.asks[self.n] = data or (lambda ok, s, d, f=then or (lambda ok, s: self.say(s)): f(ok, s)); self.l.put({'t': 'do', 'to': to, 'act': act, 'v': v, 'n': self.n, **k})
    def set(self, **k): trust.settle(**k); self.l and self.l.put({'t': 'fresh'})
    def cut(self): self.l and self.l.put({'t': 'cut'})
    def said(self, m):
        t = m.get('t')
        if t == 'done': f = self.asks.pop(m.get('n'), None); f and f(m['ok'], m['say'], m.get('d'))
        elif t == 'invite' and self.dialog: self.dialog.code.show(m['v']); self.dialog.text = m['v']
        elif t == 'inviteweb' and self.dialog and getattr(self.dialog, 'web', None): self.dialog.web(m['v'])
        elif t == 'near': self.compare(m)
        elif t == 'nearoff': self.near and self.near.i == m.get('id') and self.near.force_close()
        elif t == 'paired':
            if self.near: self.near.force_close()
            if self.dialog: self.dialog.done = True; self.dialog.close()
            self.say('Paired. The device is connected in a moment.')
        elif t in ('box', 'note', 'clips'): self.pages.get_visible_child_name() == 'inbox' and self.inbox.look()
        elif t == 'all':
            self.scenes = m.get('scenes') or []; self.devices, self.jobs, self.live, self.far, self.camera_there, self.filming, self.pause = m['devices'], m['jobs'], m['live'], m.get('far') or [], m['camera'], m.get('filming'), m.get('pause'); self.banner.set_revealed(bool(self.pause)); self.stop.set_visible(bool(self.live)); self.film.set_tooltip_text('Stop recording' if self.filming else 'Record this screen'); self.film.set_css_classes(['error'] if self.filming else []); self.fresh()
            if self.to_answer: n, self.to_answer = self.to_answer, None; self.reply(n)
        for f in list(self.heard): f(m)
    def turn(self): n = self.pages.get_visible_child_name(); self.inbox.look() if n == 'inbox' else self.spaces.look() if n == 'spaces' else self.plugs.look() if n == 'plugs' else None
    def reply(self, n):
        """An answer to a message on the phone, from the button of the notification."""
        def got(ok, s, d): e = next((x for x in d or [] if x['n'] == n), None); self.inbox.answer(e) if e else self.say('The message is not there any more.')
        self.ask('laptop', 'notes', {}, data=got)
    # the list
    def fresh(self):
        others = [d for d in self.devices if d['id'] != 'laptop']; there = bool(others or self.plugs.up); self.stack.set_visible_child_name('list' if there else 'empty'); self.add.set_visible(there); key = [(d['id'], d['name'], d['on'], bool(d['state'].get('hands'))) for d in others] + [(x['path'], x['free'] >> 24) for x in self.drives()] + [x['id'] for x in self.far] + [j['id'] for j in self.jobs] + [(x['key'], x['text']) for x in self.live] + [(x['id'], x['name'], x['words'], x['on']) for x in self.scenes]
        if key != self.built: self.built = key; self.build(others)
        for d in others:
            s, c = d['state'], self.cards.get(d['id'])
            if c: l = [f'Battery {s["battery"]} %' + (', charging' if s.get('charging') else '')] if s.get('battery', -1) >= 0 else []; l += [f'{size(s["free"])} free'] if s.get('free') else []; l += [f'Volume {s["volume"]} %'] if 'volume' in s else []; l += [f'plays {s["media"]["title"]}' if (s.get('media') or {}).get('title') else 'plays music'] if s.get('music') else []; l += [f'{d["way"]}' + (f', {d["delay"]} ms' if d.get('delay') is not None else '')] if d.get('way') else []; c.info.set_label('  ·  '.join(l) if d['on'] else 'Not connected. Open Knit on it.')
        for j in self.jobs:
            r = self.rows.get(j['id'])
            if r: f = j['done'] / max(1, j['size']); r.bar.set_fraction(1 if j['state'] == 'ok' else min(1, f)); r.text.set_label({'on': f'{100 * f:.0f} % of {size(j["size"])}', 'ok': 'Done', 'bad': j.get('say') or 'Not sent'}[j['state']]); r.open.set_visible(j['state'] == 'ok' and bool(j.get('path'))); r.stop.set_visible(j['state'] == 'on'); r.path = j.get('path')
        if self.files and any(d['on'] for d in others): self.choose()
    def build(self, others):
        while (c := self.box.get_first_child()): self.box.remove(c)
        self.cards = {}; self.rows = {}
        if self.live:
            g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
            for x in self.live:
                r = Adw.ActionRow(title=GLib.markup_escape_text(x['text'])); r.add_prefix(Gtk.Image(icon_name={'mic': 'audio-input-microphone-symbolic', 'cam': 'camera-web-symbolic', 'sound': 'audio-speakers-symbolic', 'film': 'media-record-symbolic', 'term': 'utilities-terminal-symbolic'}.get(x['kind'], 'video-display-symbolic'), css_classes=['live'])); x['kind'] == 'cam' and x.get('who') and r.add_suffix(self.lens(x['who'])); b = button(None, lambda k=x['key']: self.l and self.l.put({'t': 'end', 'key': k}), 'process-stop-symbolic', ['flat'], 'Stop: ' + x['text']); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); g.append(r)
            self.box.append(g)
        for d in others: self.box.append(self.card(d))
        self.box.append(self.together(others))
        hand = [d for d in others if d['what'] in ('phone', 'tablet')]
        if hand: self.box.append(self.map(hand))
        if self.drives():
            self.box.append(words('Drives in this laptop', 'heading', margin_start=4)); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
            for x in self.drives():
                r = Adw.ActionRow(title=GLib.markup_escape_text(x['name']), subtitle=f'{size(x["free"])} free of {size(x["space"])}. Your devices can open it too'); r.add_prefix(Gtk.Image(icon_name='drive-removable-media-symbolic')); r.add_suffix(button(None, lambda x=x: subprocess.Popen(['xdg-open', x['path']]), 'folder-open-symbolic', ['flat'], 'Open')); r.add_suffix(button(None, lambda x=x: self.ask('laptop', 'eject', {'path': x['path']}), 'media-eject-symbolic', ['flat'], 'Take it out safely')); g.append(r)
            self.box.append(g)
        if self.far:
            self.box.append(words('Storage there', 'heading', margin_start=4)); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
            for x in self.far: r = Adw.ActionRow(title=GLib.markup_escape_text(x['name']), subtitle='Its folders and drives, if it shares them', activatable=True); r.add_prefix(Gtk.Image(icon_name='phone-symbolic' if x['what'] in ('phone', 'tablet') else 'computer-symbolic')); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); r.connect('activated', lambda _, x=x: self.browse(x)); g.append(r)
            self.box.append(g)
        if self.jobs:
            self.box.append(words('Files', 'heading', margin_start=4)); g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
            for j in reversed(self.jobs): r = Gtk.Box(spacing=10, margin_start=14, margin_end=8, margin_top=8, margin_bottom=8); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True, valign=Gtk.Align.CENTER); n = Gtk.Label(label=j['name'], xalign=0, ellipsize=3); r.bar = Gtk.ProgressBar(); r.text = words('', 'caption', 'dim-label'); [v.append(x) for x in (n, r.bar, r.text)]; r.append(v); r.open = button(None, lambda r=r: self.open(r.path), 'folder-open-symbolic', ['flat'], 'Show in folder'); r.stop = button(None, lambda i=j['id']: self.l.put({'t': 'stop', 'id': i}), 'process-stop-symbolic', ['flat'], 'Stop'); r.append(r.open); r.append(r.stop); self.rows[j['id']] = r; g.append(r)
            self.box.append(g)
        if others: self.box.append(words('Files can also be dropped onto a device. What arrives is in your Downloads folder.', 'dim-label', 'caption', margin_start=4))
    # several devices as one
    def together(self, others):
        g = Adw.PreferencesGroup(title='Use them together', description='The programs of one device, the screen of another, the mouse of a third: chosen once, started with one press.'); g.set_header_suffix(button('Add', lambda: self.scene({'of': 'laptop'}), 'list-add-symbolic', ['flat']))
        for s in self.scenes:
            r = Adw.ActionRow(title=GLib.markup_escape_text(s['name']), subtitle=GLib.markup_escape_text(s['words'])); w = Gtk.Switch(active=s['on'], valign=Gtk.Align.CENTER, tooltip_text=s['name']); w.connect('state-set', lambda w, v, s=s: self.ask('laptop', 'scene' if v else 'sceneoff', s['id']) and False); r.add_suffix(button(None, lambda s=s: self.scene(dict(s)), 'emblem-system-symbolic', ['flat'], 'Change')); r.add_suffix(w); g.add(r)
        return g
    def scene(self, s):
        x = Adw.Dialog(title='Use them together', content_width=500, content_height=680); p = Adw.PreferencesPage(); all = self.devices; ids = [d['id'] for d in all]; names = [d['name'] for d in all]; more = []
        name = Adw.EntryRow(title='Name, for example Coding', text=s.get('name') or ''); g = Adw.PreferencesGroup(); g.add(name); of = Adw.ComboRow(title='What do you want to use?', model=Gtk.StringList.new(names)); of.set_selected(ids.index(s['of']) if s.get('of') in ids else 0); g.add(of); p.add(g)
        def put(key, i, on): l = [q for q in s.get(key) or [] if q != i]; s[key] = l + [i] if on else l
        def fill(*_):
            [p.remove(q) for q in more]; more.clear(); i = s['of'] = ids[of.get_selected()]; lap = i == 'laptop'
            for key, title, l in (('screen', 'See it and touch it on', all), ('mouse', 'Mouse and keyboard', [d for d in all if d['what'] in ('phone', 'tablet')] if lap else [])):
                l = [d for d in l if d['id'] != i]
                if not l: continue
                h = Adw.PreferencesGroup(title=title); more.append(h); p.add(h)
                for d in l: w = Adw.SwitchRow(title=GLib.markup_escape_text(d['name']), active=d['id'] in (s.get(key) or [])); w.connect('notify::active', lambda w, _, d=d, key=key: put(key, d['id'], w.get_active())); h.add(w)
            h = Adw.PreferencesGroup(); more.append(h); p.add(h); o = [d for d in all if d['id'] != i]
            for key, title in (('sound', 'Hear it from'), ('mic', 'Speak into'))[:2 if lap else 1]: c = Adw.ComboRow(title=title, model=Gtk.StringList.new(['Nothing changes', *(d['name'] for d in o)])); c.set_selected(next((n + 1 for n, d in enumerate(o) if d['id'] == s.get(key)), 0)); c.connect('notify::selected', lambda c, _, key=key: s.__setitem__(key, o[c.get_selected() - 1]['id'] if c.get_selected() else '')); h.add(c)
        fill(); of.connect('notify::selected', fill); b = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False); b.pack_start(button('Cancel', x.close)); s.get('id') and b.pack_start(button('Remove', lambda: (self.ask('laptop', 'scenedrop', s['id']), x.close()), css=['destructive-action'])); t = Adw.ToastOverlay(child=p)
        def keep(): s['name'] = name.get_text(); self.ask('laptop', 'sceneset', s, lambda ok, w: x.close() if ok else t.add_toast(Adw.Toast(title=w)))
        b.pack_end(button('Keep', keep, css=['suggested-action'])); v = Adw.ToolbarView(content=t); v.add_top_bar(b); x.set_child(v); x.present(self)
    def drives(self): return next((d['state'].get('drives') or [] for d in self.devices if d['id'] == 'laptop'), [])
    def lens(self, i):
        """Light, zoom and side of the phone that is the camera now."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=8, margin_bottom=8, margin_start=8, margin_end=8, width_request=230); put = lambda **k: self.ask(i, 'camset', k); g = Gtk.Box(homogeneous=True, spacing=6); g.append(button('Front', lambda: put(front=True))); g.append(button('Back', lambda: put(front=False))); b.append(g)
        for t, k in (('Light', 'torch'), ('Mirrored', 'mirror'), ('Blur behind me', 'blur')): r = Gtk.Box(); r.append(Gtk.Label(label=t, xalign=0, hexpand=True)); w = Gtk.Switch(); w.connect('notify::active', lambda w, _, k=k: put(**{k: w.get_active()})); r.append(w); b.append(r)
        b.append(Gtk.Label(label='Zoom', xalign=0)); z = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 5, .1); z.connect('value-changed', lambda z: put(zoom=round(z.get_value(), 1))); b.append(z); return Gtk.MenuButton(icon_name='emblem-system-symbolic', popover=Gtk.Popover(child=b), css_classes=['flat'], valign=Gtk.Align.CENTER, tooltip_text='Camera: light, zoom, side')
    def map(self, others):
        """Where the devices stand around this screen: the mouse walks over that edge."""
        g = Gtk.Grid(row_spacing=8, column_spacing=8, halign=Gtk.Align.CENTER, margin_top=4, margin_bottom=14); e = trust.setting('edges') or {}; mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['desk'], valign=Gtk.Align.CENTER, spacing=4); mid.append(Gtk.Image(icon_name='computer-symbolic', pixel_size=36)); mid.append(Gtk.Label(label='This laptop', css_classes=['caption'])); g.attach(mid, 1, 1, 1, 1)
        def put(side, i): n = {s: d for s, d in (trust.setting('edges') or {}).items() if d != i and s != side}; i and n.__setitem__(side, i); self.set(edges=n); self.built = None; self.fresh()
        for side, t, x, y in (('left', 'Left', 0, 1), ('right', 'Right', 2, 1), ('top', 'Above', 1, 0), ('bottom', 'Below', 1, 2)):
            d = next((d for d in others if d['id'] == e.get(side)), None); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); d and b.append(Gtk.Image(icon_name=ICON.get(d['what'], ICON['phone']), pixel_size=24)); b.append(Gtk.Label(label=d['name'] if d else t, css_classes=['caption'], ellipsize=3, max_width_chars=16)); m, a = Gio.Menu(), Gio.SimpleActionGroup()
            for n, o in enumerate([*others, None]): q = Gio.SimpleAction(name=f'd{n}'); q.connect('activate', lambda *_, o=o, side=side: put(side, o and o['id'])); a.add_action(q); m.append(o['name'] if o else 'Nothing here', f'm.d{n}')
            s = Gtk.MenuButton(child=b, menu_model=m, css_classes=['flat', 'slot'] + (['full'] if d else []), width_request=150, height_request=64, tooltip_text=f'{t}: ' + (d['name'] if d else 'nothing')); s.update_property([Gtk.AccessibleProperty.LABEL], [f'{t}: ' + (d['name'] if d else 'nothing')]); s.insert_action_group('m', a); c = Gtk.DropTarget.new(str, Gdk.DragAction.MOVE); c.connect('drop', lambda _, i, *a, side=side: (i in [o['id'] for o in others] and put(side, i)) or True); s.add_controller(c)
            if d: f = Gtk.DragSource(actions=Gdk.DragAction.MOVE); f.connect('prepare', lambda *_, i=d['id']: Gdk.ContentProvider.new_for_value(i)); s.add_controller(f)
            g.attach(s, x, y, 1, 1)
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['card'], spacing=4); c.append(words('Where they stand', 'name', margin_start=16, margin_top=12)); deaf = [d['name'] for d in others if d['id'] in e.values() and d['on'] and not d['state'].get('hands')]; c.append(words('Push the mouse over that edge of the screen and it goes on there, with the keyboard. Drag a device by its picture, or press a place.' if not deaf else f'{", ".join(deaf)}: first allow it there. In Knit on the device: Settings, "Let my devices control this one".', 'dim-label', 'caption', margin_start=16, margin_end=16)); c.append(g); return c
    def card(self, d):
        i, on = d['id'], d['on']; c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['card'], spacing=6); h = Gtk.Box(spacing=12, margin_start=16, margin_end=8, margin_top=12); pic = Gtk.Image(icon_name=ICON.get(d['what'], ICON['phone']), pixel_size=28); f = Gtk.DragSource(actions=Gdk.DragAction.MOVE); f.connect('prepare', lambda *_: Gdk.ContentProvider.new_for_value(i)); pic.add_controller(f); h.append(pic); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True); v.append(Gtk.Label(label=d['name'], xalign=0, ellipsize=3, css_classes=['name'])); c.info = words('', 'dim-label', 'caption'); v.append(c.info); h.append(v); m = Gio.Menu(); a = Gio.SimpleActionGroup()
        def item(menu, name, text, f): x = Gio.SimpleAction(name=name); x.connect('activate', lambda *_: f()); a.add_action(x); menu.append(text, 'c.' + name)
        if on and d['what'] in ('computer', 'browser'): one = Gio.Menu(); item(one, 'show', 'Show the laptop on it', lambda: self.ask('laptop', 'plug', {'from': ['laptop', 'screen'], 'to': [i, 'show']})); item(one, 'off', 'Disconnect now', lambda: self.l and self.l.put({'t': 'off', 'id': i})); m.append_section(None, one)
        elif on: one = Gio.Menu(); item(one, 'show', 'Show the laptop on it', lambda: self.ask(i, 'view', 'screen')); item(one, 'quiet', 'Stop ringing', lambda: self.ask(i, 'quiet')); item(one, 'lock', 'Lock it', lambda: self.ask(i, 'lock')); item(one, 'play', 'Play or pause its music', lambda: self.ask(i, 'media', 'play')); item(one, 'afar', 'Use it from afar…', lambda: self.afar(d)); item(one, 'message', 'Send a message…', lambda: self.message(d)); item(one, 'off', 'Disconnect now', lambda: self.l and self.l.put({'t': 'off', 'id': i})); m.append_section(None, one)
        two = Gio.Menu(); item(two, 'rights', 'What it may do…', lambda: self.rights(d)); item(two, 'rename', 'Rename…', lambda: self.rename(d)); item(two, 'forget', 'Forget this device…', lambda: self.forget(d)); m.append_section(None, two); mb = Gtk.MenuButton(icon_name='view-more-symbolic', menu_model=m, css_classes=['flat'], valign=Gtk.Align.CENTER, tooltip_text='More'); h.append(mb); c.insert_action_group('c', a); c.append(h); g = Gtk.Box(homogeneous=True, spacing=2, margin_start=8, margin_end=8, margin_bottom=12)
        for icon, t, f in (('video-display-symbolic', 'Control', lambda: self.see(d)), ('document-send-symbolic', 'Send files', lambda: self.pick(i)), ('folder-symbolic', 'Its files', lambda: self.browse(d)), ('edit-paste-symbolic', 'Send text', lambda: self.clip(i)), ('view-dual-symbolic', 'Extra screen', lambda: self.ask(i, 'view', 'extra')), ('scanner-symbolic', 'Scan', lambda: self.scan(d)), ('alarm-symbolic', 'Find it', lambda: self.ask(i, 'ring')), ('network-workgroup-symbolic', 'Connections', lambda: self.pages.set_visible_child_name('plugs'))):
            if t == 'Connections' if d['what'] in ('phone', 'tablet') else t not in {'computer': ('Control', 'Send files', 'Connections'), 'browser': ('Connections',)}.get(d['what'], ()): continue
            b = Gtk.Button(css_classes=['flat', 'tool'], sensitive=on); x = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); x.append(Gtk.Image(icon_name=icon, pixel_size=20)); x.append(Gtk.Label(label=t, css_classes=['caption'], ellipsize=3)); b.set_child(x); b.connect('clicked', lambda _, f=f: f()); g.append(b)
        c.append(g); t = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); t.connect('drop', lambda _, x, *a: self.go(i, [f.get_path() for f in x.get_files() if f.get_path()]) or True); t.connect('enter', lambda *_: (c.add_css_class('drop'), Gdk.DragAction.COPY)[1]); t.connect('leave', lambda *_: c.remove_css_class('drop')); on and c.add_controller(t); self.cards[i] = c; return c
    # what can be done
    def see(self, d): from .see import See; See(self.get_application(), d, self.ask).present()
    def browse(self, d): from .browse import Browse; Browse(self, d).present()
    def scan(self, d): from .scan import Scan; Scan(self, d).present()
    def pick(self, i):
        def got(x, r):
            try: self.go(i, [f.get_path() for f in x.open_multiple_finish(r) if f.get_path()])
            except GLib.Error: pass
        Gtk.FileDialog(title='Send files').open_multiple(self, None, got)
    def go(self, i, paths, **more):
        if paths: threading.Thread(target=send, args=(i, paths, lambda ok, s: GLib.idle_add(self.say, s)), kwargs=more, daemon=True).start(); self.say('Sending…' if len(paths) == 1 else f'Sending {len(paths)} files…')
    def choose(self):
        f, self.files = self.files, []; on = [d for d in self.devices if d['id'] != 'laptop' and d['on']]
        if len(on) == 1: return self.go(on[0]['id'], f)
        a = Adw.AlertDialog(heading='Send to', body=os.path.basename(f[0]) if len(f) == 1 else f'{len(f)} files'); [a.add_response(d['id'], d['name']) for d in on]; a.add_response('no', 'Cancel'); a.set_close_response('no'); a.set_prefer_wide_layout(False); a.connect('response', lambda _, r: r != 'no' and self.go(r, f)); a.present(self)
    def open(self, path):
        try: Gio.bus_get_sync(Gio.BusType.SESSION).call_sync('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems', GLib.Variant('(ass)', ([GLib.filename_to_uri(path)], '')), None, 0, 3000, None)
        except GLib.Error: self.say('In ' + os.path.dirname(path))
    def clip(self, i):
        a = Adw.AlertDialog(heading='Send text'); t = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=10, bottom_margin=10, left_margin=10, right_margin=10, accepts_tab=False); s = Gtk.ScrolledWindow(child=t, min_content_height=130, css_classes=['card']); a.set_extra_child(s)
        def got(c, r):
            try: x = c.read_text_finish(r)
            except GLib.Error: return
            x and t.get_buffer().set_text(x[:200000])
        self.get_clipboard().read_text_async(None, got); [a.add_response(*x) for x in (('no', 'Cancel'), ('link', 'Open as a link'), ('clip', 'To its clipboard'))]; a.set_response_appearance('clip', Adw.ResponseAppearance.SUGGESTED); a.set_default_response('clip'); a.set_close_response('no')
        def done(_, r): b = t.get_buffer(); x = b.get_text(*b.get_bounds(), False); r != 'no' and x.strip() and self.ask(i, r, x.strip() if r == 'link' else x)
        a.connect('response', done); a.present(self)
    def rename(self, d): a = Adw.AlertDialog(heading='Name of the device'); e = Gtk.Entry(text=d['name'], activates_default=True); a.set_extra_child(e); a.add_response('no', 'Cancel'); a.add_response('yes', 'Keep'); a.set_default_response('yes'); a.connect('response', lambda _, r: r == 'yes' and e.get_text().strip() and self.l and self.l.put({'t': 'rename', 'id': d['id'], 'name': e.get_text().strip()})); a.present(self)
    def forget(self, d): a = Adw.AlertDialog(heading=f'Forget {d["name"]}?', body='It can no longer connect. To use it again, pair it anew.'); a.add_response('no', 'Cancel'); a.add_response('yes', 'Forget'); a.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE); a.connect('response', lambda _, r: r == 'yes' and self.l and self.l.put({'t': 'forget', 'id': d['id']})); a.present(self)
    def message(self, d): a = Adw.AlertDialog(heading=f'Message to {d["name"]}'); e = Gtk.Entry(activates_default=True, placeholder_text='It appears as a notification'); a.set_extra_child(e); a.add_response('no', 'Cancel'); a.add_response('yes', 'Send'); a.set_default_response('yes'); a.connect('response', lambda _, r: r == 'yes' and e.get_text().strip() and self.ask(d['id'], 'say', e.get_text().strip())); a.present(self)
    def rights(self, d):
        """Each thing: always, after a question, or never. It counts at once."""
        x = Adw.PreferencesDialog(title=d['name'], content_width=520); p = Adw.PreferencesPage(); g = Adw.PreferencesGroup(title='What it may do on this laptop', description='"Ask" shows a notification here. The answer counts for ten minutes.'); p.add(g); now = next((q for q in self.devices if q['id'] == d['id']), d).get('rights', {}); ways = ['yes', 'ask', 'no']
        for r, (t, first) in trust.RIGHTS.items(): c = Adw.ComboRow(title=t, model=Gtk.StringList.new(['Yes', 'Ask', 'No'])); c.set_selected(ways.index(now.get(r, first))); c.connect('notify::selected', lambda c, _, r=r: self.l and self.l.put({'t': 'right', 'id': d['id'], 'right': r, 'v': ways[c.get_selected()]})); g.add(c)
        e = {'side': 'right', 'scale': 1.0, 'first': False, **((trust.setting('extra') or {}).get(d['id']) or {})}; keep = lambda **k: (e.update(k), trust.settle(extra={**(trust.setting('extra') or {}), d['id']: e})); g = Adw.PreferencesGroup(title='As an extra screen', description='Used when the laptop or a workspace starts it. It counts from the next time.'); p.add(g); sides = ['left', 'right', 'top', 'bottom']; c = Adw.ComboRow(title='Where it stands', model=Gtk.StringList.new(['Left', 'Right', 'Above', 'Below'])); c.set_selected(sides.index(e['side'])); c.connect('notify::selected', lambda c, _: keep(side=sides[c.get_selected()])); g.add(c)
        sc = [1.0, 1.25, 1.5, 2.0]; c = Adw.ComboRow(title='Size of text and windows on it', model=Gtk.StringList.new(['100 %', '125 %', '150 %', '200 %'])); c.set_selected(min(range(4), key=lambda i: abs(sc[i] - e['scale']))); c.connect('notify::selected', lambda c, _: keep(scale=sc[c.get_selected()])); g.add(c); c = Adw.SwitchRow(title='As the main screen', subtitle='New windows open there', active=e['first']); c.connect('notify::active', lambda c, _: keep(first=c.get_active())); g.add(c); x.add(p); x.present(self)
    def afar(self, d):
        """A phone that lies somewhere else: set up once, with the code that it shows."""
        x = Adw.Dialog(title='Use it from afar', content_width=480); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=8, margin_bottom=20, margin_start=24, margin_end=24); r = next((q['state'].get('reach') for q in self.devices if q['id'] == d['id']), 0); v = Adw.ToolbarView(content=b); v.add_top_bar(Adw.HeaderBar()); x.set_child(v)
        if r: b.append(words(f'{d["name"]} is ready. ' + ('Press "Control" and its screen opens without a tap there.' if r == 2 else 'Now choose there who may use it: Knit, Settings, "When I am not near it".') + '\n\nAfter the phone was restarted: switch on "Wireless debugging" there again, in the same Wi-Fi. The rest goes by itself.')); x.present(self); return
        b.append(words(f'Then you can open the screen of {d["name"]}, play and hear on it while it lies in another room or at home. Set it up once, with the phone in your hand and in this Wi-Fi.')); b.append(words('1.  On the phone: Settings, About phone, tap "Build number" seven times.\n2.  Settings, System, Developer options: switch on "Wireless debugging" and open it.\n3.  Switch on "USB debugging" too and leave it on: without it, this ends as soon as the phone leaves the Wi-Fi.\n4.  In "Wireless debugging", tap "Pair device with pairing code" and leave that open.\n5.  Type the six digits here.')); g = Adw.PreferencesGroup(); code = Adw.EntryRow(title='Six digits'); at = Adw.EntryRow(title='Address, only if the phone is not found'); g.add(code); g.add(at); b.append(g); say = words('', 'dim-label'); say.set_visible(False); b.append(say)
        def go(code='', at=''):
            [y.set_sensitive(False) for y in (yes, cable)]; say.set_visible(True); say.set_label('Looking for the phone…'); self.n += 1; self.asks[self.n] = done; self.l and self.l.put({'t': 'afar', 'id': d['id'], 'code': code, 'at': at, 'n': self.n})
        def done(ok, s, _): [y.set_sensitive(True) for y in (yes, cable)]; say.set_label(s); ok and [y.set_visible(False) for y in (g, yes, cable)]; return False
        yes = button('Set it up', lambda: go(code.get_text(), at.get_text()), css=['pill', 'suggested-action']); cable = button('It is plugged in with a cable', lambda: go(), css=['flat']); [(y.set_halign(Gtk.Align.CENTER), b.append(y)) for y in (yes, cable)]; code.connect('entry-activated', lambda *_: go(code.get_text(), at.get_text()))
        b.append(words('This option is meant for developers and gives strong rights. Knit uses it only for the devices that you choose on the phone. "Wireless debugging" may be off again afterwards, "USB debugging" stays on; Android asks on the phone before any other computer may use it. Some bank apps refuse to start while developer options are on.', 'dim-label', 'caption')); x.present(self)
    def compare(self, m):
        """A device came without a code: both show six digits."""
        if self.near: self.near.force_close()
        n = m['digits']; a = self.near = Adw.AlertDialog(heading=f'{m["name"]} wants to connect', body='Does it show the same number? If not, somebody else is answering: say no.'); a.i = m['id']; a.set_extra_child(Gtk.Label(label=f'{n[:3]} {n[3:]}', css_classes=['digits', 'accent'])); a.add_response('no', 'No'); a.add_response('yes', 'The same'); a.set_response_appearance('yes', Adw.ResponseAppearance.SUGGESTED); a.set_close_response('no'); a.connect('response', lambda _, r, i=m['id']: (self.l and self.l.put({'t': 'same', 'id': i, 'yes': r == 'yes'}), setattr(self, 'near', None))); a.present(self)
    def pair(self):
        if not self.l: return
        d = self.dialog = Adw.Dialog(title='Add a device', content_width=460, content_height=760); d.text = ''; d.done = False; b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=8, margin_bottom=20, margin_start=24, margin_end=24); 
        if firewall():
            f = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=['card']); f.append(words('First: the firewall of this laptop keeps devices out. This lets in Knit, from home networks and hotspots only. It asks for your password once.', margin_top=12, margin_start=14, margin_end=14)); fb = button('Let my devices in', lambda: (fb.set_sensitive(False), threading.Thread(target=lambda: GLib.idle_add(done, let_in()), daemon=True).start()), css=['suggested-action']); fb.set_halign(Gtk.Align.CENTER); fb.set_margin_bottom(12); f.append(fb); b.append(f)
            def done(ok): fb.set_sensitive(True); f.set_visible(not ok); self.say('Done. Now scan the code.' if ok else 'The firewall was not changed.'); return False
        b.append(words('1.  Install Knit on the phone or tablet.\n2.  Open it and tap "Scan the code", or "Find it without a code" and compare a number.', xalign=0)); d.code = Code(); s = Adw.PreferencesGroup(); s.add(x := Adw.ActionRow(title='Windows, Mac, iPhone, TV, any other device', subtitle='Needs only its browser')); y = button('Show how', lambda: self.pair_web(d), css=['flat']); y.set_valign(Gtk.Align.CENTER); x.add_suffix(y); s.add(Adw.ActionRow(title='Another Linux computer with Knit', subtitle='There: Knit, "Join another computer". This window must stay open')); b.append(d.code); b.append(words('Both must be in the same Wi-Fi, or the laptop in the hotspot of the phone. The code works once, for five minutes.', 'dim-label', 'caption', xalign=.5, justify=Gtk.Justification.CENTER)); r = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        apk = next((p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), *x) for x in (('Knit.apk',), ('out', 'Knit.apk'))) if os.path.exists(p)), None)
        r.append(button('Copy as text', lambda: (self.get_clipboard().set(d.text), self.say('Copied')), css=['flat'])); r.append(button('New code', lambda: self.l and (self.l.put({'t': 'invite'}), self.l.put({'t': 'near'})), css=['flat'])); apk and r.append(button('Where is the app?', lambda: self.open(apk), css=['flat'])); b.append(r); b.append(s); v = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=b, hscrollbar_policy=Gtk.PolicyType.NEVER)); v.add_top_bar(Adw.HeaderBar()); d.set_child(v); d.connect('closed', lambda *_: (d.done or self.l and self.l.put({'t': 'uninvite'}), setattr(self, 'dialog', None))); d.present(self); self.l.put({'t': 'invite'}); self.l.put({'t': 'near'})
    def pair_web(self, d):
        """A page in the browser of the other device: address, six digits, or the same as a code to scan."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=8, margin_bottom=20, margin_start=24, margin_end=24); a, c, q = words('', 'title-3', xalign=.5, selectable=True), words('', 'digits', xalign=.5), Code(); [b.append(x) for x in (words('1.  Open this address in the browser of the other device, or scan the code.'), a, q, words('2.  The browser warns that it does not know this page, because only your laptop vouches for it. Choose "Advanced", then go on.'), words('3.  Type these digits, if they are not there already.'), c, words('Works once, for five minutes. Chrome and Edge can do everything; Firefox and Safari may lend less.', 'dim-label', 'caption', xalign=.5, justify=Gtk.Justification.CENTER))]; b.append(n := button('New digits', lambda: self.l and self.l.put({'t': 'inviteweb'}), css=['flat'])); n.set_halign(Gtk.Align.CENTER)
        def web(v): a.set_label(v['url']); c.set_label(v['code'][:3] + ' ' + v['code'][3:]); q.show(v['link'])
        d.web = web; d.set_title('In the browser'); v = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=b, hscrollbar_policy=Gtk.PolicyType.NEVER)); v.add_top_bar(Adw.HeaderBar()); d.set_child(v); self.l.put({'t': 'inviteweb'})
    def settings(self): from .options import show; show(self)
class App(Adw.Application):
    def __init__(self): super().__init__(application_id=APP + os.environ.get('KNIT_APP', ''), flags=Gio.ApplicationFlags.HANDLES_OPEN)
    def do_activate(self): self.window([])
    def do_open(self, files, n, hint):
        r = next((f.get_uri().split(':', 1)[1].strip('/') for f in files if f.get_uri().startswith('knit-reply:')), ''); self.window([f.get_path() for f in files if f.get_path()], int(r) if r.isdigit() else None)
    def window(self, files, answer=None):
        w = next((w for w in self.get_windows() if isinstance(w, Window)), None)
        if w: w.files += files; w.to_answer = answer; w.devices and (w.fresh(), answer and (setattr(w, 'to_answer', None), w.reply(answer)))
        else: w = Window(self, files); w.to_answer = answer
        w.present()

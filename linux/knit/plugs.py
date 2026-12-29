"""The page "Connections": everything that can be plugged into something else, on whatever device it is."""
from gi.repository import Adw, GLib, Gtk
from . import trust
GROUPS = (('Cameras', ('cam',)), ('Microphones', ('mic',)), ('Sound', ('sound', 'out')), ('Screens', ('screen',)), ('Keyboards, mice, controllers', ('keys', 'mouse', 'pad')))
ICONS = {'cam': 'camera-web-symbolic', 'mic': 'audio-input-microphone-symbolic', 'sound': 'audio-speakers-symbolic', 'out': 'audio-headphones-symbolic', 'screen': 'video-display-symbolic', 'keys': 'input-keyboard-symbolic', 'mouse': 'input-mouse-symbolic', 'pad': 'input-gaming-symbolic'}
TO = {'vcam': 'As a camera for programs', 'vmic': 'As a microphone for programs', 'speaker': 'Hear it from', 'show': 'See it on', 'hands': 'Use it on', 'vpad': 'Use it on'}
E = GLib.markup_escape_text
class Plugs(Gtk.Box):
    def __init__(self, w):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=14, margin_bottom=20, margin_start=14, margin_end=14); self.w = w; self.rows = []; self.up = ''; self.upon = False; self.shown = None; self.menu = None; self.wait = False; w.heard.add(self.said)
    def said(self, m):
        t = m.get('t')
        if t == 'board': self.rows, self.up, self.upon = m['v'], m.get('up') or '', bool(m.get('upon')); self.look()
        elif t == 'all': self.look()
    def look(self):
        """Built anew only when something changed, and never under an open menu."""
        if self.w.pages.get_visible_child_name() != 'plugs': return
        key = repr((self.rows, self.up, self.upon, [(d['id'], d['on']) for d in self.w.devices]))
        if key == self.shown: return
        if self.menu and self.menu.get_visible(): self.wait = True; return
        self.shown = key; self.build()
    def build(self):
        from .window import button, words
        while (c := self.get_first_child()): self.remove(c)
        self.append(words('Whatever is plugged into one device works on the others. Press + and choose where. It stays connected, and comes back by itself.', 'dim-label', margin_start=4, margin_end=4))
        if self.up:
            g = Adw.PreferencesGroup(); r = Adw.ActionRow(title=E(f'This computer belongs to {self.up}'), subtitle='Connected' if self.upon else 'Not connected right now'); r.add_prefix(Gtk.Image(icon_name='network-workgroup-symbolic')); b = button('See its screen', self.see_up, css=['flat']); b.set_valign(Gtk.Align.CENTER); b.set_sensitive(self.upon); r.add_suffix(b); b = button('Send files', lambda: self.w.pick('up/laptop'), css=['flat']); b.set_valign(Gtk.Align.CENTER); b.set_sensitive(self.upon); r.add_suffix(b); b = button('Leave', lambda: self.w.l and self.w.l.put({'t': 'leaveup'}), css=['flat']); b.set_valign(Gtk.Align.CENTER); r.add_suffix(b); g.add(r); self.append(g)
        n = 0
        for title, kinds in GROUPS:
            l = [r for r in self.rows if r['kind'] in kinds and (r['now'] or r['can'])]
            if not l: continue
            n += 1; g = Adw.PreferencesGroup(title=title); self.append(g)
            for r in sorted(l, key=lambda r: (not r['now'], r['from'][0] != 'laptop')): self.row(g, r)
        if not n: s = Adw.StatusPage(icon_name='network-workgroup-symbolic', title='Nothing to connect yet', description='As soon as a second device is there, its camera, microphone, loudspeaker, screen, keyboard and mouse appear here.', vexpand=True); s.add_css_class('compact'); self.append(s)
        g = Adw.PreferencesGroup(); self.append(g)
        for t, sub, k, was in (('Say so when something is plugged in', 'With a button to use it on another device', 'offers', True), ('Use new things here at once', 'What is plugged into another device works on this one without asking', 'autoplug', False)): x = Adw.SwitchRow(title=t, subtitle=sub, active=bool(trust.setting(k, was))); x.connect('notify::active', lambda x, _, k=k: self.w.set(**{k: x.get_active()})); g.add(x)
        if not self.up: r = Adw.ActionRow(title='Make this computer part of another one', subtitle='When Knit also runs on a second Linux computer'); r.add_suffix(b := button('Look for it', self.join, css=['flat'])); b.set_valign(Gtk.Align.CENTER); g.add(r)
    def row(self, g, r):
        from .window import button
        x = Adw.ActionRow(title=E(r['name']), subtitle=E('This laptop' if r['from'][0] == 'laptop' else r['of']) + (', pulled out' if r.get('away') else '')); x.add_prefix(Gtk.Image(icon_name=ICONS.get(r['kind'], 'network-wired-symbolic'))); g.add(x)
        if r['can']: b = Gtk.MenuButton(icon_name='list-add-symbolic', css_classes=['flat'], valign=Gtk.Align.CENTER, tooltip_text='Use it somewhere'); b.update_property([Gtk.AccessibleProperty.LABEL], [f'Use {r["name"]} of {r["of"]} somewhere']); b.set_create_popup_func(lambda b, r=r: self.fill(b, r)); x.add_suffix(b)
        for n in r['now']:
            y = Adw.ActionRow(title=E(n['text']), subtitle=E(n.get('say') or ('Now here on this computer. Ctrl Alt K changes it' if n.get('here') else ''))); y.add_css_class('wired'); i = Gtk.Image(icon_name='emblem-ok-symbolic' if n['on'] else 'content-loading-symbolic', margin_start=28); i.add_css_class('live' if n['on'] else 'dim-label'); y.add_prefix(i); b = button(None, lambda n=n: self.w.ask('laptop', 'unplug', n['key'], lambda ok, s: None), 'window-close-symbolic', ['flat'], f'Unplug: {n["text"]}'); b.set_valign(Gtk.Align.CENTER); y.add_suffix(b); g.add(y)
    def fill(self, b, r):
        """Where it can go, the most likely first."""
        p = Gtk.Popover(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6); kinds = list(dict.fromkeys(sorted((c['kind'] for c in r['can']), key=list(TO).index)))
        for k in kinds:
            v.append(Gtk.Label(label=TO[k], xalign=0, css_classes=['caption-heading', 'dim-label'], margin_start=8, margin_top=6))
            for c in sorted((c for c in r['can'] if c['kind'] == k), key=lambda c: (c['to'][0] != 'laptop', c['text'])): t = c['text']; t = t.removeprefix('Loudspeaker of ').removeprefix('Microphone for programs on ').removeprefix('Camera for programs on ').removeprefix('Types and clicks on ').removeprefix('Controller for games on ').removeprefix('Shown on the screen of '); t = f'{t} (this laptop)' if c['to'][0] == 'laptop' and not c.get('via') else t; q = Gtk.Button(css_classes=['flat']); q.set_child(Gtk.Label(label=t, xalign=0, ellipsize=3, max_width_chars=44)); q.connect('clicked', lambda _, c=c: (p.popdown(), self.plug(r, c))); v.append(q)
        p.set_child(Gtk.ScrolledWindow(child=v, propagate_natural_height=True, propagate_natural_width=True, max_content_height=380, hscrollbar_policy=Gtk.PolicyType.NEVER)); p.connect('closed', lambda *_: GLib.idle_add(self.closed)); self.menu = p; b.set_popover(p)
    def closed(self): self.menu = None; w, self.wait = self.wait, False; w and self.look(); return False
    def plug(self, r, c):
        if c['to'][0] == 'laptop' and c['kind'] == 'vcam' and not c.get('via') and not self.w.camera_there and not trust.setting('camtold'): return self.camera(r, c)
        self.w.ask('laptop', 'plug', {'from': c.get('from') or r['from'], 'to': c['to'], 'via': c.get('via')}, lambda ok, s: self.w.say(s or ('Connected' if ok else 'That did not work.')))
    def camera(self, r, c):
        a = Adw.AlertDialog(heading='Make it a camera that every program sees?', body='Linux needs one more part for this, once, with your password. Without it only programs that ask the desktop for cameras see it, such as Firefox, Chrome (new versions) and Snapshot.'); a.add_response('no', 'Without it'); a.add_response('yes', 'Set up'); a.set_response_appearance('yes', Adw.ResponseAppearance.SUGGESTED); a.set_close_response('stop')
        def go(ok=True, s=''): s and self.w.say(s); trust.settle(camtold=True); self.plug(r, c); return False
        def did(_, x):
            if x == 'no': go()
            elif x == 'yes': w = self.w; w.n += 1; w.asks[w.n] = lambda ok, s, _: go(ok, s); w.l and w.l.put({'t': 'camera', 'n': w.n})
        a.connect('response', did); a.present(self.w)
    def see_up(self): from . import see; see.See(self.w.get_application(), {'id': 'up/laptop', 'name': self.up}, None).present()
    # belonging to another computer
    def join(self):
        from .window import button, words
        d = Adw.Dialog(title='Another computer', content_width=440); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=8, margin_bottom=20, margin_start=20, margin_end=20); v.append(words('On the other computer, open Knit and press "Add a device". Then look for it here.')); found = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'], visible=False); v.append(found); say = words('Looking…', 'dim-label'); v.append(say); e = Adw.EntryRow(title='Or its address, like 192.168.1.5', show_apply_button=True); g = Adw.PreferencesGroup(); g.add(e); v.append(g); digits = words('', 'digits', xalign=.5, visible=False); v.append(digits); yes = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, visible=False); v.append(yes); put = lambda **k: self.w.l and self.w.l.put(k)
        yes.append(button('Not the same', lambda: (put(t='upyes', yes=False), yes.set_visible(False)))); yes.append(button('The same', lambda: (put(t='upyes', yes=True), yes.set_visible(False), say.set_label('Now say yes on the other computer too.')), css=['suggested-action'])); e.connect('apply', lambda e: go(e.get_text().strip()))
        def go(host, port=None): say.set_label('Connecting…'); put(t='joinup', host=host, port=port or trust.PORT)
        def heard(m):
            t = m.get('t')
            if t == 'nearby':
                while (c := found.get_first_child()): found.remove(c)
                for n, h, p in m['v']: r = Adw.ActionRow(title=E(n), subtitle=h, activatable=True); r.connect('activated', lambda _, h=h, p=p: go(h, p)); r.add_suffix(Gtk.Image(icon_name='go-next-symbolic')); found.append(r)
                found.set_visible(bool(m['v'])); say.set_label('' if m['v'] else 'Nobody found yet. Is "Add a device" open there, and are both in the same network?'); m['v'] or GLib.timeout_add(2500, lambda: d.get_root() and not digits.get_visible() and put(t='nearby') and False)
            elif t == 'updigits': digits.set_label(m['digits'][:3] + ' ' + m['digits'][3:]); digits.set_visible(True); yes.set_visible(True); say.set_label(f'Does {m["name"]} show the same number?'); found.set_visible(False); g.set_visible(False)
            elif t == 'joined': m['ok'] and (self.w.say(m['say']), d.close()); say.set_label(m.get('say') or 'Not connected.'); digits.set_visible(False); yes.set_visible(False); g.set_visible(True)
        self.w.heard.add(heard); d.connect('closed', lambda *_: self.w.heard.discard(heard)); t = Adw.ToolbarView(content=v); t.add_top_bar(Adw.HeaderBar()); d.set_child(t); d.present(self.w); put(t='nearby'); self.joining = d

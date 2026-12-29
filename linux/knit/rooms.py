"""Two pages of the window: what came in, and workspaces with their rules."""
import base64, os, subprocess, time
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango
from . import apps, facts, mind, panels, trust
esc = GLib.markup_escape_text
def button(text, do, icon=None, css=(), tip=None): from .window import button as b; x = b(text, do, icon, css, tip); x.set_valign(Gtk.Align.CENTER); return x
def ago(t):
    s = time.time() - (t or 0); return 'just now' if s < 60 else f'{s / 60:.0f} min ago' if s < 3600 else f'{s / 3600:.0f} h ago' if s < 86400 else time.strftime('%d %b', time.localtime(t))
def empty(box):
    while (c := box.get_first_child()): box.remove(c)
class Inbox(Gtk.Box):
    def __init__(self, w):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=14, margin_bottom=20, margin_start=14, margin_end=14); self.w = w; self.kind = 'box'; self.shown = None; self.find = Gtk.SearchEntry(placeholder_text='Search', search_delay=200); self.find.connect('search-changed', lambda *_: self.look()); self.t = Adw.ToggleGroup(homogeneous=True)
        for n, l in (('box', 'Files and links'), ('clips', 'Clipboard'), ('notes', 'Notifications')): self.t.add(Adw.Toggle(name=n, label=l))
        self.t.connect('notify::active-name', lambda *_: (setattr(self, 'kind', self.t.get_active_name()), setattr(self, 'shown', None), self.look())); self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); [self.append(x) for x in (self.t, self.find, self.body)]
    def look(self): k = self.kind; self.w.ask('laptop', k, {'words': self.find.get_text()}, data=lambda ok, s, d: k == self.kind and self.show(d or []))
    def show(self, l):
        if l == self.shown and l: return
        self.shown = l; empty(self.body); k = self.kind
        if k == 'clips' and not trust.setting('clips'): b = button('Switch it on', lambda: (self.w.set(clips=True), setattr(self, 'shown', None), self.look()), css=['pill', 'suggested-action']); b.set_halign(Gtk.Align.CENTER); self.body.append(Adw.StatusPage(icon_name='edit-paste-symbolic', title='No clipboard history yet', description='Knit can remember what you copy: text, pictures and files. It stays on this laptop, passwords from password managers are left out, and after a day it is forgotten.', child=b)); return
        if not l: self.body.append(Adw.StatusPage(icon_name={'box': 'mail-inbox-symbolic', 'clips': 'edit-paste-symbolic', 'notes': 'preferences-system-notifications-symbolic'}[k], title='Nothing here' if self.find.get_text() else {'box': 'Nothing has arrived yet', 'clips': 'Nothing was copied yet', 'notes': 'No notifications yet'}[k], description='' if self.find.get_text() else {'box': 'Files and links that your devices send are listed here.', 'clips': 'What you copy appears here.', 'notes': 'Allow it in Knit on the phone: Settings, Notifications.'}[k])); return
        g = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'])
        for x in l[:150]: g.append(getattr(self, 'row_' + k)(x))
        self.body.append(g)
        if k != 'box': b = button('Empty the history' if k == 'clips' else 'Clear all', lambda: self.w.ask('laptop', k + 'clear' if k == 'notes' else 'clipclear', then=lambda ok, s: (self.w.say(s), self.look())), css=['flat']); b.set_halign(Gtk.Align.CENTER); self.body.append(b)
    def row(self, title, sub, icon, press=None, lines=2):
        r = Adw.ActionRow(title=esc(title), subtitle=esc(sub), title_lines=lines, subtitle_lines=3, activatable=bool(press)); r.add_prefix(icon if isinstance(icon, Gtk.Widget) else Gtk.Image(icon_name=icon)); press and r.connect('activated', lambda *_: press()); return r
    def to(self, f):
        """A button that sends something to one of the devices."""
        m, a = Gio.Menu(), Gio.SimpleActionGroup(); on = [d for d in self.w.devices if d['id'] != 'laptop' and d['on']]
        for n, d in enumerate(on): q = Gio.SimpleAction(name=f'd{n}'); q.connect('activate', lambda *_, i=d['id']: f(i)); a.add_action(q); m.append(d['name'], f's.d{n}')
        b = Gtk.MenuButton(icon_name='document-send-symbolic', menu_model=m, css_classes=['flat'], valign=Gtk.Align.CENTER, tooltip_text='Send to a device', sensitive=bool(on)); b.insert_action_group('s', a); return b
    def row_box(self, x):
        sub = ', '.join(v for v in (x.get('from'), ago(x.get('at'))) if v); drop = button(None, lambda: (self.w.l.put({'t': 'boxdrop', 'i': x['n']}), GLib.timeout_add(150, lambda: self.look() and False)), 'window-close-symbolic', ['flat'], 'Take off the list')
        if x.get('kind') == 'link': r = self.row(x.get('text', ''), sub, 'web-browser-symbolic', lambda: Gio.AppInfo.launch_default_for_uri(x['text'])); r.add_suffix(self.to(lambda i: self.w.ask(i, 'link', x['text']))); r.add_suffix(drop); return r
        p = x.get('path') or ''; there = os.path.exists(p); r = self.row(x.get('name') or os.path.basename(p), sub if there else sub + ', not there any more', 'text-x-generic-symbolic', (lambda: Gtk.FileLauncher(file=Gio.File.new_for_path(p)).launch(self.w)) if there else None)
        if there: r.add_suffix(button(None, lambda: self.w.open(p), 'folder-open-symbolic', ['flat'], 'Show in folder')); r.add_suffix(self.to(lambda i: self.w.go(i, [p]))); s = Gtk.DragSource(actions=Gdk.DragAction.COPY); s.connect('prepare', lambda *_: Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_list([Gio.File.new_for_path(p)]))); r.add_controller(s)
        r.add_suffix(drop); return r
    def row_clips(self, x):
        k = x.get('kind'); t = (x.get('text') or '').strip(); icon = 'edit-paste-symbolic' if k == 'text' else 'text-x-generic-symbolic' if k == 'files' else 'image-x-generic-symbolic'
        if k == 'image' and x.get('pic'):
            try: d = Gdk.Texture.new_from_bytes(GLib.Bytes.new(base64.b64decode(x['pic']))); icon = Gtk.Picture(paintable=d, content_fit=Gtk.ContentFit.CONTAIN, width_request=72, height_request=48)
            except GLib.Error: pass
        use = lambda: self.w.ask('laptop', 'clipuse', x['n'], lambda ok, s: self.w.say(s or 'Copied again. Paste it with Ctrl V')); r = self.row(t[:300] or 'Picture', ', '.join(v for v in (x.get('from'), ago(x.get('at'))) if v), icon, use, 3); then = lambda *_: self.look(); r.add_suffix(button(None, lambda: self.w.ask('laptop', 'clippin', x['n'], then), 'view-pin-symbolic', ['flat'] + (['accent'] if x.get('pin') else []), 'Let go' if x.get('pin') else 'Pin: keep it'))
        if k == 'text': r.add_suffix(self.to(lambda i: self.w.ask(i, 'clip', x['text'])))
        r.add_suffix(button(None, lambda: self.w.ask('laptop', 'clipdrop', x['n'], then), 'window-close-symbolic', ['flat'], 'Forget it')); return r
    def row_notes(self, x):
        r = self.row(f'{x.get("app")}: {x.get("title")}', f'{x.get("text")}\n{x.get("from")}, {ago(x.get("at"))}', 'phone-symbolic', (lambda: self.answer(x)) if x.get('reply') is not None and not x.get('gone') else None); put = lambda do, **k: self.w.l.put({'t': 'answer', 'i': x['n'], 'do': do, **k})
        if x.get('link'): r.add_suffix(button(None, lambda: put('link'), 'web-browser-symbolic', ['flat'], 'Open the link'))
        if x.get('reply') is not None and not x.get('gone'): r.add_suffix(button(None, lambda: self.answer(x), 'mail-reply-sender-symbolic', ['flat'], 'Reply'))
        if not x.get('gone') and x.get('key'): r.add_suffix(button(None, lambda: (put('gone'), GLib.timeout_add(200, lambda: self.look() and False)), 'window-close-symbolic', ['flat'], 'Dismiss on the phone too'))
        r.add_suffix(button(None, lambda: self.w.ask('laptop', 'noteoff', x.get('pkg'), lambda ok, s: self.w.say(f'{x.get("app")}: ' + ('silent from now on' if x.get('pkg') in trust.setting('notesoff', []) else 'shown again'))), 'notifications-disabled-symbolic', ['flat'], 'Silence this app, or show it again')); return r
    def answer(self, x): a = Adw.AlertDialog(heading=f'Reply to {x.get("title")}', body=(x.get('text') or '')[:400]); e = Gtk.Entry(activates_default=True); a.set_extra_child(e); a.add_response('no', 'Cancel'); a.add_response('yes', 'Send'); a.set_default_response('yes'); a.set_response_appearance('yes', Adw.ResponseAppearance.SUGGESTED); a.connect('response', lambda _, r: r == 'yes' and e.get_text().strip() and self.w.l.put({'t': 'answer', 'i': x['n'], 'do': 'reply', 'text': e.get_text().strip()})); a.present(self.w); e.grab_focus()
KINDS = [('app', 'Start an app'), ('close', 'Close an app'), ('file', 'Open a file or folder'), ('link', 'Open a web page'), ('run', 'One of my commands'), ('volume', 'Set the volume'), ('light', 'Set the brightness'), ('mute', 'Sound on or off'), ('media', 'Music and films'), ('extra', 'Use a device as extra screen'), ('view', 'Show this screen on a device'), ('profile', 'Switch the profile'), ('panel', 'Something in one of my apps'), ('space', 'Start a workspace'), ('say', 'Send a message'), ('ring', 'Let a device ring'), ('lock', 'Lock the laptop'), ('sleep', 'Let the laptop sleep')]
class Steps(Adw.PreferencesGroup):
    """A list of things to do, one after the other."""
    def __init__(self, w, do): super().__init__(title='What happens'); self.w = w; self.do = do; self.rows = []; b = button('Add', self.more, 'list-add-symbolic', ['flat']); self.set_header_suffix(b); self.draw()
    def draw(self):
        [self.remove(r) for r in self.rows]; self.rows = []
        for i, s in enumerate(self.do):
            t, can = mind.words(s, self.w.devices); r = Adw.ActionRow(title=esc(t), subtitle='' if can else 'Not possible right now'); i and r.add_suffix(button(None, lambda i=i: (self.do.insert(i - 1, self.do.pop(i)), self.draw()), 'go-up-symbolic', ['flat'], 'Earlier')); r.add_suffix(button(None, lambda i=i: (self.do.pop(i), self.draw()), 'user-trash-symbolic', ['flat'], 'Remove')); self.rows.append(r); self.add(r)
        if not self.do: r = Adw.ActionRow(title='Nothing yet', css_classes=['dim-label']); self.rows.append(r); self.add(r)
    def more(self):
        d = Adw.Dialog(title='Add a step', content_width=440); g = Adw.PreferencesGroup(margin_top=12, margin_bottom=18, margin_start=18, margin_end=18); k = Adw.ComboRow(title='What', model=Gtk.StringList.new([t for _, t in KINDS]), enable_search=True, expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string')); g.add(k); now = {}; box = []
        def field(): [g.remove(x) for x in box]; box.clear(); now.clear(); a = KINDS[k.get_selected()][0]; f = Value(self.w, a, now); f and (g.add(f), box.append(f)); now.update(act=a)
        def put():
            s = {x: v for x, v in now.items() if v not in ('', None)}
            if s['act'] not in ('mute', 'lock', 'sleep', 'ring', 'extra', 'view') and 'v' not in s and 'id' not in s: return
            self.do.append(s); self.draw(); d.close()
        k.connect('notify::selected', lambda *_: field()); field(); b = button('Add', put, css=['suggested-action']); h = Adw.HeaderBar(); h.pack_end(b); v = Adw.ToolbarView(content=g); v.add_top_bar(h); d.set_child(v); d.present(self.w)
def pick(title, items, put, first=0):
    """items: [(value, words)]"""
    c = Adw.ComboRow(title=title, model=Gtk.StringList.new([t for _, t in items]), enable_search=len(items) > 8, expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string')); c.set_selected(first); c.connect('notify::selected', lambda c, _: c.get_selected() < len(items) and put(items[c.get_selected()][0])); items and put(items[min(first, len(items) - 1)][0]); return c
def Value(w, a, now):
    """The field that belongs to a step; it writes into now."""
    put = lambda v: now.__setitem__('v', v); others = [(d['id'], d['name']) for d in w.devices if d['id'] != 'laptop']
    if a in ('app', 'close'): return pick('App', [(x['id'], x['name']) for x in sorted(apps.listing(), key=lambda x: x['name'].lower())], put)
    if a in ('volume', 'light'): s = Adw.SpinRow.new_with_range(0, 100, 5); s.set_title('Percent'); s.set_value(50); s.connect('notify::value', lambda s, _: put(int(s.get_value()))); put(50); return s
    if a == 'run': return pick('Command', [(c['name'], c['name']) for c in facts.commands()], put)
    if a == 'media': return pick('Do', [('pause', 'Pause'), ('play', 'Play or pause'), ('next', 'Next')], put)
    if a in ('extra', 'view', 'ring'): return pick('Device', [('', 'Any that is connected'), *others], lambda v: now.__setitem__('to', v))
    if a == 'profile': return pick('Profile', [(p['id'], p['name']) for p in mind.profiles()], put)
    if a == 'space': return pick('Workspace', [(p['id'], p['name']) for p in mind.spaces()], put)
    if a == 'panel': return Panel(now)
    if a in ('file', 'link', 'say'):
        e = Adw.EntryRow(title={'file': 'Path', 'link': 'Address', 'say': 'Text'}[a]); e.connect('changed', lambda e: put(e.get_text().strip()))
        if a == 'file':
            def got(x, r):
                try: e.set_text(x.open_finish(r).get_path() or '')
                except GLib.Error: pass
            e.add_suffix(button(None, lambda: Gtk.FileDialog().open(w, None, got), 'document-open-symbolic', ['flat'], 'Choose'))
        return e
class Panel(Adw.PreferencesGroup):
    """A control of one of the linked apps, with the value it should get."""
    def __init__(self, now): super().__init__(); self.now = now; self.rows = []; l = panels.listing(); self.add(pick('App', [(p['id'], p['name']) for p in l], self.app)) if l else self.add(Adw.ActionRow(title='None of your apps offers this yet'))
    def clear(self): [self.remove(r) for r in self.rows]; self.rows = []
    def put(self, r): self.rows.append(r); self.add(r)
    def app(self, i):
        self.clear(); self.now.update(app=i); self.now.pop('id', None)
        try: rows = [r for r in panels.panel(i).get('rows', []) if r.get('id') and r['k'] in ('slider', 'switch', 'button', 'choice', 'entry')]
        except Exception: rows = []
        if rows: self.put(pick('Control', [(n, r.get('t') or r['id']) for n, r in enumerate(rows)], lambda n: self.control(rows[n])))
    def control(self, r):
        [self.remove(x) for x in self.rows[1:]]; del self.rows[1:]; n = self.now; put = lambda v, t='': n.update(v=v, say=(r.get('t') or r['id']) + (f': {t}' if t else '')); n['id'] = r['id']; k = r['k']; put(True)
        if k == 'slider': s = Adw.SpinRow.new_with_range(r.get('min', 0), r.get('max', 100), 1); s.set_title('Value'); s.set_value(r.get('v') or 0); s.connect('notify::value', lambda s, _: put(int(s.get_value()), str(int(s.get_value())))); put(int(r.get('v') or 0), str(r.get('v'))); x = s
        elif k == 'switch': x = pick('To', [(True, 'On'), (False, 'Off')], lambda v: put(v, 'on' if v else 'off'))
        elif k == 'choice': of = [(a, b) for a, b in r.get('of', [])]; x = pick('To', of, lambda v: put(v, dict(of)[v]))
        elif k == 'entry': x = Adw.EntryRow(title=r.get('hint') or 'Text'); x.connect('changed', lambda e: put(e.get_text(), e.get_text()))
        else: return
        GLib.idle_add(lambda: self.put(x) and False) if not self.rows else self.put(x)
class Spaces(Gtk.Box):
    def __init__(self, w): super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=20, margin_top=14, margin_bottom=20, margin_start=14, margin_end=14); self.w = w
    def look(self): self.w.ask('laptop', 'spaces', data=lambda ok, s, d: d and self.show(d))
    def show(self, d):
        empty(self); l = mind.spaces(); g = Adw.PreferencesGroup(title='Workspaces', description='Everything a task needs, by one press, here or on a device.'); g.set_header_suffix(button('New', lambda: self.space({'id': f's{int(time.time())}', 'name': '', 'icon': 'play', 'do': []}), 'list-add-symbolic', ['flat'])); then = lambda ok, s: (self.w.say(s), self.look())
        if d.get('back'): r = Adw.ActionRow(title='Back to how it was', subtitle='Closes what the workspace started and sets the volume and brightness back', activatable=True); r.add_prefix(Gtk.Image(icon_name='edit-undo-symbolic')); r.connect('activated', lambda *_: self.w.ask('laptop', 'spaceback', None, then)); g.add(r)
        for s in l:
            does = next((x['does'] for x in d['spaces'] if x['id'] == s['id']), []); r = Adw.ActionRow(title=esc(s['name']), subtitle=esc(', '.join(x['say'] for x in does) or 'Nothing yet'), subtitle_lines=3); r.add_suffix(button(None, lambda s=s: self.space(s), 'document-edit-symbolic', ['flat'], f'Change {s["name"]}')); r.add_suffix(button('Start', lambda s=s: (self.w.say('Starting…'), self.w.ask('laptop', 'space', s['id'], then)), css=[])); g.add(r)
        self.append(g); g = Adw.PreferencesGroup(title='Now', description='What the laptop shows and tells at the moment.'); p = d.get('profiles') or []; ids = [x['id'] for x in p]; c = Adw.ComboRow(title='Profile', model=Gtk.StringList.new([x['name'] for x in p])); c.set_selected(ids.index(d.get('profile')) if d.get('profile') in ids else 0); c.connect('notify::selected', lambda c, _: self.w.ask('laptop', 'profile', ids[c.get_selected()], lambda ok, s: self.w.say(s))); g.add(c); self.append(g)
        rules = mind.rules(); g = Adw.PreferencesGroup(title='By itself', description='When this happens, do that. Checked every three seconds.'); g.set_header_suffix(button('New', lambda: self.rule({'when': 'on', 'do': []}, None), 'list-add-symbolic', ['flat']))
        for i, r in enumerate(rules):
            x = Adw.SwitchRow(title=esc(mind.said(r, self.w.devices)), subtitle=esc(', '.join(mind.words(s, self.w.devices)[0] for s in r.get('do', []))), active=r.get('active') is not False); x.connect('notify::active', lambda x, _, i=i: self.w.ask('laptop', 'ruleon', {'i': i, 'on': x.get_active()}, lambda ok, s: None)); x.add_prefix(button(None, lambda r=r, i=i: self.rule(r, i), 'document-edit-symbolic', ['flat'], 'Change')); g.add(x)
        if not rules: g.add(Adw.ActionRow(title='No rule yet', subtitle='For example: when my tablet connects, start the workspace Research', css_classes=['dim-label']))
        self.append(g); self.commands()
    def commands(self):
        g = Adw.PreferencesGroup(title='Own commands', description='They appear on your devices. Only what you write here can be started from there.'); l = trust.read('commands.json', []); keep = lambda: mind.keep('commands.json', l)
        for c in l: r = Adw.ActionRow(title=esc(c['name']), subtitle=esc(c['does'])); r.add_suffix(button(None, lambda c=c: (l.remove(c), keep(), self.look()), 'user-trash-symbolic', ['flat'], 'Remove')); g.add(r)
        n, w = Adw.EntryRow(title='Name, for example: Backup'), Adw.EntryRow(title='Command')
        def put():
            c = {'name': n.get_text().strip()[:40], 'does': w.get_text().strip()}
            if c['name'] and c['does'] and c['name'] not in [z['name'] for z in l]: l.append(c); keep(); self.look()
            else: self.w.say('It needs a new name and a command.')
        w.add_suffix(button('Add', put, css=['flat'])); w.connect('entry-activated', lambda *_: put()); g.add(n); g.add(w); self.append(g)
    def dialog(self, title, groups, save, drop=None):
        d = Adw.Dialog(title=title, content_width=520, content_height=620); p = Adw.PreferencesPage(); [p.add(g) for g in groups]; h = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False); h.pack_start(button('Cancel', d.close)); h.pack_end(button('Keep', lambda: save() and (d.close(), self.look()), css=['suggested-action']))
        if drop: g = Adw.PreferencesGroup(); b = button('Delete', lambda: (drop(), d.close(), self.look()), css=['destructive-action']); b.set_halign(Gtk.Align.CENTER); g.add(b); p.add(g)
        v = Adw.ToolbarView(content=p); v.add_top_bar(h); d.set_child(v); d.present(self.w); return d
    def space(self, s):
        l = mind.spaces(); new = not any(x['id'] == s['id'] for x in l); s = {**s, 'do': list(s['do'])}; g = Adw.PreferencesGroup(); n = Adw.EntryRow(title='Name', text=s['name']); g.add(n)
        def save():
            if not n.get_text().strip(): n.grab_focus(); return False
            s['name'] = n.get_text().strip()[:40]; mind.keep('spaces.json', l + [s] if new else [s if x['id'] == s['id'] else x for x in l]); return True
        self.dialog('New workspace' if new else s['name'], [g, Steps(self.w, s['do'])], save, None if new else lambda: mind.keep('spaces.json', [x for x in l if x['id'] != s['id']]))
    def rule(self, r, i):
        l = mind.rules(); r = {**r, 'do': list(r.get('do', []))}; g = Adw.PreferencesGroup(title='When'); ks = list(mind.WHEN); box = []; others = [('', 'Any device')] + [(d['id'], d['name']) for d in self.w.devices if d['id'] != 'laptop']
        def at(items, v): return next((n for n, (x, _) in enumerate(items) if x == v), 0)
        def field(first=False):
            [g.remove(x) for x in box]; box.clear(); w = r['when']; first or [r.pop(x, None) for x in ('is', 'n', 'of', 'days')]; put = lambda x: (g.add(x), box.append(x)); keep = lambda k: lambda v: r.__setitem__(k, v or None)
            if w in ('on', 'off'): put(pick('Device', others, keep('is'), at(others, r.get('is') or '')))
            elif w in ('app', 'noapp'): a = [(x['id'], x['name']) for x in sorted(apps.listing(), key=lambda x: x['name'].lower())]; put(pick('App', a, keep('is'), at(a, r.get('is'))))
            elif w == 'low': o = [('', 'This laptop')] + others[1:]; put(pick('Battery of', o, keep('of'), at(o, r.get('of') or ''))); s = Adw.SpinRow.new_with_range(5, 95, 5); s.set_title('Below, percent'); s.set_value(r.get('n') or 20); r['n'] = int(s.get_value()); s.connect('notify::value', lambda s, _: r.__setitem__('n', int(s.get_value()))); put(s)
            elif w == 'time':
                t = (r.get('is') or '08:00').split(':'); hm = [Adw.SpinRow.new_with_range(0, 23, 1), Adw.SpinRow.new_with_range(0, 59, 1)]; now = lambda *_: r.__setitem__('is', f'{int(hm[0].get_value()):02}:{int(hm[1].get_value()):02}'); [(x.set_title(n), x.set_value(int(v)), x.connect('notify::value', now), put(x)) for x, n, v in zip(hm, ('Hour', 'Minute'), t)]; now(); q = Adw.ActionRow(title='Days', subtitle='None pressed: every day'); q.set_subtitle_lines(2)
                for n, t in enumerate(('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su')): b = Gtk.ToggleButton(label=t, active=n in (r.get('days') or []), valign=Gtk.Align.CENTER, css_classes=['flat']); b.connect('toggled', lambda b, n=n: r.__setitem__('days', sorted({*(r.get('days') or []), n}) if b.get_active() else [x for x in r.get('days') or [] if x != n])); q.add_suffix(b)
                put(q)
        c = Adw.ComboRow(title='What happens first', model=Gtk.StringList.new([mind.WHEN[k] for k in ks])); c.set_selected(ks.index(r['when'])); c.connect('notify::selected', lambda c, _: (r.__setitem__('when', ks[c.get_selected()]), field())); g.add(c); field(True)
        def save():
            if not r['do']: self.w.say('Add at least one thing that happens.'); return False
            x = {k: v for k, v in r.items() if v is not None}; mind.keep('rules.json', l + [x] if i is None else [x if n == i else y for n, y in enumerate(l)]); return True
        self.dialog('New rule' if i is None else 'Rule', [g, Steps(self.w, r['do'])], save, None if i is None else lambda: mind.keep('rules.json', [y for n, y in enumerate(l) if n != i]))

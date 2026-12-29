"""The files of a device, in the folders that it shares. What is lifted here can be put down in the window of any other device."""
import base64, time
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from .rooms import button, esc
class Browse(Adw.Window):
    def __init__(self, w, d):
        super().__init__(application=w.get_application(), title=f'Files of {d["name"]}', default_width=640, default_height=680); self.w, self.d = w, d; self.way = []; self.turn = 0; h = Adw.HeaderBar(); self.up = button(None, self.back, 'go-previous-symbolic', tip='Back'); h.pack_start(self.up); self.new = button(None, self.folder, 'folder-new-symbolic', tip='New folder'); h.pack_end(self.new); self.send = button(None, self.pick, 'document-send-symbolic', tip='Send files into this folder'); h.pack_end(self.send); self.put = button('Copy here', self.drop, css=['suggested-action']); h.pack_end(self.put)
        self.find = Gtk.SearchEntry(placeholder_text='Search in the shared folders', margin_start=14, margin_end=14, margin_top=8, margin_bottom=4, search_delay=400); self.find.connect('search-changed', lambda *_: self.look()); self.box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'], margin_start=14, margin_end=14, margin_top=8, margin_bottom=18, valign=Gtk.Align.START); self.stack = Gtk.Stack(); self.stack.add_named(Gtk.ScrolledWindow(child=self.box, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True), 'list'); self.none = Adw.StatusPage(icon_name='folder-symbolic'); self.stack.add_named(self.none, 'none'); b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); b.append(self.find); b.append(self.stack); self.toast = Adw.ToastOverlay(child=b); v = Adw.ToolbarView(content=self.toast); v.add_top_bar(h); self.set_content(v)
        t = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY); t.connect('drop', lambda _, x, *a: self.go([f.get_path() for f in x.get_files() if f.get_path()]) or True); b.add_controller(t); self.look()
    def say(self, t): t and self.toast.add_toast(Adw.Toast(title=esc(t), timeout=4))
    def ask(self, act, data, **v): self.w.ask(self.d['id'], act, v, data=lambda ok, s, d: data(ok, s, d))
    def then(self, ok, s, _=None): self.say(s); self.look()
    def path(self): return self.way[-1]['path'] if self.way else ''
    def back(self): self.find.set_text('') if self.find.get_text() else self.way and self.way.pop(); self.look()
    def look(self):
        self.turn += 1; n = self.turn; q = self.find.get_text().strip(); inside = bool(self.way) and not q; self.set_title(self.way[-1]['name'] if self.way else f'Files of {self.d["name"]}'); self.up.set_visible(bool(self.way or q)); self.new.set_visible(inside); self.send.set_visible(inside); c = self.w.carry; self.put.set_visible(inside and bool(c)); self.put.set_label('Move here' if c and c['move'] else 'Copy here'); f = lambda ok, s, d: n == self.turn and self.show(ok, s, d or [])
        self.ask('find', f, words=q, path=self.path()) if q else self.ask('ls', f, path=self.path())
    def show(self, ok, s, l):
        while (c := self.box.get_first_child()): self.box.remove(c)
        self.stack.set_visible_child_name('list' if l else 'none'); self.none.set_title('Nothing here' if ok and not s else 'No folder to show' if not self.way else 'That did not work'); self.none.set_description(s or ('Drop files here to send them.' if self.way else '')); l = sorted(l, key=lambda x: (not x.get('dir'), x['name'].lower())); pics = []
        for x in l[:1500]:
            from .window import size
            r = Adw.ActionRow(title=esc(x['name']), subtitle=f'{size(x["free"])} free of {size(x["space"])}' if x.get('root') and x.get('space') else '' if x.get('dir') else ', '.join(v for v in (size(x.get('size') or 0), time.strftime('%d %b %Y', time.localtime(x['when'])) if x.get('when') else '') if v), activatable=True); i = Gtk.Image(icon_name='folder-symbolic' if x.get('dir') else 'image-x-generic-symbolic' if (x.get('mime') or '').startswith('image') else 'video-x-generic-symbolic' if (x.get('mime') or '').startswith('video') else 'audio-x-generic-symbolic' if (x.get('mime') or '').startswith('audio') else 'text-x-generic-symbolic', pixel_size=20, width_request=40); r.add_prefix(i); r.connect('activated', lambda _, x=x: self.open(x)); (x.get('mime') or '').startswith(('image', 'video')) and pics.append((x, i))
            if not x.get('root'): r.add_suffix(self.menu(x))
            self.box.append(r)
        self.small(pics[:80], self.turn)
    def small(self, l, n):
        """Little pictures, one after the other, so that the phone stays quick."""
        if not l or n != self.turn: return
        x, i = l[0]
        def got(ok, s, d):
            if ok and d:
                try: i.set_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(base64.b64decode(d)))); i.set_pixel_size(40)
                except GLib.Error: pass
            self.small(l[1:], n)
        self.ask('small', got, path=x['path'])
    def open(self, x):
        if x.get('dir'): self.find.set_text(''); self.way.append(x); self.look()
        else: self.fetch(x)
    def fetch(self, x): self.ask('fetch', lambda ok, s, d: self.say('It comes into your Downloads folder.' if ok else s), path=x['path'])
    def bring(self, x):
        def got(d, r):
            try: p = d.select_folder_finish(r).get_path()
            except GLib.Error: return
            p and self.w.ask('laptop', 'copy', {'from': self.d['id'], 'items': [x], 'to': 'laptop', 'folder': p}, lambda ok, s: self.say(s))
        Gtk.FileDialog(title='Copy to').select_folder(self, None, got)
    def menu(self, x):
        m, a = Gio.Menu(), Gio.SimpleActionGroup()
        for n, t, f in ((('fetch', 'Bring it here', lambda: self.fetch(x)),) if not x.get('dir') else ()) + (('bring', 'Copy to a folder or pendrive…', lambda: self.bring(x)), ('copy', 'Copy to another device…', lambda: self.lift(x, False)), ('rename', 'Rename…', lambda: self.name('New name', x['name'], lambda t: self.ask('rename', self.then, path=x['path'], name=t))), ('move', 'Move…', lambda: self.lift(x)), ('trash', 'Delete…', lambda: self.trash(x))): q = Gio.SimpleAction(name=n); q.connect('activate', lambda *_, f=f: f()); a.add_action(q); m.append(t, 'f.' + n)
        b = Gtk.MenuButton(icon_name='view-more-symbolic', menu_model=m, css_classes=['flat'], valign=Gtk.Align.CENTER, tooltip_text='More'); b.insert_action_group('f', a); return b
    def name(self, head, old, f): a = Adw.AlertDialog(heading=head); e = Gtk.Entry(text=old, activates_default=True); a.set_extra_child(e); a.add_response('no', 'Cancel'); a.add_response('yes', 'Keep'); a.set_default_response('yes'); a.connect('response', lambda _, r: r == 'yes' and e.get_text().strip() and f(e.get_text().strip())); a.present(self)
    def folder(self): self.name('Name of the folder', '', lambda t: self.ask('mkdir', self.then, path=self.path(), name=t))
    def lift(self, x, move=True): self.w.carry = {'from': self.d['id'], 'items': [x], 'move': move}; self.say('Go to the folder where it belongs, on any device, then press "' + ('Move' if move else 'Copy') + ' here".'); self.look()
    def drop(self): c, self.w.carry = self.w.carry, None; self.w.ask('laptop', 'copy', {**c, 'to': self.d['id'], 'folder': self.path()}, lambda ok, s: (self.say(s), GLib.timeout_add(2500, lambda: self.look() and False)))
    def trash(self, x): a = Adw.AlertDialog(heading=f'Delete {x["name"]}?', body='Phones have no bin: it is gone for good.'); a.add_response('no', 'Cancel'); a.add_response('yes', 'Delete'); a.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE); a.connect('response', lambda _, r: r == 'yes' and self.ask('trash', self.then, path=x['path'])); a.present(self)
    def pick(self):
        def got(x, r):
            try: self.go([f.get_path() for f in x.open_multiple_finish(r) if f.get_path()])
            except GLib.Error: pass
        Gtk.FileDialog(title='Send files').open_multiple(self, None, got)
    def go(self, paths):
        if not self.way: self.say('Open a folder first.'); return
        import os; self.w.ask('laptop', 'copy', {'from': 'laptop', 'items': [{'path': p, 'name': os.path.basename(p.rstrip('/')), 'dir': os.path.isdir(p), 'size': 0 if os.path.isdir(p) else os.path.getsize(p)} for p in paths], 'to': self.d['id'], 'folder': self.path()}, lambda ok, s: ok or self.say(s)); self.say('Sending…'); GLib.timeout_add(2500, lambda: self.look() and False)

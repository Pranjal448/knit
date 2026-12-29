"""The phone is the scanner: its camera is seen here, pages are taken from here and become one PDF."""
import io, os, shutil, threading, time
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk
from . import paper
from .link import Link
from .rooms import button, esc
def texture(im): b = im.convert('RGB'); return Gdk.MemoryTexture.new(b.width, b.height, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(b.tobytes()), b.width * 3)
class Crop(Gtk.Widget):
    """The photo with four corners to drag."""
    def __init__(self, page, changed):
        super().__init__(hexpand=True, vexpand=True, width_request=420, height_request=420, overflow=Gtk.Overflow.HIDDEN); from PIL import Image, ImageOps; im = ImageOps.exif_transpose(Image.open(page['path'])).convert('RGB'); im.thumbnail((1200, 1200)); self.t = texture(im); self.size = im.size; self.p = page; self.c = [list(x) for x in page['corners']]; self.at = None; self.done = changed; g = Gtk.GestureDrag(); g.connect('drag-begin', self.begin); g.connect('drag-update', self.move); g.connect('drag-end', lambda *_: (setattr(self, 'at', None), self.keep())); self.add_controller(g); self.update_property([Gtk.AccessibleProperty.LABEL], ['Photo with four corners to drag'])
    def keep(self): self.p['corners'] = [tuple(x) for x in self.c]; self.done()
    def place(self): W, H, (w, h) = self.get_width(), self.get_height(), self.size; z = max(.01, min((W - 30) / w, (H - 30) / h)); return z, (W - w * z) / 2, (H - h * z) / 2
    def spots(self): z, x, y = self.place(); return [(x + a * self.size[0] * z, y + b * self.size[1] * z) for a, b in self.c]
    def do_snapshot(self, s):
        z, x, y = self.place(); r = Graphene.Rect(); r.init(x, y, self.size[0] * z, self.size[1] * z); s.append_texture(self.t, r); p = self.spots(); main, white = Gdk.RGBA(), Gdk.RGBA(); main.parse('#17706b'); white.parse('white'); b = Gsk.PathBuilder(); b.move_to(*p[0]); [b.line_to(*q) for q in p[1:]]; b.close(); s.append_stroke(b.to_path(), Gsk.Stroke.new(3), main)
        for q in p: b = Gsk.PathBuilder(); m = Graphene.Point(); m.init(*q); b.add_circle(m, 9); c = b.to_path(); s.append_fill(c, Gsk.FillRule.WINDING, white); s.append_stroke(c, Gsk.Stroke.new(3), main)
    def begin(self, g, x, y): p = self.spots(); d = [(a - x) ** 2 + (b - y) ** 2 for a, b in p]; i = d.index(min(d)); self.at = i if d[i] < 45 ** 2 else None
    def move(self, g, dx, dy):
        if self.at is None: return
        _, x, y = g.get_start_point(); z, ox, oy = self.place(); self.c[self.at] = [min(1, max(0, (x + dx - ox) / (self.size[0] * z))), min(1, max(0, (y + dy - oy) / (self.size[1] * z)))]; self.queue_draw()
class Scan(Adw.Window):
    def __init__(self, w, d):
        super().__init__(application=w.get_application(), title=f'Scan with {d["name"]}', default_width=900, default_height=680); self.w = w; self.sid = None; self.pages = []; self.n = 0; self.home = GLib.dir_make_tmp('knit-scan-XXXXXX'); h = Adw.HeaderBar(); self.save = button('Save as PDF', self.store, css=['suggested-action']); self.save.set_sensitive(False); h.pack_end(self.save); self.words = Gtk.ToggleButton(label='Searchable', active=bool(shutil.which('ocrmypdf')), visible=bool(shutil.which('ocrmypdf')), tooltip_text='Reads the words, so that the PDF can be searched. Takes some seconds a page'); h.pack_end(self.words)
        self.pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, hexpand=True, vexpand=True); self.wait = Adw.StatusPage(icon_name='camera-photo-symbolic', title='Allow it on the phone', description='Tap the question of Knit there. Then lay the page under the camera.'); self.stack = Gtk.Stack(); self.stack.add_named(self.wait, 'wait'); self.stack.add_named(self.pic, 'pic'); bar = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=12); self.shot = button('Take the page', self.take, 'camera-photo-symbolic', ['pill', 'suggested-action']); self.light = Gtk.ToggleButton(icon_name='weather-clear-symbolic', tooltip_text='Light', valign=Gtk.Align.CENTER); self.light.connect('toggled', lambda b: self.put(torch=b.get_active())); z = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, .02); z.set_size_request(130, -1); z.set_tooltip_text('Zoom'); z.connect('value-changed', lambda z: self.put(zoom=round(z.get_value(), 2))); [bar.append(x) for x in (self.light, self.shot, z)]; self.shot.set_sensitive(False)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); left.append(self.stack); left.append(bar); self.list = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2, min_children_per_line=2, valign=Gtk.Align.START, margin_top=10, margin_start=8, margin_end=8, row_spacing=8, column_spacing=8); self.hint = Gtk.Label(label='Pages appear here.\nPress one to change it.', css_classes=['dim-label'], justify=Gtk.Justification.CENTER, margin_top=40); right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=330); right.append(self.hint); right.append(Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)); b = Gtk.Box(); b.append(left); b.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)); b.append(right); self.toast = Adw.ToastOverlay(child=b); v = Adw.ToolbarView(content=self.toast); v.add_top_bar(h); self.set_content(v); self.connect('close-request', self.bye); w.heard.add(self.came); k = Gtk.EventControllerKey(); k.connect('key-pressed', lambda c, v, *_: v == Gdk.KEY_space and self.sid and (self.take(), True)[1]); self.add_controller(k)
        try: self.l = Link({'ch': 'scan', 'of': d['id']}, self.said, self.frame, self.gone)
        except OSError: self.l = None; self.gone()
    def say(self, t): self.toast.add_toast(Adw.Toast(title=esc(t), timeout=4)); return False
    def put(self, **k): self.sid and self.l and self.l.put(k)
    def said(self, m):
        if m.get('ok') is False: self.wait.set_title('No scanner'); self.wait.set_description(m.get('say') or ''); self.l.over = True
        elif m.get('sid'): self.sid = m['sid']; self.shot.set_sensitive(True); self.wait.set_title('Starting the camera…'); self.wait.set_description('')
        elif 'torch' in m: self.light.set_sensitive(bool(m['torch']))
        elif m.get('say'): self.say(m['say'])
    def frame(self, d):   # in the reading thread
        try: t = Gdk.Texture.new_from_bytes(GLib.Bytes.new(d))
        except GLib.Error: return
        GLib.idle_add(lambda: (self.pic.set_paintable(t), self.stack.set_visible_child_name('pic')) and False)
    def gone(self): self.sid = None; self.shot.set_sensitive(False); self.stack.set_visible_child_name('wait'); self.wait.set_title('The phone has stopped'); self.wait.set_description('The pages that you have can still be saved.')
    def take(self):
        if not self.shot.get_sensitive(): return
        self.put(shoot=True); self.shot.set_sensitive(False); GLib.timeout_add(6000, lambda: self.sid and self.shot.set_sensitive(True) and False)
    def came(self, m):
        """A full photo has arrived as a file; it is moved out of Downloads into the scan."""
        if m.get('t') != 'page' or m.get('sid') != self.sid or not self.sid: return
        self.n += 1; p = os.path.join(self.home, f'{self.n}.jpg'); shutil.move(m['path'], p); self.shot.set_sensitive(True)
        def work():
            from PIL import Image, ImageOps
            try: x = {'path': p, 'corners': paper.corners(ImageOps.exif_transpose(Image.open(p))), 'turn': 0, 'look': 'colour'}; t = texture(paper.make(x, 700))
            except Exception as e: GLib.idle_add(self.say, f'The photo could not be read: {e}'); return
            GLib.idle_add(lambda: self.add(x, t) and False)
        threading.Thread(target=work, daemon=True).start()
    def add(self, x, t):
        self.hint.set_visible(False); self.pages.append(x); x['pic'] = Gtk.Picture(paintable=t, content_fit=Gtk.ContentFit.CONTAIN, width_request=140, height_request=180); b = Gtk.Button(child=x['pic'], css_classes=['flat'], tooltip_text='Change this page'); b.connect('clicked', lambda *_: self.edit(x)); x['w'] = b; self.list.append(b); self.told()
    def told(self): n = len(self.pages); self.save.set_sensitive(n > 0); self.save.set_label('Save as PDF' if n < 2 else f'Save {n} pages'); self.put(pages=n)
    def draw(self, x): threading.Thread(target=lambda: (t := texture(paper.make(x, 700)), GLib.idle_add(lambda: x['pic'].set_paintable(t) and False)), daemon=True).start()
    def edit(self, x):
        d = Adw.Dialog(title=f'Page {self.pages.index(x) + 1}', content_width=620, content_height=720); c = Crop(x, lambda: self.draw(x)); looks = ['colour', 'grey', 'black', 'photo']; t = Adw.ToggleGroup(homogeneous=True); [t.add(Adw.Toggle(name=n, label=l)) for n, l in zip(looks, ('Colour', 'Grey', 'Black and white', 'As the photo'))]; t.set_active_name(x['look']); t.connect('notify::active-name', lambda *_: (x.update(look=t.get_active_name()), self.draw(x))); r = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        def shift(by): i = self.pages.index(x); j = i + by; 0 <= j < len(self.pages) and (self.pages.insert(j, self.pages.pop(i)), self.order(), d.set_title(f'Page {j + 1}'))
        def turn(): x.update(turn=(x['turn'] + 90) % 360); self.draw(x); self.say('Turned')
        for a in (button(None, lambda: shift(-1), 'go-previous-symbolic', tip='Earlier'), button(None, lambda: shift(1), 'go-next-symbolic', tip='Later'), button('Turn', turn, 'object-rotate-right-symbolic'), button('Whole photo', lambda: (setattr(c, 'c', [[0, 0], [1, 0], [1, 1], [0, 1]]), c.keep(), c.queue_draw())), button('Remove', lambda: (self.pages.remove(x), self.order(), self.told(), d.close()), 'user-trash-symbolic', ['destructive-action'])): r.append(a)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=14, margin_end=14, margin_bottom=14); [b.append(q) for q in (c, t, r)]; v = Adw.ToolbarView(content=b); v.add_top_bar(Adw.HeaderBar()); d.set_child(v); d.present(self); self.editing = c
    def order(self):
        while (c := self.list.get_first_child()): c.set_child(None); self.list.remove(c)
        [self.list.append(x['w']) for x in self.pages]
    def store(self):
        f = Gtk.FileDialog(title='Save as PDF', initial_name=time.strftime('Scan %Y-%m-%d %H.%M.pdf'))
        def got(x, r):
            try: self.write(x.save_finish(r).get_path())
            except GLib.Error: pass
        f.save(self, None, got)
    def write(self, path):
        path += '' if path.lower().endswith('.pdf') else '.pdf'; self.save.set_sensitive(False); words = self.words.get_active(); self.say('Making the PDF, and reading its words…' if words else 'Making the PDF…'); l = [{k: x[k] for k in ('path', 'corners', 'turn', 'look')} for x in self.pages]
        def work():
            try: ok = paper.pdf(l, path, words); s = 'Saved' + (' and searchable' if ok else ', but its words could not be read' if words else '')
            except Exception as e: s = f'Not saved: {e}'
            GLib.idle_add(lambda: (self.save.set_sensitive(True), self.say(s), s.startswith('Saved') and self.w.open(path)) and False)
        threading.Thread(target=work, daemon=True).start()
    def bye(self, *_):
        if self.pages and not getattr(self, 'sure', False):
            a = Adw.AlertDialog(heading='Close the scan?', body='Pages that were not saved are lost.'); a.add_response('no', 'Stay'); a.add_response('yes', 'Close'); a.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE); a.connect('response', lambda _, r: r == 'yes' and (setattr(self, 'sure', True), self.close())); a.present(self); return True
        self.put(end=True); self.w.heard.discard(self.came); self.l and self.l.close(); shutil.rmtree(self.home, ignore_errors=True); return False

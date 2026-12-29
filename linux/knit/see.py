"""A window with the screen of a phone: the mouse is the finger, the keyboard types there."""
import os, sys, threading, time
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); gi.require_version('Gst', '1.0'); from gi.repository import Adw, Gdk, GLib, Gst, Gtk
from .link import Link
SPECIAL = {Gdk.KEY_BackSpace, Gdk.KEY_Delete, Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab, Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Home, Gdk.KEY_End, Gdk.KEY_Escape}
class See(Adw.Window):
    def __init__(self, app, device, ask, port=''):
        super().__init__(application=app, title=device['name'], default_width=430, default_height=900); Gst.init(None); self.of = device['id']; self.size = (1080, 2340); self.pictures = 0; self.src = self.pl = self.film = None; self.lock = threading.Lock()
        self.port = port; head = Adw.HeaderBar(); b = lambda icon, tip, f: self.button(icon, tip, f); [head.pack_start(b(i, t, lambda t=k: self.put('g', t))) for i, t, k in (() if port else (('go-previous-symbolic', 'Back (Esc or right click)', 'back'), ('go-home-symbolic', 'Home', 'home'), ('view-app-grid-symbolic', 'Open apps', 'recents')))]
        [head.pack_end(b(i, t, lambda v=v: ask(self.of, 'volume', v))) for i, t, v in (() if port or not ask else (('audio-volume-high-symbolic', 'Louder', 'up'), ('audio-volume-low-symbolic', 'Quieter', 'down')))]; self.rec = Gtk.ToggleButton(icon_name='media-record-symbolic', tooltip_text='Record this screen (no sound)', focus_on_click=False, sensitive=False); self.rec.connect('toggled', lambda t: self.record(t.get_active())); head.pack_end(self.rec); head.pack_end(b('view-fullscreen-symbolic', 'Whole screen (F11)', self.full)); self.pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, hexpand=True, vexpand=True, focusable=True); self.pic.update_property([Gtk.AccessibleProperty.LABEL], ['Screen of ' + device['name']])
        self.wait = Adw.StatusPage(icon_name='phone-symbolic', title='Allow it on the device', description=f'{device["name"]} now asks whether its screen may be shown.' if not port else 'The device may ask its owner first.'); self.stack = Gtk.Stack(); self.stack.add_named(self.wait, 'wait'); self.stack.add_named(self.pic, 'pic'); self.toast = Adw.ToastOverlay(child=self.stack); v = Adw.ToolbarView(content=self.toast); v.add_top_bar(head); self.bar = v; self.set_content(v)
        d = Gtk.GestureDrag(button=1); d.connect('drag-begin', lambda g, x, y: (self.pic.grab_focus(), self.touch('d', x, y))); d.connect('drag-update', lambda g, x, y: self.touch('m', g.get_start_point()[1] + x, g.get_start_point()[2] + y)); d.connect('drag-end', lambda g, x, y: self.put('t', 0, 'u')); d.connect('cancel', lambda *_: self.put('t', 0, 'u')); self.pic.add_controller(d)
        r = Gtk.GestureClick(button=3); r.connect('pressed', lambda *_: self.put('g', 'back')); self.pic.add_controller(r); s = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES); s.connect('scroll', self.wheel); self.pic.add_controller(s); self.sx = self.sy = 0; self.later = None; self.mx = self.my = .5; o = Gtk.EventControllerMotion(); o.connect('motion', lambda _, x, y: self.over(x, y)); self.pic.add_controller(o); self.ask = ask; self.wire = None
        self.zoom = Gtk.ToggleButton(icon_name='zoom-in-symbolic', tooltip_text='The wheel zooms, for maps and games (or hold Ctrl)', focus_on_click=False); port or head.pack_start(self.zoom); self.ear = Gtk.ToggleButton(icon_name='audio-headphones-symbolic', tooltip_text='Its sound here', focus_on_click=False); self.ear.connect('toggled', lambda t: self.hear(t.get_active())); ask and not port and not self.of.startswith('up/') and head.pack_end(self.ear)
        k = Gtk.EventControllerKey(); im = Gtk.IMMulticontext(); im.set_client_widget(self.pic); k.set_im_context(im); im.connect('commit', lambda _, t: t.isprintable() and self.put('x', t)); k.connect('key-pressed', self.key); self.pic.add_controller(k); self.im = im; self.connect('close-request', self.bye)
        try: self.l = Link({'ch': 'screen', 'of': self.of, 'w': 1080, 'fps': 60, 'rate': 12000, **({'port': port} if port else {})}, self.said, self.frame, self.gone)
        except OSError: self.l = None; self.gone()
    def button(self, icon, tip, f): b = Gtk.Button(icon_name=icon, tooltip_text=tip, focus_on_click=False); b.connect('clicked', lambda *_: f()); return b
    def put(self, *o): self.l and not (self.port and o[0] not in ('idr', 'ack')) and self.l.put(list(o))
    def full(self): self.unfullscreen() if self.is_fullscreen() else self.fullscreen(); self.bar.set_reveal_top_bars(self.is_fullscreen())
    def said(self, m):
        if 'size' in m:
            if not self.pl: self.begin()
            old = self.size; t = int(m.get('turn') or 0); self.size = tuple(m['size'])[::-1 if t in (90, 270) else 1]; self.flip.set_property('method', {90: 1, 180: 2, 270: 3}.get(t, 0)) if self.pl else None; w, h = self.size
            if self.stack.get_visible_child_name() == 'wait' or (old[0] > old[1]) != (w > h): z = min(900 / max(w, h), 1); self.is_fullscreen() or self.is_maximized() or self.set_default_size(int(w * z) if w < h else 1000, int(h * z) + 46 if w < h else int(1000 * h / w) + 46)
            self.stack.set_visible_child_name('pic'); self.pic.grab_focus(); self.rec.set_sensitive(True)
            if self.film and old != self.size: self.cut(); self.record(True)  # turned: a film has one size, so a second one goes on
            if m.get('reach') and not self.wire and not self.ear.get_active(): self.ear.set_active(True)
            if m.get('locked'): self.toast.add_toast(Adw.Toast(title='It is locked. Type its PIN and press Enter. Android may hide that page.', timeout=8))
            if not m.get('hands', True): self.toast.add_toast(Adw.Toast(title='You can look. To touch: Knit on the device, Settings, "Let my devices control this one".', timeout=10))
        elif m.get('ok') is False: self.wait.set_title('Not shown'); self.wait.set_description(m.get('say') or ''); self.l.over = True
    def gone(self):
        self.rec.set_active(False); self.rec.set_sensitive(False)
        if self.stack.get_visible_child_name() == 'pic': self.stack.set_visible_child_name('wait')
        self.wait.set_title('It has ended'); self.wait.set_description('The device stopped showing its screen, or the connection was lost.')
    def begin(self):   # the sink gives its picture only to the main loop
        self.pl = Gst.parse_launch('appsrc name=in is-live=true format=time do-timestamp=true caps=video/x-h264,stream-format=byte-stream,alignment=au ! h264parse ! avdec_h264 max-threads=1 ! queue max-size-buffers=2 leaky=downstream ! videoconvert n-threads=2 ! videoflip name=flip ! gtk4paintablesink name=out sync=false'); self.pic.set_paintable(self.pl.get_by_name('out').get_property('paintable')); self.flip = self.pl.get_by_name('flip'); self.pl.set_state(Gst.State.PLAYING); self.src = self.pl.get_by_name('in'); self.put('idr')
    def frame(self, d):   # in the reading thread
        self.put('ack', 1, 0)
        with self.lock:
            if (f := self.film) and (d[0] or f['begun']): b = Gst.Buffer.new_wrapped(d[9:]); now = time.monotonic_ns(); f['begun'] = f['begun'] or now; b.pts = b.dts = now - f['begun']; f['src'].emit('push-buffer', b)
        if self.src and (d[0] or self.pictures): self.src.emit('push-buffer', Gst.Buffer.new_wrapped(d[9:])); self.pictures += 1
    def record(self, on):
        """The pictures as they come, straight to the disk; nothing is computed anew."""
        if not on: return self.cut()
        if self.film: return
        from . import acts; os.makedirs(acts.films(), exist_ok=True); name = ''.join(c if c.isalnum() or c in ' -_' else ' ' for c in self.get_title()).strip()[:40] or 'Phone'; path = os.path.join(acts.films(), f'{name} {time.strftime("%Y-%m-%d %H.%M.%S")}.mp4'); raw = path[:-4] + '.recording.mkv'
        pl = Gst.parse_launch('appsrc name=in format=time caps=video/x-h264,stream-format=byte-stream,alignment=au ! h264parse ! matroskamux ! filesink name=o'); pl.get_by_name('o').set_property('location', raw); pl.set_state(Gst.State.PLAYING); self.film = {'pl': pl, 'src': pl.get_by_name('in'), 'raw': raw, 'path': path, 'begun': 0}; self.put('idr')
    def cut(self):
        with self.lock: f, self.film = self.film, None
        if not f: return
        def end():
            from . import film; f['src'].emit('end-of-stream'); good = f['begun'] and f['pl'].get_bus().timed_pop_filtered(10 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR); f['pl'].set_state(Gst.State.NULL); p = f['path']
            if not f['begun']: os.path.exists(f['raw']) and os.remove(f['raw']); return
            if good and film.into_mp4(f['raw'], p, False): os.remove(f['raw'])
            else: p = p[:-4] + '.mkv'; os.replace(f['raw'], p)
            GLib.idle_add(self.saved, p)
        t = threading.Thread(target=end); t.start(); return t
    def saved(self, p): t = Adw.Toast(title='Saved in Videos, Knit' if '/Knit' in p else 'Saved: ' + os.path.basename(p), button_label='Show'); t.connect('button-clicked', lambda *_: Gtk.FileLauncher.new(__import__('gi').repository.Gio.File.new_for_path(p)).open_containing_folder(self, None, None)); self.toast.add_toast(t); return False
    def touch(self, how, x, y):
        W, H, (w, h) = self.pic.get_width(), self.pic.get_height(), self.size; z = min(W / w, H / h) or 1; fx, fy = (x - (W - w * z) / 2) / (w * z), (y - (H - h * z) / 2) / (h * z)
        if how == 'd' and not (0 <= fx <= 1 and 0 <= fy <= 1): return
        self.put('t', 0, how, max(0, min(1, fx)), max(0, min(1, fy)))
    def over(self, x, y): W, H, (w, h) = self.pic.get_width(), self.pic.get_height(), self.size; z = min(W / w, H / h) or 1; self.mx, self.my = (max(0, min(1, (p - (s - q * z) / 2) / (q * z))) for p, s, q in ((x, W, w), (y, H, h)))
    def hear(self, on):
        """What it plays comes out of the main loudspeaker of this laptop."""
        self.wire = on; self.ask('laptop', 'plug' if on else 'unplug', {'from': [self.of, 'sound'], 'to': ['laptop', 'main'], 'brief': True} if on else 'brief:' + self.of, lambda ok, t: ok or self.toast.add_toast(Adw.Toast(title=t or 'No sound')))
    def wheel(self, c, dx, dy):
        if dy and (self.zoom.get_active() or c.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK): self.put('zoom', round(1.18 ** (-dy if c.get_unit() == Gdk.ScrollUnit.WHEEL else -dy / 30), 4), self.mx, self.my); return True
        k = 1 if c.get_unit() == Gdk.ScrollUnit.SURFACE else 45; self.sx += dx * k; self.sy += dy * k
        if not self.later: self.later = GLib.timeout_add(60, self.rolled)
        return True
    def rolled(self): self.later = None; self.put('s', self.sx, self.sy, False, self.mx, self.my); self.sx = self.sy = 0; return False
    def key(self, c, val, code, state):
        if val == Gdk.KEY_F11: self.full(); return True
        if state & Gdk.ModifierType.CONTROL_MASK:
            if val in (Gdk.KEY_v, Gdk.KEY_V): self.get_clipboard().read_text_async(None, self.paste); return True
            return False
        if val in SPECIAL: self.put('k', int(val), 1); return True
        return False
    def paste(self, c, r):
        try: t = c.read_text_finish(r)
        except GLib.Error: return
        t and self.put('x', t)
    def bye(self, *_):
        self.wire and self.hear(False); self.l and self.l.close(); self.cut()
        if self.pl: self.pl.set_state(Gst.State.NULL)
        return False

def watch(of, port='', name=''):
    """A window of its own with the picture of one device: started by the hub when somebody plugs something into this screen."""
    a = Adw.Application(application_id=None); a.connect('activate', lambda a: See(a, {'id': of, 'name': name or 'Knit'}, None, port).present()); return a.run([])

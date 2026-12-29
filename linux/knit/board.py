"""Watches the clipboard while its owner wants a history, and fills it with pictures, files and formatted text. A process of its own on the X11 side, where GNOME tells every change without a window.
stdout: JSON lines {kind: text|html|image|files, …}; stdin: the same, to be put into the clipboard."""
import base64, json, os, sys, threading
os.environ['GDK_BACKEND'] = 'x11'
import gi; gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0'); from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk
from .shelf import SECRET
class Board:
    def __init__(self): self.c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); self.last = None; self.mine = 0.0; self.keep = None; self.win = Gtk.OffscreenWindow(); self.win.realize(); self.c.connect('owner-change', lambda *_: GLib.timeout_add(60, self.look)); threading.Thread(target=self.hear, daemon=True).start()
    def say(self, x): sys.stdout.write(json.dumps(x, ensure_ascii=False) + '\n'); sys.stdout.flush()
    def look(self):
        ok, t = self.c.wait_for_targets(); names = [x.name() for x in t] if ok else []
        if any(s in n for n in names for s in SECRET): self.say({'kind': 'secret'}); return False
        raw = lambda n: (lambda s: s.get_data() if s else None)(self.c.wait_for_contents(Gdk.Atom.intern(n, False))); x = None
        if 'text/uri-list' in names or 'x-special/gnome-copied-files' in names:
            l = [Gio.File.new_for_uri(u).get_path() for u in (raw('text/uri-list') or b'').decode(errors='replace').split() if u.startswith('file:')]; l = [p for p in l if p]
            if l: x = {'kind': 'files', 'paths': l[:100]}
        if not x and 'image/png' in names:
            d = raw('image/png')
            if d and len(d) < 12 << 20: x = {'kind': 'image', 'data': base64.b64encode(d).decode()}
        if not x:
            s = self.c.wait_for_text()
            if s and s.strip(): x = {'kind': 'text', 'text': s[:500000]}; h = raw('text/html') if 'text/html' in names else None; h and len(h) < 500000 and x.update(html=h.decode('utf-16' if h[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8', 'replace'))
        k = x and (x.get('text') or x.get('data') or x.get('paths'))
        if x and k != self.last: self.last = k; self.say(x)
        return False
    def hear(self):
        for l in sys.stdin:
            try: GLib.idle_add(self.put, json.loads(l))
            except ValueError: pass
        GLib.idle_add(Gtk.main_quit)
    def put(self, x):
        k = x.get('kind'); self.keep = x
        if k == 'image':
            try: p = GdkPixbuf.PixbufLoader(); p.write(base64.b64decode(x['data'])); p.close(); self.c.set_image(p.get_pixbuf()); self.last = x['data']
            except GLib.Error: self.say({'put': False}); return False
        elif k == 'files' or x.get('html'):
            t = {'files': '\n'.join(x.get('paths', [])), 'text': x.get('text', '')}[k if k == 'files' else 'text']; uris = [GLib.filename_to_uri(p) for p in x.get('paths', [])]; self.last = x.get('paths') or t; l = [Gtk.TargetEntry.new(n, 0, 0) for n in (('text/uri-list', 'x-special/gnome-copied-files') if k == 'files' else ('text/html',))] + [Gtk.TargetEntry.new(n, 0, 0) for n in ('text/plain;charset=utf-8', 'UTF8_STRING', 'text/plain', 'STRING')]
            owner(self.c, l, lambda n: ('\r\n'.join(uris) + '\r\n' if n == 'text/uri-list' else 'copy\n' + '\n'.join(uris) if n.startswith('x-special') else x['html'] if n == 'text/html' else t).encode())
        else: self.last = x.get('text', ''); self.c.set_text(self.last, -1)
        self.say({'put': True}); return False
def owner(clip, targets, give):
    """GTK 3 gives Python no set_with_data; a hidden widget owns the clipboard instead."""
    w = owner.w = Gtk.Invisible(); a = Gdk.SELECTION_CLIPBOARD
    for t in targets: Gtk.selection_add_target(w, a, Gdk.Atom.intern(t.target, False), 0)
    w.connect('selection-get', lambda _, s, i, tm: s.set(s.get_target(), 8, give(s.get_target().name()))); Gtk.selection_owner_set(w, a, 0)
if __name__ == '__main__': GLib.set_prgname('Knit clipboard'); Board(); Gtk.main()

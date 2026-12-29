import gi, time; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk, GLib
def go(a):
    w = Gtk.ApplicationWindow(application=a, default_width=1100, default_height=500); l = Gtk.Label(); w.set_child(l); w.present()
    GLib.timeout_add(33, lambda: l.set_markup(f'<span font="150">{time.time() % 100:.1f}</span>') or True)
a = Gtk.Application(application_id='test.clock'); a.connect('activate', go); a.run()

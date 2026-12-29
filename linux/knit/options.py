"""The settings page of the window."""
import json, os, secrets, subprocess, threading
import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Adw, Gio, GLib, Gtk
from . import apps, away, disk, trust
from .rooms import button, esc
KEYS = 'org.gnome.settings-daemon.plugins.media-keys'; SPOT = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/knit-cut/'
def shortcut(on=None):
    """Ctrl Alt P stops everything: an own shortcut of GNOME. Says whether it is there."""
    s = Gio.Settings.new(KEYS); l = list(s.get_strv('custom-keybindings'))
    if on is None: return SPOT in l
    if on: k = Gio.Settings.new_with_path(KEYS + '.custom-keybinding', SPOT); k.set_string('name', 'Knit: stop everything'); k.set_string('command', 'knit cut'); k.set_string('binding', '<Control><Alt>p')
    s.set_strv('custom-keybindings', [x for x in l if x != SPOT] + ([SPOT] if on else [])); Gio.Settings.sync(); return on
def run(*a): r = subprocess.run(a, capture_output=True, text=True); return r.returncode == 0, (r.stdout + r.stderr).strip()
def card():
    """The Wi-Fi card, for the direct link."""
    ok, t = run('nmcli', '-t', '-f', 'DEVICE,TYPE', 'device'); return next((x.split(':')[0] for x in t.splitlines() if x.endswith(':wifi')), None) if ok else None
def show(w):
    d = Adw.PreferencesDialog(title='Settings', content_width=560, content_height=720, search_enabled=True); get = trust.setting; P = Adw.PreferencesPage; G = Adw.PreferencesGroup
    def switch(g, title, sub, key, first=False, then=None): r = Adw.SwitchRow(title=title, subtitle=sub, active=bool(get(key, first))); r.set_subtitle_lines(4); r.connect('notify::active', lambda r, _: (w.set(**{key: r.get_active()}), then and then(r.get_active()))); g.add(r); return r
    def days(g, title, key, first, of): r = Adw.ComboRow(title=title, model=Gtk.StringList.new([f'{n} days' if n > 1 else 'A day' if n else 'Not at all' for n in of])); v = get(key, first); r.set_selected(of.index(v) if v in of else 0); r.connect('notify::selected', lambda r, _: w.set(**{key: of[r.get_selected()]})); g.add(r)
    def rows(g, items, gone):
        """A list whose lines can be taken away; gives a function that adds one."""
        def add(t, sub, v): r = Adw.ActionRow(title=esc(t), subtitle=esc(sub)); r.add_suffix(button(None, lambda: (g.remove(r), gone(v)), 'user-trash-symbolic', ['flat'], f'Remove {t}')); g.add(r)
        [add(*x) for x in items]; return add
    # this laptop
    p = P(title='This laptop', icon_name='computer-symbolic', name='laptop'); g = G(); p.add(g); ready = 'Ready: choose "Knit camera 1" in your video app'; r = Adw.ActionRow(title='Cameras of other devices, for every program', subtitle=ready if w.camera_there else 'Needs your password once'); g.add(r)
    if not w.camera_there: b = button('Set up', lambda: go(), css=['suggested-action']); r.add_suffix(b)
    def go(): b.set_sensitive(False); w.n += 1; w.asks[w.n] = lambda ok, s, _: (w.say(s), r.set_subtitle(ready if ok else 'Needs your password once'), b.set_sensitive(not ok), b.set_visible(not ok)); w.l and w.l.put({'t': 'camera', 'n': w.n})
    switch(g, 'Smoother picture, 60 a second', "Normally about 40. This rearranges GNOME's screens for a moment. Save your work before you try it the first time", 'smooth'); x = Adw.SwitchRow(title='Ready from log-in on', subtitle='Knit waits in the background for your devices', active=run('systemctl', '--user', 'is-enabled', 'knit.service')[1] == 'enabled'); x.connect('notify::active', lambda x, _: run('systemctl', '--user', 'enable' if x.get_active() else 'disable', 'knit.service')); g.add(x)
    x = Adw.SwitchRow(title='Ctrl Alt P stops everything', subtitle='Ends every live picture, sound and control at once, and pauses sharing', active=shortcut()); x.connect('notify::active', lambda x, _: shortcut(x.get_active())); g.add(x)
    g = G(title='Shared folders', description='Your devices can look into these, fetch, add, rename and delete there. What is hidden stays hidden, and nothing else can be reached.'); p.add(g); switch(g, 'Pendrives, cards and USB disks too', 'They appear on your devices as soon as they are plugged in, and go when you take them out', 'drives', True); folders = [os.path.expanduser(q) for q in (get('folders') if get('folders') is not None else disk.roots())]; gone = lambda q: (folders.remove(q), w.set(folders=folders)); add = rows(g, [(os.path.basename(q) or q, q, q) for q in folders], gone)
    def got(x, r):
        try: q = x.select_folder_finish(r).get_path()
        except GLib.Error: return
        home = os.path.expanduser('~'); put = lambda: q not in folders and (folders.append(q), w.set(folders=folders), add(os.path.basename(q), q, q))
        if not q: return
        if q != home and (home + '/').startswith(q.rstrip('/') + '/'): d.add_toast(Adw.Toast(title='That would share the system itself. Choose your home folder, a disk, or a folder.')); return
        if q == home:
            a = Adw.AlertDialog(heading='Share your whole home folder?', body='Every device that may look into shared folders can then read, change and delete all your documents, pictures and projects. Hidden files, where programs keep passwords, stay shut.'); a.add_response('no', 'Cancel'); a.add_response('yes', 'Share all of it'); a.set_response_appearance('yes', Adw.ResponseAppearance.DESTRUCTIVE); a.connect('response', lambda _, r: r == 'yes' and put()); a.present(d); return
        put()
    g.set_header_suffix(button('Add', lambda: Gtk.FileDialog(title='Share a folder').select_folder(w, None, got), 'list-add-symbolic', ['flat'])); d.add(p)
    # privacy
    p = P(title='Privacy', icon_name='security-high-symbolic', name='privacy'); g = G(title='Private apps', description='While one of these is open, devices see a cover instead of this screen, and cannot steer.'); p.add(g); private = list(get('private', [])); names = {a['id']: a['name'] for a in apps.listing()}; add2 = rows(g, [(names.get(a, a), '', a) for a in private], lambda a: (private.remove(a), w.set(private=private)))
    def choose():
        q = Adw.Dialog(title='Private app', content_width=420, content_height=560); box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['boxed-list'], margin_top=8, margin_bottom=14, margin_start=14, margin_end=14); s = Gtk.SearchEntry(); box.set_filter_func(lambda r: s.get_text().lower() in r.get_title().lower()); s.connect('search-changed', lambda *_: box.invalidate_filter())
        for a in sorted(apps.listing(), key=lambda x: x['name'].lower()):
            if a['id'] in private: continue
            r = Adw.ActionRow(title=esc(a['name']), activatable=True); r.connect('activated', lambda _, a=a: (private.append(a['id']), w.set(private=private), add2(a['name'], '', a['id']), q.close())); box.append(r)
        h = Adw.HeaderBar(title_widget=s); v = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER)); v.add_top_bar(h); q.set_child(v); q.present(d)
    g.set_header_suffix(button('Add', choose, 'list-add-symbolic', ['flat'])); g = G(title='Clipboard'); p.add(g); switch(g, 'Keep a history', 'Text, pictures and files that you copy, only on this laptop', 'clips'); days(g, 'Forget after', 'clipdays', 1, [1, 3, 7, 30]); switch(g, 'Leave out what looks like a password', 'What password managers mark as secret is always left out', 'clipsecret', True); switch(g, 'Copy on all devices at once', 'Text that you copy here is on your phones too, and the other way round while Knit is open there', 'clipsync', then=lambda v: trust.settle(clipsync_wish=v))
    g = G(title='Notifications'); p.add(g); switch(g, 'Show those of my phones', 'If you have allowed it on the phone', 'notes', True); days(g, 'Keep in the inbox', 'notedays', 7, [0, 1, 7, 30]); switch(g, "Send this laptop's notifications to my devices", '', 'notesout'); off = list(get('notesoff', [])); off and rows(g, [(q, 'Silenced app. Take it off the list to hear from it again', q) for q in off], lambda q: (off.remove(q), w.set(notesoff=off))); d.add(p)
    # connection
    p = P(title='Connection', icon_name='network-wireless-symbolic', name='connection'); g = G(title='From anywhere', description='Your devices also find this laptop over mobile data or in another Wi-Fi. The laptop must be on. Knit looks for a direct way; where there is none, public relays of the project iroh pass the encrypted data on. They cannot read it, but they see the internet addresses of your devices. No account is needed.'); p.add(g); x = Adw.SwitchRow(title='Over the internet', subtitle='Off', active=bool(get('away')), sensitive=away.can()); x.connect('notify::active', lambda x, _: w.set(away=x.get_active())); g.add(x)
    def heard(m):
        if m.get('t') == 'awaynow': x.set_subtitle(m['say'] + ('. Devices that connect now remember the way' if m['say'] == 'Ready' else '')); code.set_visible(bool(m['v'])); code.ticket = m['v']
    code = Adw.ActionRow(title='Name of this laptop on the internet', subtitle='For another computer that is far away: "Belong to another computer", then paste it there', visible=False); code.add_suffix(button('Copy', lambda: (w.get_clipboard().set(code.ticket), d.add_toast(Adw.Toast(title='Copied'))), css=['flat'])); g.add(code); w.heard.add(heard); d.connect('closed', lambda *_: w.heard.discard(heard)); w.l and w.l.put({'t': 'awaynow'})
    g = G(title='Your own way', description='If you have your own VPN between the devices, or your router passes the port on, write the address here; devices learn it when they connect at home, and use it when they are away.'); p.add(g); e = Adw.EntryRow(title='Address that also works from outside', text=get('outside') or '', show_apply_button=True); g.add(e); e.connect('apply', lambda e: (w.set(outside=e.get_text().strip()), d.add_toast(Adw.Toast(title='Kept' if trust.outside() or not e.get_text().strip() else 'This does not look like an address.')))); g.add(Adw.ActionRow(title=f'Port {trust.PORT}, TCP', subtitle='Everything is encrypted, and only paired devices get an answer'))
    g = G(title='Direct link', description='Without any router: the laptop opens its own Wi-Fi, and the phone joins it. While it is on, this laptop leaves its present Wi-Fi, so there is no internet unless a cable is in.'); p.add(g); i = card(); on = run('nmcli', '-t', '-f', 'NAME', 'connection', 'show', '--active')[1].splitlines(); r = Adw.ActionRow(title='Own Wi-Fi', subtitle='On' if 'Knit link' in on else 'Off' if i else 'This laptop has no Wi-Fi card'); g.add(r); b2 = button('Stop' if 'Knit link' in on else 'Start', lambda: threading.Thread(target=link, daemon=True).start()); b2.set_sensitive(bool(i)); r.add_suffix(b2)
    def link():
        GLib.idle_add(b2.set_sensitive, False)
        if b2.get_label() == 'Stop': ok, s = run('nmcli', 'connection', 'down', 'Knit link'); run('nmcli', 'connection', 'delete', 'Knit link'); GLib.idle_add(lambda: (r.set_subtitle('Off'), b2.set_label('Start'), b2.set_sensitive(True)) and False); return
        key = ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(12)); ok, s = run('nmcli', 'device', 'wifi', 'hotspot', 'ifname', i, 'con-name', 'Knit link', 'ssid', 'Knit-' + os.uname().nodename[:20], 'password', key); run('nmcli', 'connection', 'modify', 'Knit link', 'connection.autoconnect', 'no')
        def done():
            b2.set_sensitive(True)
            if not ok: d.add_toast(Adw.Toast(title=esc(s[-160:] or 'It did not start.'))); return False
            from .window import Code; b2.set_label('Stop'); r.set_subtitle(f'On. Name Knit-{os.uname().nodename[:20]}, password {key}'); a = Adw.AlertDialog(heading='Join this Wi-Fi with the phone', body='Point its camera at the code.'); c = Code(); c.show(f'WIFI:T:WPA;S:Knit-{os.uname().nodename[:20]};P:{key};;'); a.set_extra_child(c); a.add_response('ok', 'Close'); a.present(d); return False
        GLib.idle_add(done)
    d.add(p); d.present(w); return d

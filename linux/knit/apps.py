"""The programs of this laptop: what there is, what runs, start and close, and the files used last."""
import glob, os, re, signal, subprocess, time, urllib.parse
from gi.repository import Gio, GLib
def shown(): return [a for a in Gio.AppInfo.get_all() if a.should_show() and isinstance(a, Gio.DesktopAppInfo)]
def scopes():
    """GNOME puts every program it starts into a group of its own; its name tells which one it is."""
    out = {}
    for p in glob.glob(f'/sys/fs/cgroup/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/app.slice/**/*-*', recursive=True):
        n = os.path.basename(p); n = re.sub(r'^dbus-:[\d.]+-(.+)@\d+\.service$', r'app-\1.service', n); m = re.match(r'app-(?:gnome-|flatpak-|knit-)?(.+?)(?:-\d+)?(?:@[^.]*)?\.(?:scope|service)$', n)
        if not m or n.startswith('app-org.gnome.Shell') or '@autostart' in n: continue
        try: ids = [int(x) for f in glob.glob(p + '/**/cgroup.procs', recursive=True) + [p + '/cgroup.procs'] for x in open(f).read().split()]
        except OSError: ids = []
        i = m[1].encode().decode('unicode_escape', 'replace') if '\\x' in m[1] else m[1]
        if ids: out.setdefault(i, set()).update(ids)
    return out
def names():
    """Short names of all that runs, for rules like 'when a game starts'."""
    out = set(scopes())
    for p in glob.glob('/proc/[0-9]*/comm'):
        try: os.stat(p).st_uid == os.getuid() and out.add(open(p).read().strip())
        except OSError: pass
    return out
def match(name, run): n = name.lower().removesuffix('.desktop'); return any(n == r.lower() or n == r.lower().split('.')[-1] for r in run)
def listing():
    run = scopes(); low = {k.lower(): v for k, v in run.items()}; out = []
    for a in shown():
        i = a.get_id().removesuffix('.desktop'); ic = a.get_icon(); out.append({'id': i, 'name': a.get_display_name(), 'icon': ic.to_string() if ic else '', 'on': i.lower() in low, 'what': (a.get_categories() or '').split(';')[0]})
    return sorted(out, key=lambda x: (not x['on'], x['name'].lower()))
def start(i, files=()):
    a = next((a for a in shown() if a.get_id() in (i, i + '.desktop')), None)
    if not a: return False, 'This app is not on the laptop.'
    return spawn(['gio', 'launch', a.get_filename(), *files], a.get_id().removesuffix('.desktop')), f'{a.get_display_name()} starts'
COUNT = [int(time.time()) % 100000]
def spawn(cmd, name='run', cwd=None):
    """Starts something in a group of its own, so that it stays when Knit is started anew."""
    COUNT[0] += 1; safe = re.sub(r'[^A-Za-z0-9_.]', '_', name)[:80]; full = ['systemd-run', '--user', '--scope', '--quiet', '--collect', f'--unit=app-knit-{safe}-{os.getpid()}{COUNT[0]}.scope', *cmd] if os.environ.get('KNIT_SOCKET') is None else cmd
    try: subprocess.Popen(full, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=cwd or os.path.expanduser('~')); return True
    except OSError: return False
def close(i):
    """Asks politely; what is not saved, the app itself asks about on the laptop."""
    ids = next((v for k, v in scopes().items() if k.lower() == i.lower()), None)
    if not ids: return False, 'It is not running.'
    kids = {p for p in ids if parent(p) in ids}; n = 0
    for p in ids - kids or ids:
        try: os.kill(p, signal.SIGTERM); n += 1
        except OSError: pass
    return n > 0, 'It was asked to close'
def parent(p):
    try: return int(open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()[1])
    except (OSError, IndexError, ValueError): return 0
def recent(most=40):
    import gi; from xml.etree import ElementTree as E
    p = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'recently-used.xbel')
    try: l = E.parse(p).getroot().findall('bookmark')
    except (OSError, E.ParseError): return []
    out = []
    for b in sorted(l, key=lambda b: b.get('modified') or '', reverse=True):
        u = urllib.parse.urlparse(b.get('href') or ''); f = urllib.parse.unquote(u.path)
        if u.scheme == 'file' and os.path.isfile(f): out.append({'path': f, 'name': os.path.basename(f), 'when': b.get('modified'), 'size': os.path.getsize(f)})
        if len(out) >= most: break
    return out
def icon(name, size=64):
    """The picture of an app as PNG."""
    import glob as g
    if name.startswith('/') and name.endswith('.png') and os.path.exists(name): return open(name, 'rb').read()
    base = [os.path.expanduser('~/.local/share/icons'), '/usr/share/icons', '/var/lib/flatpak/exports/share/icons', '/var/lib/snapd/desktop/icons']
    for d in base:
        for th in ('hicolor', 'Yaru', 'Adwaita'):
            for s in (f'{size}x{size}', '128x128', '96x96', '48x48', '256x256', '512x512'):
                p = f'{d}/{th}/{s}/apps/{name}.png'
                if os.path.exists(p): return open(p, 'rb').read()
    v = name if name.startswith('/') and name.endswith('.svg') else next((p for d in base for th in ('hicolor', 'Yaru', 'Adwaita') for p in g.glob(f'{d}/{th}/scalable/apps/{name}.svg')), None)
    v = v or next((p for p in (f'/usr/share/pixmaps/{name}.png', f'/usr/share/pixmaps/{name}.svg') if os.path.exists(p)), None)
    if v and v.endswith('.png'): return open(v, 'rb').read()
    if v:
        try:
            import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
            return bytes(GdkPixbuf.Pixbuf.new_from_file_at_scale(v, size, size, True).save_to_bufferv('png', [], [])[1])
        except Exception: return None

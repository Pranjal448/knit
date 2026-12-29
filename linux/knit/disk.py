"""The folders of this laptop that its owner shares with the devices. Nothing outside them can be reached, not even through a link."""
import mimetypes, os, shutil, time
from . import drives, trust
def roots():
    """The chosen folders, and what is plugged in right now."""
    l = trust.setting('folders')
    if l is None: from .hub import downloads; l = [downloads()]
    l = [os.path.realpath(os.path.expanduser(p)) for p in l if os.path.isdir(os.path.expanduser(p))]; return list(dict.fromkeys(l + ([x['path'] for x in drives.listing() if x['out']] if trust.setting('drives', True) else [])))
def under(r, q):
    """Below q, and not in anything hidden there: that is where programs keep keys and passwords."""
    q = q.rstrip('/'); return r == q or r.startswith(q + '/') and not any(x.startswith('.') for x in r[len(q) + 1:].split('/'))
def ok(path, new=False):
    """The real path, if it lies in a shared folder."""
    p = os.path.expanduser(str(path)); r = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p)) if new else os.path.realpath(p)
    if '\0' in p or (new and os.path.basename(p) in ('', '.', '..')): raise PermissionError
    if not any(under(r, q) for q in roots()): raise PermissionError
    return r
def about(p):
    s = os.stat(p); d = os.path.isdir(p); return {'path': p, 'name': os.path.basename(p) or p, 'dir': d, 'size': 0 if d else s.st_size, 'when': int(s.st_mtime), 'mime': '' if d else mimetypes.guess_type(p)[0] or ''}
def root(p):
    s = os.statvfs(p); x = next((x for x in drives.listing() if x['path'] == p), None); home = p == os.path.expanduser('~'); return {**about(p), 'root': True, 'kind': 'drive' if x else 'folder', **({'name': x['name'], 'eject': x['out']} if x else {'name': 'Home folder'} if home else {}), 'free': s.f_bavail * s.f_frsize, 'space': s.f_blocks * s.f_frsize, 'locked': not os.access(p, os.W_OK)}
def ls(path=None, own=False):
    if not path: return [root(p) for p in roots()]
    p = os.path.realpath(path) if own else ok(path); out = []
    with os.scandir(p) as it:
        for e in it:
            if e.name.startswith('.') or e.name.endswith('.part'): continue
            try: out.append(about(os.path.join(p, e.name)))
            except OSError: pass
            if len(out) >= 5000: break
    return sorted(out, key=lambda x: (not x['dir'], x['name'].lower()))
def find(words, path=None, most=200):
    out, w, end = [], str(words).lower().split(), time.monotonic() + 6
    if not w: return []
    for r in [ok(path)] if path else roots():
        for d, dirs, files in os.walk(r):
            dirs[:] = [x for x in dirs if not x.startswith('.') and x not in ('node_modules', '__pycache__')]
            for n in dirs + files:
                if all(x in n.lower() for x in w) and not n.startswith('.'):
                    try: out.append(about(os.path.join(d, n)))
                    except OSError: pass
            if len(out) >= most or time.monotonic() > end: return out[:most]
    return out
def folder(path, name, other=False):
    p = ok(os.path.join(str(path), str(name).replace('/', '_')), True)
    if other and os.path.lexists(p): from .hub import free_name; p = ok(free_name(ok(path), str(name)), True)
    os.mkdir(p); return p
def rename(path, name):
    p = ok(path); q = ok(os.path.join(os.path.dirname(p), str(name).replace('/', '_')), True)
    if p in roots(): raise PermissionError
    if os.path.lexists(q): raise FileExistsError
    os.rename(p, q); return q
def move(path, to):
    p, d = ok(path), ok(to); q = os.path.join(d, os.path.basename(p))
    if p in roots() or (d + '/').startswith(p + '/'): raise PermissionError
    if os.path.lexists(q): raise FileExistsError
    shutil.move(p, q); return q
def trash(path):
    from gi.repository import Gio; p = ok(path)
    if p in roots(): raise PermissionError
    return Gio.File.new_for_path(p).trash(None)
def small(path, size=256):
    """A little picture of a photo, film or page, as JPEG; from GNOME's own store if it has one."""
    import subprocess; p = ok(path); m = mimetypes.guess_type(p)[0] or ''
    try:
        if m.startswith('image/'):
            import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
            b = GdkPixbuf.Pixbuf.new_from_file_at_scale(p, size, size, True); b = b.apply_embedded_orientation() or b; return bytes(b.save_to_bufferv('jpeg', ['quality'], ['80'])[1]) if not b.get_has_alpha() else bytes(b.save_to_bufferv('png', [], [])[1])
        if m.startswith('video/'): r = subprocess.run(['ffmpeg', '-v', 'quiet', '-ss', '2', '-i', p, '-frames:v', '1', '-vf', f'scale={size}:-2', '-f', 'mjpeg', '-'], capture_output=True, timeout=8); return r.stdout or None
        if m == 'application/pdf' and shutil.which('pdftoppm'): r = subprocess.run(['pdftoppm', '-jpeg', '-f', '1', '-l', '1', '-scale-to', str(size), p, '-'], capture_output=True, timeout=8); return r.stdout or None
    except Exception: return None
WHY = {PermissionError: 'That is not shared, or it cannot be written.', FileNotFoundError: 'It is not there any more.', FileExistsError: 'There is already something with this name.', NotADirectoryError: 'That is not a folder.', IsADirectoryError: 'That is a folder.'}
def do(act, a):
    v = a.get('v') if isinstance(a.get('v'), dict) else {}
    try:
        if act == 'ls': return True, '', ls(v.get('path'))
        if act == 'find': return True, '', find(v.get('words', ''), v.get('path'))
        if act == 'mkdir': return True, 'The folder is there', folder(v.get('path'), v.get('name'), v.get('other'))
        if act == 'eject': return *drives.eject(ok(v.get('path'))), None
        if act == 'rename': return True, 'Renamed', rename(v.get('path'), v.get('name'))
        if act == 'move': return True, 'Moved', move(v.get('path'), v.get('to'))
        if act == 'trash': trash(v.get('path')); return True, 'In the laptop\'s bin', None
        if act == 'small': import base64; b = small(v.get('path')); return bool(b), '', base64.b64encode(b).decode() if b else None
        if act == 'openfile': import subprocess; p = ok(v.get('path')); subprocess.Popen(['xdg-open', p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); return True, 'Opened on the laptop', None
    except Exception as e: return False, next((w for t, w in WHY.items() if isinstance(e, t)), 'That did not work.'), None
    return False, 'The laptop does not know how to do that.', None

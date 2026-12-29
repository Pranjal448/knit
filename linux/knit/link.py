"""The window's connections to the hub on this laptop."""
import hashlib, json, mimetypes, os, shutil, socket, struct, subprocess, tempfile, threading
from gi.repository import GLib
PATH = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', os.environ.get('KNIT_SOCKET', 'knit.sock'))
class Link:
    """Messages arrive in the main loop."""
    def __init__(self, hello, said=None, data=None, end=None):
        self.said, self.data, self.end = said, data, end; self.lock = threading.Lock(); self.over = False; self.s = socket.socket(socket.AF_UNIX); self.s.connect(PATH); self.put(hello); threading.Thread(target=self.read, daemon=True).start()
    def put(self, x):
        k = 0 if isinstance(x, (dict, list)) else 1; d = json.dumps(x).encode() if k == 0 else x
        try:
            with self.lock: self.s.sendall(struct.pack('>IB', len(d), k) + d)
            return True
        except OSError: return False
    def some(self, n):
        b = bytearray()
        while len(b) < n:
            d = self.s.recv(min(1 << 20, n - len(b)))
            if not d: raise OSError
            b += d
        return bytes(b)
    def get(self): n, k = struct.unpack('>IB', self.some(5)); d = self.some(n); return (1, d) if k else (0, json.loads(d))
    def read(self):
        try:
            while True:
                k, d = self.get()
                if k: self.data and self.data(d)
                elif self.said: GLib.idle_add(lambda d=d: self.said(d) and False)
        except (OSError, ValueError): pass
        if self.end and not self.over: GLib.idle_add(lambda: self.end() and False)
    def close(self):
        self.over = True
        try: self.s.shutdown(socket.SHUT_RDWR); self.s.close()
        except OSError: pass
def send(to, paths, told=lambda ok, say: None, **more):
    """Sends files one after the other; folders are packed. Runs in its own thread."""
    good = 0; paths = list(paths)
    for i, p in enumerate(paths):
        tmp = None; say = ''
        try:
            if os.path.isdir(p): tmp = tempfile.mkdtemp(prefix='knit-', dir='/var/tmp'); p = shutil.make_archive(os.path.join(tmp, os.path.basename(p.rstrip('/')) or 'folder'), 'zip', p)
            with open(p, 'rb') as f:
                l = Link.__new__(Link); l.lock = threading.Lock(); l.s = socket.socket(socket.AF_UNIX); l.s.connect(PATH); l.put({'ch': 'file', 'to': to, 'name': os.path.basename(p), 'size': os.fstat(f.fileno()).st_size, 'mime': mimetypes.guess_type(p)[0] or '', 'count': len(paths), 'left': len(paths) - 1 - i, **more}); a = l.get()[1]
                if a.get('go'):
                    h = hashlib.sha256()
                    while (d := f.read(1 << 18)):
                        h.update(d)
                        if not l.put(d): break
                    l.put({'end': 1, 'sha': h.hexdigest()}); a = l.get()[1]
                l.s.close(); good += bool(a.get('ok')); say = a.get('say') or ''
                if not a.get('ok'): told(False, f'{os.path.basename(p)}: {say or "not sent"}')
        except PermissionError: told(False, f'{os.path.basename(p)} may not be read.')
        except (OSError, ValueError, struct.error) as e: told(False, f'{os.path.basename(p)}: the connection was lost.')
        finally: tmp and shutil.rmtree(tmp, ignore_errors=True)
    if good: told(True, 'Sent' if good == 1 else f'{good} files sent')
    return good == len(paths)

def once(m):
    """One order from the command line; without one, the state of everything."""
    l = Link.__new__(Link); l.lock = threading.Lock(); l.s = socket.socket(socket.AF_UNIX); l.s.settimeout(70)
    try: l.s.connect(PATH); l.put({'ch': 'main'}); l.get()
    except OSError: return ({} if m is None else (False, 'Knit is not running.'))
    if m is None:
        while (x := l.get()[1]).get('t') != 'all': pass
        l.s.close(); return x
    l.put({**m, 'n': 1})
    if m['t'] == 'cut': l.put({'t': 'ping'}); return True, 'Everything has ended, and sharing is paused.'
    while (x := l.get()[1]).get('t') != 'done': pass
    l.s.close(); return x['ok'], x.get('say') or 'Done'

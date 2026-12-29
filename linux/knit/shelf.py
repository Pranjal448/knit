"""What passed through: notifications, clipboard entries, files and links. Kept in ~/.local/share/knit, for you alone, and only as long as you want."""
import base64, hashlib, json, os, threading, time
from . import trust
HOME = os.path.join(os.environ.get('KNIT_DATA') or os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'knit'), 'shelf')
class Shelf:
    def __init__(self, name, most): self.path, self.most = os.path.join(HOME, name + '.json'), most; self.lock = threading.RLock(); self.dirty = False; self.l = self.read(); self.n = max([x.get('n', 0) for x in self.l], default=0)
    def read(self):
        try: l = json.load(open(self.path)); return [x for x in l if isinstance(x, dict)]
        except (OSError, ValueError): return []
    def save(self):
        with self.lock: self.dirty = False; os.makedirs(HOME, 0o700, exist_ok=True); fd = os.open(self.path + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); f = os.fdopen(fd, 'w'); json.dump(self.l, f, ensure_ascii=False); f.close(); os.replace(self.path + '.new', self.path)
    def add(self, **x):
        with self.lock: self.n += 1; x = {'n': self.n, 'at': int(time.time()), **x}; self.l.insert(0, x); self.trim(); self.dirty = True; return x
    def drop(self, x):
        self.l.remove(x); p = x.get('own')
        if p and os.path.dirname(p) == HOME:
            try: os.remove(p)
            except OSError: pass
    def trim(self, keep=0):
        """keep: seconds; what is pinned stays."""
        with self.lock:
            old = [x for x in self.l if not x.get('pin')]
            for x in old[self.most:] + ([x for x in old[:self.most] if time.time() - x['at'] > keep] if keep else []): self.drop(x); self.dirty = True
    def get(self, n): return next((x for x in self.l if x['n'] == n), None)
    def find(self, words='', most=200): w = str(words or '').lower().split(); return [x for x in self.l if all(a in json.dumps({k: v for k, v in x.items() if k not in ('own', 'pic')}, ensure_ascii=False).lower() for a in w)][:most]
    def remove(self, n):
        with self.lock: x = self.get(n); x and self.drop(x); self.dirty = True; return bool(x)
    def clear(self):
        with self.lock: [self.drop(x) for x in list(self.l) if not x.get('pin')]; self.dirty = True
SECRET = ('x-kde-passwordManagerHint', 'application/x-1password', 'com.agilebits.onepassword', 'application/x-bitwarden', 'org.keepassxc')
def looks_secret(t):
    """One word with small and large letters, digits and signs, like a password; or a card or one-time number."""
    t = t.strip()
    if '\n' in t or ' ' in t or not 8 <= len(t) <= 80 or '/' in t or '@' in t[1:-4] and '.' in t: return bool(4 <= len(t) <= 8 and t.isdigit())
    return sum((any(c.islower() for c in t), any(c.isupper() for c in t), any(c.isdigit() for c in t), any(not c.isalnum() for c in t))) >= 3 and len(set(t)) > 6

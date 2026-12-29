"""Between devices that are not in the same network: over the internet, without an account and without opening a port.
dumbpipe (made of iroh) finds a direct way through both routers. Where there is none, a public relay passes the bytes on. It cannot read them: they are encrypted
from device to device, and inside that goes Knit's own encryption with the certificate that was seen when pairing. Off until its owner switches it on."""
import asyncio, base64, ctypes, os, re, secrets, signal, socket, sys, time
from . import trust
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pipe', 'dumbpipe')
def can(): return os.path.isfile(TOOL) and os.access(TOOL, os.X_OK) and os.uname().machine == 'x86_64'
def _with_us(): ctypes.CDLL(None).prctl(1, signal.SIGTERM)   # it ends when Knit ends
def short(ticket):
    """Only the name, which stays the same for ever. Where that is just now, is looked up when it is needed."""
    t = ticket.removeprefix('endpoint').upper(); d = base64.b32decode(t + '=' * (-len(t) % 8)); return 'endpoint' + base64.b32encode(d[:33] + b'\0').decode().rstrip('=').lower()
def good(t): return bool(re.fullmatch(r'endpoint[a-z2-7]{40,80}', str(t or '')))
class Away:
    """This laptop, reachable from anywhere."""
    def __init__(self, tell): self.tell = tell; self.p = None; self.ticket = ''; self.word = 'Off'
    async def run(self):
        while True:
            if not (trust.setting('away') and can()): self.set('', 'Off'); await asyncio.sleep(2); continue
            key = trust.read('away.json', {}).get('key')
            if not key: key = secrets.token_hex(32); import json; trust.write('away.json', json.dumps({'key': key}))
            self.set(self.ticket, 'Looking for a way out…'); e = {**os.environ, 'IROH_SECRET': key}; e.pop('RUST_LOG', None); self.p = p = await asyncio.create_subprocess_exec(TOOL, 'listen-tcp', '--host', f'127.0.0.1:{trust.PORT}', stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, env=e, preexec_fn=_with_us)
            async def read():
                bad = False
                while (l := await p.stderr.readline()):
                    l = l.decode('utf-8', 'replace'); bad = bad or 'Failed to connect to the home relay' in l; m = re.search(r'\b(endpoint[a-z2-7]{40,})', l)
                    if m: self.set(short(m[1]), 'Ready, but without internet right now' if bad else 'Ready')
            r = asyncio.ensure_future(read()); began = time.monotonic()
            try:
                while p.returncode is None and trust.setting('away'): await asyncio.sleep(1)
            finally:
                r.cancel()
                if p.returncode is None: p.terminate(); await p.wait()
            if trust.setting('away') and time.monotonic() - began < 5: await asyncio.sleep(10)
    def set(self, t, w):
        if (t, w) != (self.ticket, self.word): self.ticket, self.word = t, w; self.tell()
class Way:
    """The way to another computer: a door on this one that leads there."""
    def __init__(self): self.p, self.port, self.to = None, 0, ''
    async def door(self, ticket):
        if self.p and self.p.returncode is None and self.to == ticket: return self.port
        self.close(); s = socket.socket(); s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]; s.close(); self.to = ticket; e = {k: v for k, v in os.environ.items() if k not in ('IROH_SECRET', 'RUST_LOG')}
        self.p = await asyncio.create_subprocess_exec(TOOL, 'connect-tcp', '--addr', f'127.0.0.1:{self.port}', ticket, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL, env=e, preexec_fn=_with_us)
        for _ in range(100):
            try: r, w = await asyncio.open_connection('127.0.0.1', self.port); w.close(); return self.port
            except OSError: await asyncio.sleep(.1)
        raise OSError('no way out')
    def close(self):
        if self.p and self.p.returncode is None: self.p.terminate()
        self.p = None

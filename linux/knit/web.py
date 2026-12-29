"""The same port also answers browsers: one page, and a WebSocket that carries the same frames. So every device with a browser can take part."""
import asyncio, base64, hashlib, json, mimetypes, os, re, struct, time
from urllib.parse import quote
from . import wire
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web'); FILES = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'), '/files.js': ('files.js', 'text/javascript; charset=utf-8'), '/sound.js': ('sound.js', 'text/javascript; charset=utf-8')}
SAFE = "Content-Security-Policy: default-src 'none'; script-src 'self'; worker-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; img-src data: 'self'; media-src blob: 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nPermissions-Policy: camera=(self), microphone=(self), display-capture=(self), gamepad=(self)\r\nCache-Control: no-cache\r\n"
async def serve(r, w, hub):
    """Gives out the page, or returns a line when the browser wants one."""
    try:
        try: head = (b'GET ' + await asyncio.wait_for(r.readuntil(b'\r\n\r\n'), 10)).decode('latin-1')
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError): w.close(); return None
        first, *rest = head.split('\r\n'); path = first.split(' ')[1].split('?')[0]; h = {k.strip().lower(): v.strip() for k, _, v in (x.partition(':') for x in rest)}
        if path == '/ws' and h.get('upgrade', '').lower() == 'websocket' and h.get('origin') == 'https://' + h.get('host', '') and h.get('sec-websocket-key'):
            a = base64.b64encode(hashlib.sha1((h['sec-websocket-key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode(); w.write(f'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {a}\r\n\r\n'.encode()); return Web(r, w)
        if path.startswith('/get/'): await file(w, hub, path.split('/')[2], h.get('range', '')); w.close(); return None
        name, kind = FILES.get(path, (None, 'text/plain')); d = open(os.path.join(HERE, name), 'rb').read() if name else b'Not here.'; w.write(f'HTTP/1.1 {"200 OK" if name else "404 Not Found"}\r\nContent-Type: {kind}\r\nContent-Length: {len(d)}\r\nConnection: close\r\n{SAFE}\r\n'.encode() + d); await w.drain(); w.close()
    except (ConnectionError, OSError): w.close()
    return None
async def file(w, hub, key, span):
    """One file for a browser that has a ticket for it; from any place in it, so that films can be moved through."""
    from .haul import No
    who, name, dev, path, title, kind, until = hub.tickets.get(key) or (None,) * 6 + (0,); over = lambda: None; tmp = None
    if until < time.monotonic() or who not in hub.trust.devices or hub.trust.right(who, 'disk') == 'no': w.write(b'HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\nThis link is used up. Go back to Knit and choose the file again.'); await w.drain(); return
    m = re.fullmatch(r'bytes=(\d+)-(\d*)', span); a = int(m[1]) if m else 0
    try:
        if dev == 'laptop':
            if os.path.isdir(path): import shutil, tempfile; tmp = tempfile.mkdtemp(prefix='knit-', dir='/var/tmp'); path = await asyncio.to_thread(shutil.make_archive, os.path.join(tmp, 'folder'), 'zip', path); title += '.zip'
            size = os.path.getsize(path); f = open(path, 'rb'); f.seek(min(a, size)); more = lambda: asyncio.to_thread(f.read, 1 << 18); over = f.close
        else:
            head, line, done = await hub.fetched(who, name, dev, path, a); size, kind = int(head.get('size') or 0), kind or head.get('mime') or ''; over = done
            async def more(): x = await line.get(); return x[1] if x and x[0] else b''
        kind = kind or mimetypes.guess_type(title)[0] or ''; kind = kind if re.fullmatch(r'(image|video|audio)/[\w.+-]+', kind) and 'svg' not in kind else 'application/octet-stream'
        if m and a >= size: w.write(f'HTTP/1.1 416 Range Not Satisfiable\r\nContent-Range: bytes */{size}\r\nConnection: close\r\n\r\n'.encode()); await w.drain(); return
        b = min(int(m[2]), size - 1) if m and m[2] else size - 1; left = b - a + 1
        w.write((f'HTTP/1.1 {"206 Partial Content" if m else "200 OK"}\r\n' + (f'Content-Range: bytes {a}-{b}/{size}\r\n' if m else '') + f"Content-Type: {kind}\r\nContent-Length: {left}\r\nAccept-Ranges: bytes\r\nContent-Disposition: attachment; filename*=UTF-8''{quote(title, safe='')}\r\nX-Content-Type-Options: nosniff\r\nContent-Security-Policy: sandbox; default-src 'none'\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n").encode())
        while left > 0 and (d := await more()): w.write(d[:left]); left -= len(d[:left]); await w.drain()
    except (No, OSError) as e:
        if not w.is_closing() and not isinstance(e, ConnectionError): w.write(b'HTTP/1.1 503 Service Unavailable\r\nContent-Type: text/plain; charset=utf-8\r\nConnection: close\r\n\r\n' + str(e if isinstance(e, No) else 'The file cannot be read.').encode())
    finally:
        over()
        if tmp: import shutil; shutil.rmtree(tmp, ignore_errors=True)
class Web(wire.Line):
    """Text messages are JSON, the others data."""
    async def one(self):
        a, b = await self.r.readexactly(2); n = b & 127; n = struct.unpack('>H', await self.r.readexactly(2))[0] if n == 126 else struct.unpack('>Q', await self.r.readexactly(8))[0] if n == 127 else n
        if not b & 128 or n > wire.LIMIT: raise ConnectionError
        k = await self.r.readexactly(4); d = await self.r.readexactly(n); return a, (int.from_bytes(d, 'little') ^ int.from_bytes((k * (n // 4 + 1))[:n], 'little')).to_bytes(n, 'little')
    async def get(self):
        whole, kind = b'', 0
        try:
            while True:
                a, d = await self.one(); op = a & 15
                if op == 8: return None
                if op == 9: self.raw(10, d); continue
                if op == 10: continue
                kind = op or kind; whole += d
                if len(whole) > wire.LIMIT: return None
                if a & 128: return (1, whole) if kind == 2 else (0, json.loads(whole))
        except (asyncio.IncompleteReadError, ConnectionError, OSError, ValueError): return None
    def raw(self, op, d): n = len(d); self.w.write(bytes([128 | op]) + (bytes([n]) if n < 126 else b'\x7e' + struct.pack('>H', n) if n < 65536 else b'\x7f' + struct.pack('>Q', n))); self.w.write(d)
    def put(self, x):
        if self.shut or self.w.is_closing(): return
        try: self.raw(1, json.dumps(x, ensure_ascii=False, separators=(',', ':')).encode()) if isinstance(x, (dict, list)) else self.raw(2, x)
        except (ConnectionError, RuntimeError, OSError): self.close()

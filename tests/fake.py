"""A phone made of Python, for tests of the hub."""
import asyncio, hashlib, json, os, ssl, struct, sys, urllib.parse; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux'))
from knit import trust, wire
class Phone:
    def __init__(self, i='p1', name='Test phone', port=None, print_=None): self.id, self.name, self.key, self.port, self.pin = i, name, None, port or trust.PORT, print_
    async def open(self, hello):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE; r, w = await asyncio.open_connection('127.0.0.1', self.port, ssl=c, limit=wire.LIMIT); d = hashlib.sha256(w.get_extra_info('ssl_object').getpeercert(True)).digest()
        if self.pin and trust.b64(d) != self.pin: raise ssl.SSLError('not the laptop')
        l = wire.Line(r, w); await l.send({'id': self.id, 'name': self.name, 'what': getattr(self, 'what', 'phone'), **({'key': self.key} if self.key else {}), **hello}); return l
    async def pair(self, qr): q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(qr).query)); self.pin = q['f']; l = await self.open({'pair': q['t']}); a = (await l.get())[1]; self.key = a.get('key'); l.close(); return a
    async def ch(self, ch, **k): l = await self.open({'ch': ch, **k}); a = await l.get(); return l, a and a[1]
async def local():
    r, w = await asyncio.open_unix_connection(os.path.join(os.environ['XDG_RUNTIME_DIR'], os.environ['KNIT_SOCKET']), limit=wire.LIMIT); l = wire.Line(r, w); await l.send({'ch': 'main'}); return l
async def until(l, f, t=6):
    async def go():
        while (x := await l.get()):
            if x[0] == 0 and f(x[1]): return x[1]
    try: return await asyncio.wait_for(go(), t)
    except asyncio.TimeoutError: return None

"""Drives a real Chrome that nobody sees, over its debugging port."""
import asyncio, base64, json, os, shutil, struct, subprocess, tempfile, urllib.request
class Page:
    async def begin(self, n, url, *more):
        self.dir = tempfile.mkdtemp(prefix=f'knit-web{n}-'); port = 9400 + n
        self.p = subprocess.Popen(['google-chrome', '--headless=new', f'--remote-debugging-port={port}', f'--user-data-dir={self.dir}', '--no-first-run', '--ignore-certificate-errors', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required', '--window-size=900,1000', '--disable-sync', '--disable-background-networking', *more, 'about:blank'], env={**os.environ, 'NO_AT_BRIDGE': '1', 'DBUS_SESSION_BUS_ADDRESS': 'disabled:', 'DBUS_SYSTEM_BUS_ADDRESS': 'disabled:'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import atexit; atexit.register(self.p.kill)
        for _ in range(100):
            try: l = json.loads(await asyncio.to_thread(lambda: urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=1).read())); t = next(x for x in l if x['type'] == 'page'); break
            except (OSError, StopIteration): await asyncio.sleep(.1)
        self.r, self.w = await asyncio.open_connection('127.0.0.1', port, limit=64 << 20); self.w.write(f'GET {t["webSocketDebuggerUrl"].split(str(port), 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n'.encode()); await self.r.readuntil(b'\r\n\r\n'); self.n = 0; self.wait = {}; self.log = []; self.task = asyncio.ensure_future(self.listen()); await self.do('Runtime.enable'); await self.do('Page.enable'); await self.do('Page.navigate', url=url); await asyncio.sleep(.6); return self
    async def listen(self):
        while True:
            a, b = await self.r.readexactly(2); n = b & 127; n = struct.unpack('>H', await self.r.readexactly(2))[0] if n == 126 else struct.unpack('>Q', await self.r.readexactly(8))[0] if n == 127 else n; m = json.loads(await self.r.readexactly(n))
            if m.get('id') in self.wait: self.wait.pop(m['id']).set_result(m)
            elif m.get('method') in ('Runtime.exceptionThrown', 'Runtime.consoleAPICalled'): self.log.append(json.dumps(m['params'])[:400])
    async def do(self, method, **p): self.n += 1; f = self.wait[self.n] = asyncio.get_running_loop().create_future(); d = json.dumps({'id': self.n, 'method': method, 'params': p}).encode(); k = b'\1\2\3\4'; self.w.write(b'\x81' + (bytes([128 | len(d)]) if len(d) < 126 else b'\xfe' + struct.pack('>H', len(d)) if len(d) < 65536 else b'\xff' + struct.pack('>Q', len(d))) + k + bytes(c ^ k[i % 4] for i, c in enumerate(d))); return (await asyncio.wait_for(f, 20)).get('result')
    async def js(self, code): r = await self.do('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True, userGesture=True); return r['result'].get('value') if 'exceptionDetails' not in r else 'ERROR ' + json.dumps(r['exceptionDetails'])[:300]
    async def shot(self, f): open(f, 'wb').write(base64.b64decode((await self.do('Page.captureScreenshot'))['data']))
    async def until(self, code, t=8):
        for _ in range(int(t * 10)):
            if (v := await self.js(code)): return v
            await asyncio.sleep(.1)
    def close(self): self.task.cancel(); self.w.close(); self.p.terminate(); self.p.wait(10); shutil.rmtree(self.dir, ignore_errors=True)

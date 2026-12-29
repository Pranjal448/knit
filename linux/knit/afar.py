"""A phone that nobody is near: its small helper is started over Android's own developer option, "Wireless debugging", or a cable. The owner switches that on and types the
code that the phone shows. The helper works until the phone is restarted; then it is started again as soon as the option is on and the phone is in the same network."""
import asyncio, os, re, shutil, sys, time
from . import trust
PACKAGE = 'io.github.knit'; PORT = '47813'; START = f'P=$(pm path {PACKAGE} | head -1 | cut -d: -f2); [ -n "$P" ] && CLASSPATH=$P setsid app_process /system/bin --nice-name=knit_helper {PACKAGE}.Helper >/data/local/tmp/knit.log 2>&1 </dev/null & sleep 0.4; echo started'
HOW = 'On the phone: Settings, About, tap "Build number" seven times. Then Settings, System, Developer options, "Wireless debugging": switch it on.'
def tool(): return next((p for p in (os.environ.get('KNIT_ADB'), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pipe', 'adb'), shutil.which('adb')) if p and os.access(p, os.X_OK)), None)
def services(text):
    """What phones in this network announce: [(pairing or connect, address)]."""
    return [(m[1], m[2]) for l in text.splitlines() if (m := re.search(r'_adb-tls-(pairing|connect)\._tcp\.?\s+([0-9.]+:\d+)', l))]
class Afar:
    afar_busy = False; afar_tried = None
    async def adb(self, *a, t=15):
        home = trust.file('adb'); os.makedirs(home, 0o700, exist_ok=True); e = {**os.environ, 'HOME': home, 'ANDROID_USER_HOME': home, 'ANDROID_ADB_SERVER_PORT': PORT, 'ADB_MDNS_OPENSCREEN': '1'}; p = await asyncio.create_subprocess_exec(tool(), *a, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, env=e)
        try: out, _ = await asyncio.wait_for(p.communicate(), t)
        except asyncio.TimeoutError: p.kill(); return False, 'No answer'
        return p.returncode == 0, out.decode('utf-8', 'replace').strip()
    async def afar_seek(self, kind, ip, t):
        """The address under which the phone offers itself; the one with the known address first."""
        end = time.monotonic() + t
        while True:
            l = [a for k, a in services(os.environ.get('KNIT_MDNS') or (await self.adb('mdns', 'services'))[1]) if k == kind]; l.sort(key=lambda a: a.split(':')[0] != ip)
            if l and (l[0].split(':')[0] == ip or len(l) == 1 and not ip or os.environ.get('KNIT_MDNS')): return l[0]
            if time.monotonic() > end: return None
            await asyncio.sleep(.6)
    async def afar_begin(self, dev, code='', at=''):
        """(worked, words)."""
        d = self.on.get(dev)
        if not d: return False, 'That device is not connected right now.'
        for _ in range(30):   # what it is comes a moment after it has connected
            if d.state.get('model'): break
            await asyncio.sleep(.1)
        if d.what not in ('phone', 'tablet') or not d.state.get('model'): return False, 'This works with Android phones and tablets.'
        if not tool(): return False, 'The tool "adb" is missing: sudo apt install adb'
        if d.state.get('reach'): return True, 'It is ready already.'
        if self.afar_busy: return False, 'It is being set up already.'
        code = re.sub(r'\D', '', code); at = at.strip()
        if at and not re.fullmatch(r'[0-9.]{7,15}:\d{2,5}', at): return False, 'The address looks like 192.168.1.20:37000.'
        self.afar_busy = True
        try:
            ip = (d.line.w.get_extra_info('peername') or [''])[0]; ip = '' if ip == '127.0.0.1' else ip
            if code:
                a = at or await self.afar_seek('pairing', ip, 8)
                if not a: return False, 'The phone was not found. Is "Pair device with pairing code" open there, and are both in the same Wi-Fi? You can also type the address that it shows.'
                ok, s = await self.adb('pair', a, code, t=20)
                if 'Successfully paired' not in s: return False, 'The code was not right, or it is not valid any more. Open "Pair device with pairing code" again.'
            return await self.afar_go(dev, d, ip, at.split(':')[0] if at else '')
        finally: self.afar_busy = False; await self.adb('kill-server', t=5)
    async def afar_go(self, dev, d, ip, other):
        a = await self.afar_seek('connect', other or ip, 5); a and await self.adb('connect', a, t=10); end = time.monotonic() + 4; asked = False
        while True:   # a cable needs a yes on the phone
            l = [x.split('\t') for x in (await self.adb('devices'))[1].splitlines() if '\t' in x]; good = [x[0] for x in l if x[1] == 'device']; wait = any(x[1] == 'unauthorized' for x in l)
            if wait and not asked: asked = True; end = time.monotonic() + 40
            if good or time.monotonic() > end: break
            await asyncio.sleep(.5)
        if not good: return False, 'Allow "USB debugging" on the phone, then try again.' if wait else 'The phone does not offer "Wireless debugging". Switch it on, or plug the phone in with a cable and switch on "USB debugging".'
        for s in good:
            if (await self.adb('-s', s, 'shell', 'getprop ro.product.model'))[1] != d.state['model']: continue
            await self.adb('-s', s, 'shell', START, t=12); end = time.monotonic() + 8
            while time.monotonic() < end:
                if (x := self.on.get(dev)) and x.state.get('reach'): return True, 'It is ready. Now choose on the phone who may use it: Knit, Settings, "When I am not near it".' if x.state['reach'] == 1 else 'It is ready.'
                await asyncio.sleep(.2)
        return False, 'The helper did not start on that phone. Is the newest Knit on it?'
    def afar_again(self, dev):
        """The phone was restarted, and its owner has switched the option on again: no code is needed then."""
        d = self.on.get(dev); s = d.state if d else {}; k = (dev, bool(s.get('debug')), bool(s.get('reach')))
        if s.get('reached') and s.get('debug') and not s.get('reach') and self.afar_tried != k and tool(): self.afar_tried = k; asyncio.ensure_future(self.afar_begin(dev))
        elif s.get('reach') or not s.get('debug'): self.afar_tried = None

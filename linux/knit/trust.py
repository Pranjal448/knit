"""Who may connect. The laptop has a certificate of its own; a phone learns its fingerprint from the QR code and gets a key of its own in return."""
import base64, datetime, hashlib, hmac, json, os, re, secrets, socket, ssl, subprocess, time
HOME = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'knit'); PORT = int(os.environ.get('KNIT_PORT', 47810))
b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip('=')
def file(n): return os.path.join(HOME, n)
def write(n, text):
    os.makedirs(HOME, 0o700, exist_ok=True); fd = os.open(file(n) + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f: f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(file(n) + '.new', file(n))
def read(n, other):
    try: return json.load(open(file(n)))
    except (OSError, ValueError): return other
def certificate():
    """Path of certificate and key; made on the first start."""
    c, k = file('cert.pem'), file('key.pem')
    if not (os.path.exists(c) and os.path.exists(k)):
        from cryptography import x509; from cryptography.hazmat.primitives import hashes, serialization as s; from cryptography.hazmat.primitives.asymmetric import ec; from cryptography.x509.oid import NameOID
        key = ec.generate_private_key(ec.SECP256R1()); name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Knit')]); t = datetime.datetime.now(datetime.timezone.utc)
        cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(t - datetime.timedelta(days=2)).not_valid_after(t + datetime.timedelta(days=9000)).sign(key, hashes.SHA256())
        write('key.pem', key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()).decode()); write('cert.pem', cert.public_bytes(s.Encoding.PEM).decode())
    return c, k
def fingerprint(): return hashlib.sha256(ssl.PEM_cert_to_DER_cert(open(certificate()[0]).read())).digest()
def context(): c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.minimum_version = ssl.TLSVersion.TLSv1_2; c.load_cert_chain(*certificate()); return c
def addresses():
    """Where this laptop can be reached from the same network; the tunnel of a VPN is left out."""
    try: l = json.loads(subprocess.run(['ip', '-j', '-4', 'addr'], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.SubprocessError): l = []
    good = [a['local'] for i in l if i.get('operstate') in ('UP', 'UNKNOWN') and i['ifname'] != 'lo' and not i['ifname'].startswith(('docker', 'veth', 'br-', 'virbr', 'CloudflareWARP', 'tun', 'ogs', 'wg')) for a in i.get('addr_info', []) if a.get('local')]
    return good + [x for x in os.environ.get('KNIT_ALSO', '').split(',') if x]
def setting(k, other=None): return read('settings.json', {}).get(k, other)
def settle(**k): write('settings.json', json.dumps({**read('settings.json', {}), **k}, indent=1, ensure_ascii=False))
RIGHTS = {'screen': ('See this screen', 'yes'), 'hands': ('Use mouse and keyboard', 'yes'), 'clip': ('Clipboard and links', 'yes'), 'media': ('Volume, media, brightness', 'yes'), 'file': ('Send files here', 'yes'), 'disk': ('Look into shared folders and pendrives', 'yes'), 'sound': ('Be microphone, camera, loudspeaker', 'yes'), 'lend': ('Use this laptop\'s microphone, camera, keyboard', 'ask'), 'apps': ('Start and control apps', 'yes'), 'run': ('Own commands and workspaces', 'yes'), 'notes': ('Show its notifications here', 'yes'), 'power': ('Lock, sleep, switch off', 'yes'), 'term': ('Terminal (everything you can do)', 'no')}
def outside():
    """An address that also works from elsewhere: the user's own VPN, or a port that the router passes on."""
    v = str(setting('outside') or '').strip(); return [v] if re.fullmatch(r'[0-9A-Za-z.:-]{3,80}', v) else []
class Trust:
    def __init__(self): self.devices = read('devices.json', {}); self.token, self.until = None, 0; self.wrong = {}; self.near = 0.0
    def right(self, i, r): d = self.devices.get(i, {}); return d.get('rights', {}).get(r, 'ask' if r == 'disk' and d.get('what') == 'browser' else RIGHTS[r][1] if r in RIGHTS else 'yes')   # a browser may stand anywhere, so it asks before it sees files
    def allow(self, i, r, v):
        if i in self.devices and r in RIGHTS and v in ('yes', 'no', 'ask'): self.devices[i].setdefault('rights', {})[r] = v; self.save()
    @staticmethod
    def digits(pin, a, b, i):
        """Both sides see the same six digits only if nobody sits between them: each has bound itself before it knew the other's number."""
        return '%06d' % (int.from_bytes(hashlib.sha256(b'knit' + pin + a + b + str(i).encode()).digest()[:8], 'big') % 1000000)
    def welcome(self, hello):
        i, key = str(hello.get('id'))[:64], secrets.token_hex(32)
        if not i or i in ('laptop', 'local'): return None
        old = self.devices.get(i, {}); self.devices[i] = {'name': str(hello.get('name') or 'Phone')[:60], 'what': hello['what'] if hello.get('what') in ('tablet', 'computer', 'browser') else 'phone', 'key': hashlib.sha256(key.encode()).hexdigest(), 'since': int(time.time()), **({'rights': old['rights']} if 'rights' in old else {})}; self.save(); return key
    def save(self): write('devices.json', json.dumps(self.devices, indent=1, ensure_ascii=False))
    def invite(self, away=''):
        """Text of the QR code; good for five minutes and one device."""
        from urllib.parse import quote
        self.token = secrets.token_bytes(16); self.until = time.monotonic() + 300; return f'knit://pair?a={",".join(addresses() + outside())}&p={PORT}&f={b64(fingerprint())}&t={b64(self.token)}&n={quote(socket.gethostname())}' + (f'&w={away}' if away else '')
    def invite_web(self):
        """An address and six digits for the browser of any other device: five minutes, one try."""
        self.code = f'{secrets.randbelow(10 ** 6):06d}'; self.until = time.monotonic() + 300; a = (addresses() or ['127.0.0.1'])[0]; return {'url': f'https://{a}:{PORT}', 'code': self.code, 'link': f'https://{a}:{PORT}/#{self.code}'}
    code = None
    def pair_web(self, hello):
        c, self.code = self.code, None
        if not c or time.monotonic() > self.until or not hmac.compare_digest(c, re.sub(r'\D', '', str(hello.get('code')))): return None
        return self.welcome({**hello, 'what': 'browser'})
    def uninvite(self): self.token = self.code = None
    def pair(self, hello):
        """A new device with the token of the QR code gets a key; None if the token is wrong. A wrong one ends the invitation."""
        t = self.token; self.token = None
        if t is None or time.monotonic() > self.until or not hmac.compare_digest(b64(t), str(hello.get('pair'))): return None
        return self.welcome(hello)
    def knows(self, i, key): d = self.devices.get(str(i)); return bool(d) and hmac.compare_digest(d['key'], hashlib.sha256(str(key).encode()).hexdigest())
    def forget(self, i): self.devices.pop(i, None); self.save()

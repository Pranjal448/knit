"""What this laptop is doing, and the simple things it can be told to do."""
from concurrent.futures import ThreadPoolExecutor
import glob, json, os, re, shutil, socket, subprocess, time
from . import trust
def run(*a, t=6, **k):
    try: r = subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=t, **k); return r.returncode == 0, r.stdout.strip()
    except (OSError, subprocess.SubprocessError): return False, ''
def one(path, other=''):
    try: return open(path).read().strip()
    except OSError: return other
class Laptop:
    def __init__(self): self.last = None
    def cpu(self):
        v = [int(x) for x in one('/proc/stat').split('\n')[0].split()[1:9]]; idle, all = v[3] + v[4], sum(v); old, self.last = self.last, (idle, all)
        return 0 if not old or all == old[1] else round(100 * (1 - (idle - old[0]) / (all - old[1])))
    def state(self):
        m = {l.split(':')[0]: int(l.split()[1]) for l in one('/proc/meminfo').split('\n')[:5]}; d = shutil.disk_usage(os.path.expanduser('~')); out = {'cpu': self.cpu(), 'memory': round(100 * (1 - m['MemAvailable'] / m['MemTotal'])), 'free': d.free, 'space': d.total}
        for b in glob.glob('/sys/class/power_supply/BAT*'): out['battery'] = int(one(b + '/capacity', '0') or 0); out['charging'] = one(b + '/status') in ('Charging', 'Full', 'Not charging')
        t = [int(one(z + '/temp', '0') or 0) // 1000 for z in glob.glob('/sys/class/thermal/thermal_zone*') if one(z + '/type') in ('x86_pkg_temp', 'coretemp', 'acpitz')]
        if t: out['heat'] = max(t)
        out.update(volume()); out['media'] = media(); out['net'] = nets(); out['locked'] = locked(); out['up'] = int(float(one('/proc/uptime', '0').split()[0])); b = light()
        if b is not None: out['light'] = b
        from . import drives, trust; out['drives'] = [{k: x[k] for k in ('path', 'name', 'free', 'space')} for x in drives.listing() if x['out']] if trust.setting('drives', True) else []
        return out
def nets():
    """Network cards that a wake-up call can go to, and how this laptop is connected."""
    out = []
    for p in sorted(glob.glob('/sys/class/net/*')):
        if os.path.exists(p + '/device') and one(p + '/address'): out.append({'mac': one(p + '/address'), 'kind': 'Wi-Fi' if os.path.isdir(p + '/wireless') else 'cable', 'up': one(p + '/operstate') == 'up'})
    return out
def locked(): return 'yes' in run('loginctl', 'show-session', os.environ.get('XDG_SESSION_ID') or 'auto', '-p', 'LockedHint', t=2)[1]
def way(ip):
    """Over which kind of connection an address is reached."""
    m = re.search(r'dev (\S+)', run('ip', 'route', 'get', ip.split('%')[0].removeprefix('::ffff:'), t=2)[1]); d = m[1] if m else ''
    return 'this laptop' if d == 'lo' else 'Wi-Fi' if os.path.isdir(f'/sys/class/net/{d}/wireless') else 'USB cable' if d.startswith(('usb', 'enx', 'rndis')) else 'cable' if os.path.exists(f'/sys/class/net/{d}/device') else 'own VPN' if d else ''
def volume(): r = re.search(r'([\d.]+)(.*MUTED)?', run('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@')[1]); return {'volume': round(float(r[1]) * 100), 'mute': bool(r[2])} if r else {}
def light():
    for b in glob.glob('/sys/class/backlight/*'): return round(100 * int(one(b + '/brightness', '0') or 0) / int(one(b + '/max_brightness', '1') or 1))
def bus(): from gi.repository import Gio; return Gio.bus_get_sync(Gio.BusType.SESSION)
def players():
    from gi.repository import GLib
    try: return [n for n in bus().call_sync('org.freedesktop.DBus', '/', 'org.freedesktop.DBus', 'ListNames', None, None, 0, 1500, None).unpack()[0] if n.startswith('org.mpris.MediaPlayer2.')]
    except GLib.Error: return []
def media():
    """What plays, or played last, and the names of all players."""
    l = sorted(filter(None, map(player, players())), key=lambda p: p['playing'] is False)
    return {**l[0], 'all': [{'on': p['on'], 'name': p['name'], 'title': p['title'], 'playing': p['playing']} for p in l]} if l else None
def player(n):
    from gi.repository import GLib
    try: p = bus().call_sync(n, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', ('org.mpris.MediaPlayer2.Player',)), None, 0, 800, None).unpack()[0]
    except GLib.Error: return None
    m = p.get('Metadata') or {}; num = lambda v: v if isinstance(v, (int, float)) else 0; by = m.get('xesam:artist') or []; out = {'on': n, 'name': n.split('.')[3].capitalize(), 'title': str(m.get('xesam:title') or ''), 'by': ', '.join(by) if isinstance(by, list) else str(by), 'playing': p.get('PlaybackStatus') == 'Playing', 'len': num(m.get('mpris:length')) // 1000000, 'rate': num(p.get('Rate')) or 1, 'vol': round(100 * num(p.get('Volume'))) if 'Volume' in p else None, 'url': str(m.get('xesam:url') or '')[:2000], 'seek': bool(p.get('CanSeek')), 'track': str(m.get('mpris:trackid') or '/')}
    try: out['pos'] = bus().call_sync(n, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', ('org.mpris.MediaPlayer2.Player', 'Position')), None, 0, 500, None).unpack()[0] // 1000000
    except (GLib.Error, TypeError): out['pos'] = 0
    return out
def press(cmd, which=None):
    """play, next, previous, stop, or {do, v, on} for one of the players: seek (seconds), rate, volume."""
    from gi.repository import GLib; o = cmd if isinstance(cmd, dict) else {'do': cmd}; m = player(str(o['on'])) if str(o.get('on') or '').startswith('org.mpris.MediaPlayer2.') else media(); do, v = o.get('do'), o.get('v')
    if not m: return False, 'Nothing is playing.'
    call = lambda how, args=None, face='org.mpris.MediaPlayer2.Player': bus().call_sync(m['on'], '/org/mpris/MediaPlayer2', face, how, args, None, 0, 1500, None)
    try:
        if do == 'seek': call('SetPosition', GLib.Variant('(ox)', (m['track'], int(max(0, float(v)) * 1000000))))
        elif do == 'jump': call('Seek', GLib.Variant('(x)', (int(float(v) * 1000000),)))
        elif do == 'rate': call('Set', GLib.Variant('(ssv)', ('org.mpris.MediaPlayer2.Player', 'Rate', GLib.Variant('d', max(.25, min(4, float(v)))))), 'org.freedesktop.DBus.Properties')
        elif do == 'volume': call('Set', GLib.Variant('(ssv)', ('org.mpris.MediaPlayer2.Player', 'Volume', GLib.Variant('d', max(0, min(1, float(v) / 100))))), 'org.freedesktop.DBus.Properties')
        elif do == 'raise': call('Raise', None, 'org.mpris.MediaPlayer2')
        else: call({'play': 'PlayPause', 'next': 'Next', 'previous': 'Previous', 'stop': 'Stop', 'pause': 'Pause'}[do])
        return True, ''
    except (GLib.Error, KeyError, TypeError, ValueError): return False, 'The player did not react.'
def clip_get(): from .clip import get; return get()
TELL = ThreadPoolExecutor(1); ASK = ThreadPoolExecutor(8)
def notify(title, text, icon='phone-symbolic', acts=(), did=None, waits=0):
    """Nothing waits for the desktop; a flood of them is cut short. acts: (id, word) buttons; did(id) is called with the one that was pressed."""
    if acts: return ASK._work_queue.qsize() < 4 and ASK.submit(lambda: did(run('notify-send', '-a', 'Knit', '-i', icon, '--wait', *(['-u', 'critical'] if waits else []), *(x for i, w in acts for x in ('-A', f'{i}={w}')), '--', title, text, t=waits or 90)[1]))
    if TELL._work_queue.qsize() < 6: TELL.submit(run, 'notify-send', '-a', 'Knit', '-i', icon, '--', title, text)
def commands(): return trust.read('commands.json', [])
def do(act, a):
    """Carries out one order; (worked, what to say)."""
    v = a.get('v')
    if act == 'volume':
        if v in ('up', 'down'): return run('wpctl', 'set-volume', '-l', '1.0', '@DEFAULT_AUDIO_SINK@', '4%+' if v == 'up' else '4%-')[0], ''
        return run('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', max(0, min(100, int(v))) / 100)[0], ''
    if act == 'mute': return run('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle')[0], ''
    if act == 'media': return press(v)
    if act == 'light':
        from gi.repository import Gio, GLib
        for b in glob.glob('/sys/class/backlight/*'):
            n = int(one(b + '/max_brightness', '1'))
            try: Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync('org.freedesktop.login1', '/org/freedesktop/login1/session/auto', 'org.freedesktop.login1.Session', 'SetBrightness', GLib.Variant('(ssu)', ('backlight', os.path.basename(b), max(n // 50, n * max(0, min(100, int(v))) // 100))), None, 0, 2000, None); return True, ''
            except GLib.Error as e: return False, 'The brightness could not be changed.'
        return False, 'This computer has no brightness to set.'
    if act == 'lock': return run('loginctl', 'lock-session')[0], 'Locked'
    if act == 'sleep': subprocess.Popen(['sh', '-c', 'sleep 1; systemctl suspend']); return True, 'Going to sleep'
    if act == 'off': subprocess.Popen(['sh', '-c', 'sleep 1; systemctl poweroff']); return True, 'Shutting down'
    if act == 'link':
        u = str(v)
        if not re.match(r'(?i)https?://[^\s]+$', u): return False, 'Only web links can be opened.'
        from .apps import spawn; return spawn(['xdg-open', u], 'link'), 'Opened on the laptop'
    if act == 'clip': from .clip import put; return put(str(v)), 'In the laptop\'s clipboard'
    if act == 'clipget': t = clip_get(); return t is not None, t if t is not None else 'The clipboard has no text.'
    if act == 'ring':
        s = next((x for x in ('/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga', '/usr/share/sounds/freedesktop/stereo/complete.oga') if os.path.exists(x)), None); subprocess.Popen(['pw-play', s]) if s else None; notify('Here I am', f'{a.get("who") or "A device"} is looking for this laptop.'); return True, 'It rings'
    if act == 'run':
        c = next((c for c in commands() if c.get('name') == v), None)
        if not c: return False, 'There is no such command.'
        from .apps import spawn; return spawn(['bash', '-lc', c['does']], 'command'), 'Started'
    return False, 'The laptop does not know how to do that.'

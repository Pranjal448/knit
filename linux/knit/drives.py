"""Pendrives, cards and disks that are plugged into this laptop: what is there, how much is free, and taking them out safely."""
import json, os, re, subprocess, threading, time
_l, _at, _lock = [], 0.0, threading.Lock()
def _flat(l, disk=None):
    for x in l: yield x, disk or x; yield from _flat(x.get('children') or [], disk or x)
def listing(fresh=False):
    """[{path, name, dev, disk, out, free, space}] for every mounted disk that is not a part of the system."""
    global _l, _at
    with _lock:
        if not fresh and time.monotonic() - _at < 1.5: return _l
        try: d = json.loads(subprocess.run(['lsblk', '-J', '-b', '-o', 'PATH,MOUNTPOINTS,LABEL,HOTPLUG,RM,TRAN,TYPE,SIZE,MODEL,FSTYPE'], capture_output=True, text=True, timeout=5).stdout)['blockdevices']
        except (OSError, ValueError, KeyError, subprocess.SubprocessError): d = []
        out = []; seen = set(); loops = os.environ.get('KNIT_LOOPS')   # loops: only for tests
        for x, disk in _flat(d):
            m = next((p for p in x.get('mountpoints') or [] if p and p.startswith(('/run/media/', '/media/', '/mnt/'))), None)
            if not m or m in seen or not os.path.ismount(m) or not os.access(m, os.R_OK | os.X_OK): continue
            seen.add(m); go = bool(disk.get('hotplug') or disk.get('rm') or disk.get('tran') in ('usb', 'mmc') or loops and disk.get('type') == 'loop' and loops in m)
            try: s = os.statvfs(m)
            except OSError: continue
            n = x.get('label') or os.path.basename(m); n = (disk.get('model') or 'Pendrive').strip() if re.fullmatch(r'[0-9A-Fa-f-]{8,40}', n) else n; out.append({'path': os.path.realpath(m), 'name': n, 'dev': x['path'], 'disk': disk['path'], 'out': go, 'free': s.f_bavail * s.f_frsize, 'space': s.f_blocks * s.f_frsize, 'locked': not os.access(m, os.W_OK), 'fs': x.get('fstype') or ''})
        _l, _at = out, time.monotonic(); return out
def at(path): return next((x for x in sorted(listing(), key=lambda x: -len(x['path'])) if path == x['path'] or path.startswith(x['path'] + '/')), None)
def eject(path):
    """Everything is written, then it can be pulled out."""
    x = next((x for x in listing(True) if x['path'] == path and x['out']), None)
    if not x: return False, 'It is not plugged in any more.'
    run = lambda *a: subprocess.run(['udisksctl', *a, '--no-user-interaction'], capture_output=True, text=True, timeout=90)
    try:
        for y in [y for y in listing() if y['disk'] == x['disk']]:
            r = run('unmount', '-b', y['dev'])
            if r.returncode: return False, f'{y["name"]} is still being used. Close what is open from it, then try again.' if 'busy' in r.stderr.lower() else f'{y["name"]} could not be taken out safely.'
        run('loop-delete' if x['disk'].startswith('/dev/loop') else 'power-off', '-b', x['disk'])
    except (OSError, subprocess.SubprocessError): return False, 'It is still being written. Wait a little, then try again.'
    finally: listing(True)
    return True, f'{x["name"]} can be pulled out now'

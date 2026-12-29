"""Short texts you use again and again, from a Codeword Fill backup that you bring in, or typed here. `panel` and `act ID VALUE`, like every other app that Knit controls.
Only names are listed; a text leaves this laptop when you press its button. The file is readable by you alone."""
import glob, json, os, re, subprocess, sys
HOME = os.environ.get('KNIT_HOME') or os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'knit'); FILE = os.path.join(HOME, 'snippets.json')
def load():
    try: x = json.load(open(FILE)); return {k: v for k, v in x.items() if isinstance(v, str)} if isinstance(x, dict) else {}
    except (OSError, ValueError): return {}
def keep(x):
    os.makedirs(HOME, mode=0o700, exist_ok=True); t = FILE + '.new'
    with open(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(x, f, ensure_ascii=False, indent=1)
    os.replace(t, FILE)
def clean(n): return re.sub(r'\s+', ' ', str(n)).strip()[:60]
def downloads():
    if os.environ.get('KNIT_DOWNLOADS'): return os.environ['KNIT_DOWNLOADS']
    try: return subprocess.run(['xdg-user-dir', 'DOWNLOAD'], capture_output=True, text=True, timeout=5).stdout.strip() or os.path.expanduser('~/Downloads')
    except (OSError, subprocess.TimeoutExpired): return os.path.expanduser('~/Downloads')
def newest(): return max(glob.glob(os.path.join(glob.escape(downloads()), 'codeword-fill-backup*.json')), key=os.path.getmtime, default=None)
def read(p):
    if os.path.getsize(p) > 5_000_000: raise ValueError
    out = {}
    for e in json.load(open(p, encoding='utf-8'))['entries']:
        if clean(e['name']) and e.get('value') not in (None, ''): out[clean(e['name'])] = str(e['value'])[:20000]
    return out
def panel():
    x = load(); b = newest(); rows = [{'k': 'text', 't': 'No short texts yet' if not x else f'{len(x)} short texts' if len(x) != 1 else '1 short text', 'sub': 'Press one to copy it to this device.' if x else 'Bring in a backup of Codeword Fill: in its settings press Export, then press the button here. Or add one below.'}]
    rows += [{'k': 'button', 'id': 'copy ' + n, 't': n} for n in sorted(x, key=str.lower)[:150]]
    if b: rows += [{'k': 'button', 'id': 'bring', 't': f'Bring in {os.path.basename(b)}'}]
    rows += [{'k': 'head', 't': 'Add or change'}, {'k': 'entry', 'id': 'add', 't': 'Name = text', 'hint': 'sign = Kind regards', 'go': 'Keep'}] + ([{'k': 'entry', 'id': 'drop', 't': 'Take one away', 'hint': 'Its name', 'go': 'Remove'}] if x else [])
    return {'title': 'Short texts', 'rows': rows}
def act(i, v):
    x = load()
    if i.startswith('copy '): n = i[5:]; return {'ok': True, 'say': f'“{n}” is copied.', 'text': x[n]} if n in x else {'ok': False, 'say': 'This text is not there any more.', 'panel': panel()}
    if i == 'add':
        n, s, t = str(v or '').partition('='); n = clean(n); t = t.strip()
        if not s or not n or not t: return {'ok': False, 'say': 'Write it like this: name = text'}
        if n not in x and len(x) >= 1000: return {'ok': False, 'say': 'There are 1000 already.'}
        x[n] = t[:20000]; keep(x); return {'ok': True, 'say': f'“{n}” is kept.', 'panel': panel()}
    if i == 'drop':
        n = next((k for k in x if k.lower() == clean(v or '').lower()), None)
        if not n: return {'ok': False, 'say': 'There is no text with this name.'}
        del x[n]; keep(x); return {'ok': True, 'say': f'“{n}” is gone.', 'panel': panel()}
    if i == 'bring':
        p = newest()
        try: new = read(p)
        except (OSError, ValueError, KeyError, TypeError): return {'ok': False, 'say': 'This is not a backup of Codeword Fill.'}
        x.update(new); keep(x); return {'ok': True, 'say': f'{len(new)} texts are here now. The backup in Downloads holds them readable: delete it if you do not need it.', 'panel': panel()}
    return {'ok': False, 'say': 'This button is not known.'}
def main(a):
    if a[:1] == ['panel']: x = panel()
    else:
        try: v = json.loads(a[2]) if len(a) > 2 else None
        except ValueError: v = a[2]
        x = act(a[1] if len(a) > 1 else '', v)
    print(json.dumps(x, ensure_ascii=False))
if __name__ == '__main__': main(sys.argv[1:])

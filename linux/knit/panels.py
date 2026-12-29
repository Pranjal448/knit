"""Other apps on this laptop that let themselves be controlled. Each one leaves a small file in ~/.local/share/applinks: {id, name, icon, call}.
`call panel` prints what it offers (rows of switches, sliders, buttons, bars…), `call act ID VALUE` does one of them. Knit only shows and passes on; the work and the checks stay with the app."""
import glob, json, os, shutil, subprocess, sys, time
HOME = os.environ.get('APPLINKS') or os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'applinks'); KINDS = {'head', 'text', 'bar', 'slider', 'switch', 'button', 'choice', 'entry', 'colours', 'tools', 'image', 'step'}
def all():
    out = {}
    for p in sorted(glob.glob(os.path.join(HOME, '*.json'))):
        try: d = json.load(open(p))
        except (OSError, ValueError): continue
        c = d.get('call')
        if isinstance(c, list) and c and isinstance(d.get('name'), str) and shutil.which(os.path.expanduser(c[0])): i = os.path.basename(p)[:-5]; out[i] = {'id': i, 'name': d['name'][:40], 'icon': str(d.get('icon') or 'app'), 'about': str(d.get('about') or '')[:120], 'call': [os.path.expanduser(str(x)) for x in c]}
    if not os.environ.get('KNIT_BARE'): out['snippets'] = {'id': 'snippets', 'name': 'Short texts', 'icon': 'text', 'about': 'Your own texts, also from Codeword Fill', 'call': [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'snips.py')]}  # a small one that comes with Knit
    return out
def listing(): return [{k: v for k, v in d.items() if k != 'call'} for d in all().values()]
def talk(i, *a, t=20):
    d = all().get(i)
    if not d: return {'ok': False, 'say': 'This app is not on the laptop any more.'}
    try: r = subprocess.run([*d['call'], *a], capture_output=True, text=True, timeout=t, cwd=os.path.expanduser('~')); x = json.loads(r.stdout.strip().split('\n')[-1])
    except subprocess.TimeoutExpired: return {'ok': False, 'say': f'{d["name"]} did not answer.'}
    except (OSError, ValueError, IndexError): return {'ok': False, 'say': f'{d["name"]} could not do that.'}
    return x if isinstance(x, dict) else {'ok': False, 'say': f'{d["name"]} could not do that.'}
def panel(i): x = talk(i, 'panel'); x['rows'] = [r for r in x.get('rows') or [] if isinstance(r, dict) and r.get('k') in KINDS][:200]; x.setdefault('ok', True); return x
def act(i, what, v=None): return talk(i, 'act', str(what), json.dumps(v, ensure_ascii=False), t=60)

"""Touches the real app on a connected phone or emulator."""
import sys, os, re, time, subprocess
ADB = os.environ.get('ADB', os.path.expanduser('~/app-builder/tools/android-sdk/platform-tools/adb')); OUT = os.environ.get('OUT', '/run/media/pranjal/hdd/claude-night/knit/shots'); os.makedirs(OUT, exist_ok=True)
good = bad = 0
def adb(*a, raw=False, t=40): r = subprocess.run([ADB, *a], capture_output=True, timeout=t); return r.stdout if raw else (r.stdout + r.stderr).decode(errors='replace')
def sh(*a, **k): return adb('shell', *a, **k)
def check(name, ok, info=''):
    global good, bad
    if ok: good += 1; print('ok  ', name, flush=True)
    else: bad += 1; print('FAIL', name, '|', str(info)[:500], flush=True); shot('fail-' + re.sub(r'\W+', '-', name)[:40])
def shot(name): open(f'{OUT}/{name}.png', 'wb').write(adb('exec-out', 'screencap', '-p', raw=True))
def tree():
    for _ in range(4):
        text = adb('exec-out', 'uiautomator dump /dev/tty', raw=True).decode(errors='replace')
        if '<hierarchy' in text: break
        time.sleep(.5)
    out = []
    for node in re.findall(r'<node [^>]*>', text):
        at = dict(re.findall(r'([\w-]+)="([^"]*)"', node)); b = [int(x) for x in re.findall(r'\d+', at.get('bounds', '')) or [0, 0, 0, 0]]; import html; out.append({'text': html.unescape(at.get('text', '')), 'says': html.unescape(at.get('content-desc', '')), 'b': b, 'cls': at.get('class', ''), 'on': at.get('checked'), 'pkg': at.get('package')})
    return out
def find(what, nodes=None, exact=True):
    for one in nodes or tree():
        for has in (one['text'], one['says']):
            if has and (has == what if exact else what.lower() in has.lower()): return one
def wait(what, seconds=12, exact=True):
    end = time.time() + seconds
    while time.time() < end:
        one = find(what, exact=exact)
        if one: return one
        time.sleep(.4)
def tap(what, seconds=12, exact=True, hold=False):
    one = wait(what, min(seconds, 4), exact) if isinstance(what, str) else what
    for _ in range(5 if not one else 0):  # further down on the page
        w, h = max((n['b'][2:] for n in tree()), key=lambda b: b[0] * b[1]); sh(f'input swipe {w // 2} {int(h * .8)} {w // 2} {int(h * .35)} 250'); time.sleep(.5); one = wait(what, 1.5, exact)
        if one: break
    if not one: raise RuntimeError(f'nothing named {what!r}: ' + str([n['text'] or n['says'] for n in tree() if n['text'] or n['says']])[:400])
    x, y = (one['b'][0] + one['b'][2]) // 2, (one['b'][1] + one['b'][3]) // 2; sh('input', 'swipe', str(x), str(y), str(x), str(y), '900') if hold else sh('input', 'tap', str(x), str(y)); time.sleep(.6); return one
def words(text): sh('input', 'text', "'" + text.replace(' ', '%s').replace("'", "'\\''") + "'")
def key(code): sh('input', 'keyevent', str(code)); time.sleep(.5)
def back(): key(4)

"""Workspaces, rules and profiles: several things at once, by one tap or by themselves. Everything here was written by the laptop's owner; devices can only start it."""
import json, os, re, shutil, time
from . import apps, facts, trust
def app(*names):
    ids = {a.get_id().removesuffix('.desktop') for a in apps.shown()}
    return next((n for n in names if n in ids), None)
def first():
    """Five workspaces to begin with, made of what is on this laptop."""
    A = lambda *n: [{'act': 'app', 'v': x}] if (x := app(*n)) else []; code = A('code', 'code_code', 'codium', 'org.gnome.TextEditor', 'org.kde.kate', 'io.github.notekeep.Notekeep'); web = A('firefox_firefox', 'firefox', 'org.mozilla.firefox', 'google-chrome', 'io.github.hush.Hush'); term = A('org.gnome.Ptyxis', 'org.gnome.Terminal', 'org.gnome.Console'); extra = [{'act': 'extra', 'v': 'right'}]
    return [{'id': 'programming', 'name': 'Programming', 'icon': 'code', 'do': [*code, *term, *web, *extra]}, {'id': 'gaming', 'name': 'Gaming', 'icon': 'game', 'do': [*A('steam', 'steam_steam'), {'act': 'profile', 'v': 'quiet'}, {'act': 'light', 'v': 90}]}, {'id': 'research', 'name': 'Research', 'icon': 'read', 'do': [*web, *A('org.gnome.Papers', 'org.gnome.Evince', 'org.kde.okular'), *A('io.github.notekeep.Notekeep'), *extra]}, {'id': 'content', 'name': 'Content creation', 'icon': 'brush', 'do': [*A('io.github.paintbox', 'gimp', 'org.kde.krita'), *A('org.gnome.Nautilus')]}, {'id': 'fun', 'name': 'Entertainment', 'icon': 'play', 'do': [*A('vlc_vlc', 'vlc', 'org.gnome.Showtime', 'org.gnome.Totem'), *A('io.github.earmark.Earmark'), {'act': 'volume', 'v': 50}, {'act': 'light', 'v': 40}]}]
def spaces():
    l = trust.read('spaces.json', None)
    if l is None: l = first(); keep('spaces.json', l)
    return l
def keep(n, l): trust.write(n, json.dumps(l, indent=1, ensure_ascii=False))
def rules(): return trust.read('rules.json', [])
PROFILES = [{'id': 'normal', 'name': 'Normal', 'set': {'notes': True, 'pause': False, 'rules': True}}, {'id': 'quiet', 'name': 'Do not disturb', 'set': {'notes': False}}, {'id': 'private', 'name': 'Private: nothing is shown', 'set': {'pause': True, 'notes': False, 'clipsync': False}}, {'id': 'show', 'name': 'Presentation', 'set': {'notes': False, 'clipsync': False, 'pause': False}}]
def profiles(): return trust.read('profiles.json', PROFILES)
def words(s, devices):
    """One step in plain words, and whether it can be done now."""
    a, v = s.get('act'), s.get('v'); name = lambda i: next((d['name'] for d in devices if d['id'] == i), 'a device'); on = [d for d in devices if d['on'] and d['id'] != 'laptop']; to = s.get('to')
    if a == 'app': x = next((x for x in apps.shown() if x.get_id() == f'{v}.desktop'), None); return (f'Start {x.get_display_name()}' if x else f'Start {v} (not on this laptop)'), bool(x)
    if a == 'close': return f'Close {v}', True
    if a == 'file': return f'Open {os.path.basename(str(v))}', os.path.exists(os.path.expanduser(str(v)))
    if a == 'link': return f'Open {v}', True
    if a == 'run': return f'Command: {v}', any(c.get('name') == v for c in facts.commands())
    if a == 'volume': return f'Volume {v} %', True
    if a == 'light': return f'Brightness {v} %', facts.light() is not None
    if a in ('mute', 'lock', 'sleep'): return {'mute': 'Sound on or off', 'lock': 'Lock the laptop', 'sleep': 'Let the laptop sleep'}[a], True
    if a == 'media': return {'pause': 'Pause what plays', 'play': 'Play or pause', 'next': 'Next track'}.get(v, 'Media'), True
    if a == 'extra': return (f'{name(to) if to else on[0]["name"] if on else "A tablet or phone"} becomes an extra screen'), bool(on)
    if a == 'view': return f'{name(to) if to else on[0]["name"] if on else "A device"} shows the laptop', bool(on)
    if a == 'ring': return f'{name(to) if to else "All devices"} rings', bool(on)
    if a == 'say': return f'Message: {v}', True
    if a == 'space': return f'Workspace {next((x["name"] for x in spaces() if x["id"] == v), v)}', any(x['id'] == v for x in spaces())
    if a == 'profile': return f'Profile {next((x["name"] for x in profiles() if x["id"] == v), v)}', any(x['id'] == v for x in profiles())
    if a == 'panel': from . import panels; p = panels.all().get(str(s.get('app'))); return f'{p["name"] if p else s.get("app")}: {s.get("say") or s.get("id")}', bool(p)
    return str(a), False
ACTS = ['app', 'file', 'link', 'run', 'volume', 'light', 'media', 'mute', 'extra', 'view', 'ring', 'say', 'profile', 'panel', 'space', 'close', 'lock', 'sleep']
WHEN = {'on': 'A device connects', 'off': 'A device leaves', 'app': 'An app starts', 'noapp': 'An app stops', 'low': 'Battery falls below', 'charge': 'The charger is plugged in', 'nocharge': 'The charger is pulled out', 'lock': 'The laptop is locked', 'unlock': 'The laptop is unlocked', 'phones': 'Headphones are plugged in', 'nophones': 'Headphones are pulled out', 'time': 'At this time'}
def said(r, devices):
    w, v = r.get('when'), r.get('is'); n = next((d['name'] for d in devices if d['id'] == v), None)
    t = {'on': f'{n or "A device"} connects', 'off': f'{n or "A device"} leaves', 'app': f'{v} starts', 'noapp': f'{v} stops', 'low': f'{(n or "The laptop") if r.get("of") is None else next((d["name"] for d in devices if d["id"] == r["of"]), "A device")}: battery below {r.get("n", 20)} %', 'time': f'At {v}' + ('' if not r.get('days') else ', ' + ' '.join(('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su')[d] for d in r['days']))}.get(w, WHEN.get(w, str(w)))
    return t
class Mind:
    """Looks every few seconds for what changed. A rule fires once, when its condition begins."""
    def __init__(self): self.old = None; self.fired = {}
    def look(self, now, rules):
        """now: {on: set of ids, run: names, battery: {id: percent}, charge, locked, phones, clock}; gives the rules that begin now."""
        o, self.old = self.old, now
        if o is None: return []
        out = []
        for i, r in enumerate(rules):
            if r.get('active') is False: continue
            w, v = r.get('when'), r.get('is'); new, gone = now['on'] - o['on'], o['on'] - now['on']; hit = False
            if w == 'on': hit = v in new if v else bool(new)
            elif w == 'off': hit = v in gone if v else bool(gone)
            elif w == 'app': hit = apps.match(str(v), now['run']) and not apps.match(str(v), o['run'])
            elif w == 'noapp': hit = apps.match(str(v), o['run']) and not apps.match(str(v), now['run'])
            elif w == 'low': k = r.get('of') or 'laptop'; n = int(r.get('n') or 20); a, b = o['battery'].get(k), now['battery'].get(k); hit = a is not None and b is not None and b < n <= a
            elif w in ('charge', 'nocharge'): hit = o['charge'] != now['charge'] and now['charge'] == (w == 'charge')
            elif w in ('lock', 'unlock'): hit = o['locked'] != now['locked'] and now['locked'] == (w == 'lock')
            elif w in ('phones', 'nophones'): hit = o['phones'] != now['phones'] and now['phones'] == (w == 'phones')
            elif w == 'time': t = time.localtime(now['clock']); hit = f'{t.tm_hour:02}:{t.tm_min:02}' == v and (not r.get('days') or t.tm_wday in r['days']) and self.fired.get(json.dumps(r, sort_keys=True)) != (t.tm_yday, v); hit and self.fired.__setitem__(json.dumps(r, sort_keys=True), (t.tm_yday, v))
            if hit: out.append(r)
        return out
def phones_in():
    """Headphones: a jack or a Bluetooth one is the output now."""
    t = facts.run('pactl', 'list', 'sinks', t=3)[1]; d = facts.run('pactl', 'get-default-sink', t=2)[1]
    for b in t.split('\nSink #'):
        if d and f'Name: {d}\n' in b: return bool(re.search(r'Active Port: .*(headphone|headset)', b, re.I)) or d.startswith('bluez')
    return False

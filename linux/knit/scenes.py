"""Several devices as one: this one's programs, that one's screen, another one's mouse, the sound where you sit. Chosen once, started with one tap from any of them."""
import asyncio, json, secrets
from . import trust
class Scenes:
    scene = None
    def scenes(self): return [s for s in trust.read('scenes.json', []) if isinstance(s, dict) and s.get('id') and s.get('of')]
    def scene_list(self): return [{**s, 'on': s['id'] == self.scene, 'words': self.scene_words(s)} for s in self.scenes()]
    def scene_words(self, s):
        """What it does, for the page."""
        n = lambda l: ' and '.join(self.called(d) for d in l); w = [f'screen on {n(s["screen"])}'] if s.get('screen') else []; w += [f'mouse and keyboard on {n(s["mouse"])}'] if s.get('mouse') else []; w += [f'sound from {self.called(s["sound"])}'] if s.get('sound') else []; w += [f'microphone of {self.called(s["mic"])}'] if s.get('mic') else []; t = ', '.join(w); return f'{self.called(s["of"])}: {t}'
    def scene_keep(self, d):
        known = {'laptop', *self.trust.devices}; one = lambda k: d.get(k) if d.get(k) in known and d.get(k) != d.get('of') else ''; many = lambda k: [x for x in d.get(k) or [] if x in known and x != d.get('of')][:8]
        if d.get('of') not in known: return False, 'Choose the device that you want to use.'
        lap = d['of'] == 'laptop'; s = {'id': str(d.get('id') or secrets.token_hex(4))[:16], 'name': str(d.get('name') or '').strip()[:40], 'of': d['of'], 'screen': many('screen'), 'mouse': many('mouse') if lap else [], 'sound': one('sound'), 'mic': one('mic') if lap else ''}
        if not any(s[k] for k in ('screen', 'mouse', 'sound', 'mic')): return False, 'Choose at least one device for its screen, mouse or sound.'
        s['name'] = s['name'] or f'{self.called(s["of"])} from {self.called(next(x[0] if isinstance(x, list) else x for x in (s["screen"], s["mouse"], s["sound"], s["mic"]) if x))}'[:40]; l = self.scenes(); at = next((i for i, x in enumerate(l) if x['id'] == s['id']), None)
        if at is None: l.append(s)
        else: l[at] = s
        trust.write('scenes.json', json.dumps(l, indent=1, ensure_ascii=False)); self.tell_all(); return True, 'Kept'
    def scene_drop(self, i):
        if self.scene == i: self.scene_end()
        trust.write('scenes.json', json.dumps([s for s in self.scenes() if s['id'] != i], indent=1, ensure_ascii=False)); self.tell_all(); return True, ''
    async def scene_go(self, i, who, name):
        """Starts all parts at the same time. What is missing is said, the rest works."""
        s = next((s for s in self.scenes() if s['id'] == i), None)
        if not s: return False, 'It is not there any more.'
        of, lap = s['of'], s['of'] == 'laptop'; need = ({'screen'} if s['screen'] else set()) | ({'hands'} if s['mouse'] else set()) | ({'sound'} if s['sound'] or s['mic'] else set())
        if lap:
            for r in sorted(need):
                if not await self.may(who, name, r): return False, self.NO
        if not lap and of not in self.on: return False, f'{self.called(of)} is not connected right now.'
        if self.scene: self.scene_end()
        self.scene = i; self.tell_all(); both = set(s['screen']) & set(s['mouse'])
        async def screen(d): return await self.display(who, name, [of, 'screen'], d, {'kind': 'screen', 'name': 'Its screen'})
        async def mouse(d): return await self.pass_on(who, name, d, {'act': 'pad', 'v': ''})
        async def sound(d):
            a = [of, 'sound'] if not lap else next(([of, p['id']] for p in sorted(self.ports_of('laptop'), key=lambda p: not p.get('main')) if p['kind'] == 'out'), None); return await self.plug(who, name, a, [d, 'main'], True) if a else (False, 'This laptop has no sound to pass on.')
        async def mic(d):
            a = next((p['id'] for p in sorted(self.ports_of(d), key=lambda p: not p.get('main')) if p['kind'] == 'mic'), None); return await self.plug(who, name, [d, a], ['laptop', 'vmic'], True) if a else (False, 'no microphone')
        work = [(d, screen(d)) for d in s['screen']] + [(d, mouse(d)) for d in s['mouse'] if d not in both] + [(d, f(d)) for d, f in ((s['sound'], sound), (s['mic'], mic)) if d]
        got = await asyncio.gather(*(w for _, w in work), return_exceptions=True); bad = [f'{self.called(d)}: {g[1]}' if isinstance(g, tuple) else f'{self.called(d)}: that did not work' for (d, _), g in zip(work, got) if not (isinstance(g, tuple) and g[0])]
        if len(bad) == len(work): self.scene = None; self.tell_all(); return False, '\n'.join(bad)
        return True, '\n'.join(bad)
    def scene_end(self):
        s = next((s for s in self.scenes() if s['id'] == self.scene), None); self.scene = None
        if s:
            for d in {*s['screen'], *s['mouse']}:
                if d in self.on: self.on[d].line.put({'t': 'do', 'act': 'sceneoff', 'n': 0, 'v': s['of']})
            for x in list(self.live.values()):   # a window on this laptop
                if x['who'] in s['screen'] and x['who'] == 'laptop' and x['kind'] == 'screen' and x.get('line'): x['line'].close()
            [self.unplug(self.key(w)) for w in list(self.wires) if w.get('brief') and (w['from'][0] == s['of'] and w['to'][0] == s['sound'] or w['from'][0] == s['mic'] and w['to'][0] == s['of'])]
        self.tell_all(); return True, ''

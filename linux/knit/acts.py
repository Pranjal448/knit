"""What devices may ask of this laptop, beyond the simple things in facts.py, and who may ask for it."""
import asyncio, base64, json, os, re, struct, subprocess, sys, time
from . import apps, desk, disk, ears, facts, mind, panels, shelf, term, trust
RIGHT = {**dict.fromkeys(('volume', 'mute', 'media', 'light', 'handoff', 'sounds'), 'media'), **dict.fromkeys(('lock', 'sleep', 'off'), 'power'), **dict.fromkeys(('link', 'clip', 'clipget', 'clips', 'clipuse', 'clippin', 'clipdrop', 'clipclear'), 'clip'), **dict.fromkeys(('run', 'spaces', 'space', 'spaceback', 'rules', 'ruleon', 'profile', 'scene', 'sceneoff', 'sceneset', 'scenedrop'), 'run'), **dict.fromkeys(('panels', 'panel', 'act', 'apps', 'start', 'close', 'recent', 'openrecent', 'icon'), 'apps'), **dict.fromkeys(('ls', 'find', 'mkdir', 'rename', 'move', 'trash', 'small', 'openfile', 'eject', 'ticket'), 'disk'), **dict.fromkeys(('shells', 'shellend'), 'term'), **dict.fromkeys(('screens', 'film'), 'screen'), 'hands': 'hands', 'box': 'file'}
CHANNEL = {'screen': 'screen', 'file': 'file', 'mic': 'sound', 'cam': 'sound', 'sound': 'sound', 'play': 'sound', 'term': 'term'}
def films(): ok, d = facts.run('xdg-user-dir', 'VIDEOS'); return os.path.join(os.environ.get('KNIT_DOWNLOADS') or (d if ok and d else os.path.expanduser('~/Videos')), 'Knit')
class Acts:
    def begin(self):
        self.shells = term.Shells(); self.notes = shelf.Shelf('notes', 1000); self.clips = shelf.Shelf('clips', 200); self.box = shelf.Shelf('box', 300); self.mind = mind.Mind(); self.cover = ''; self.eyes = set(); self.oks = {}; self.lent = {}; self.filming = None; self.before = None; self.board = None; self.edge = None; self.edge_for = None; self.over = None; self.out = None; self.echo = None; self.last_clip = ''; self.space = None
    loop = property(lambda self: self.__dict__.get('_loop') or self.__dict__.setdefault('_loop', asyncio.get_running_loop()))
    # who may
    async def may(self, who, name, right):
        """yes, no, or a question on the laptop; the answer counts for ten minutes."""
        if who == 'laptop' or not right: return True
        r = self.trust.right(who, right)
        if r != 'ask': return r == 'yes'
        if self.oks.get((who, right), 0) > time.monotonic(): return True
        key = ('ask', who, right); f = self.waits.get(key)
        if not f or f.done(): f = self.waits[key] = asyncio.get_running_loop().create_future(); self.loop; loop = f.get_loop(); facts.notify(f'{name}: {trust.RIGHTS[right][0]}?', 'It asks for this now. The answer counts for ten minutes.', 'dialog-question-symbolic', (('yes', 'Allow'), ('no', 'Refuse')), lambda a, f=f: loop.call_soon_threadsafe(lambda: f.done() or f.set_result(a == 'yes')), 40)
        try: ok = await asyncio.wait_for(asyncio.shield(f), 45)
        except asyncio.TimeoutError: ok = False
        if ok: self.oks[who, right] = time.monotonic() + 600
        return ok
    NO = 'This laptop does not allow that to this device. It can be changed in Knit on the laptop.'
    async def act(self, act, a, who, name):
        """(worked, words, data) for one order to this laptop."""
        v = a.get('v'); T = asyncio.to_thread; d = v if isinstance(v, dict) else {}
        if not await self.may(who, name, RIGHT.get(act)): return False, self.NO, None
        if act == 'copy': return *await self.copy(who, name, d), None
        if act == 'ticket': return await self.ticket(who, name, d)
        if RIGHT.get(act) == 'disk': return await T(disk.do, act, a)
        if who == 'laptop' and (d.get('via') == 'up' or act == 'unplug' and str(v).startswith('up|')): return *await self.guest.ask(act, {'from': d.get('from'), 'to': d.get('to')} if act == 'plug' else str(v)[3:]), None
        if act == 'plug': return *await self.plug(who, name, list(map(str, d.get('from') or [])), list(map(str, d.get('to') or [])), bool(d.get('brief'))), None
        if act == 'unplug' and str(v).startswith('brief:'): [self.unplug(self.key(w)) for w in list(self.wires) if w.get('brief') and w['from'][0] == str(v)[6:] and w['to'][0] == who]; return True, '', None
        if act == 'unplug': return self.unplug(str(v)), '', None
        if act == 'point': a = tuple(d.get('from') or ()); a in self.hand and self.point_to(a, d.get('to') or None); self.tell_all(); return a in self.hand, '', None
        if act == 'apps': return True, '', await T(apps.listing)
        if act == 'icon': b = await T(apps.icon, str(v)); return bool(b), '', base64.b64encode(b).decode() if b else None
        if act == 'start': return *await T(apps.start, d.get('id', v), d.get('files', [])), None
        if act == 'close': return *await T(apps.close, str(v)), None
        if act == 'recent': return True, '', await T(apps.recent)
        if act == 'openrecent':
            if not any(x['path'] == v for x in await T(apps.recent)): return False, 'It is not in the list any more.', None
            return apps.spawn(['xdg-open', v], 'open'), 'Opened on the laptop', None
        if act == 'panels': return True, '', await T(panels.listing)
        if act == 'panel': return True, '', await T(panels.panel, str(v))
        if act == 'act': return await self.panel_act(who, name, str(d.get('app')), str(d.get('id')), d.get('v'))
        if act == 'scene': return *await self.scene_go(str(v), who, name), None
        if act == 'sceneoff': return *self.scene_end(), None
        if act == 'sceneset': return *self.scene_keep(d), None
        if act == 'scenedrop': return *self.scene_drop(str(v)), None
        if act == 'spaces': return True, '', await T(self.show_spaces)
        if act == 'space': return *await self.go(str(v), who), None
        if act == 'spaceback': return *await self.go_back(), None
        if act == 'rules': return True, '', [{'said': mind.said(r, self.list()), 'does': ', '.join(mind.words(s, self.list())[0] for s in r.get('do', [])), 'on': r.get('active') is not False} for r in mind.rules()]
        if act == 'ruleon': l = mind.rules(); i = int(d.get('i', -1)); 0 <= i < len(l) and (l[i].__setitem__('active', bool(d.get('on'))), mind.keep('rules.json', l)); return 0 <= i < len(l), '', None
        if act == 'profile': return *self.profile(str(v)), None
        if act == 'shells': return True, '', self.shells.list()
        if act == 'shellend': s = self.shells.all.get(int(v)); s and s.end(); return bool(s), '', None
        if act == 'screens': return True, '', {'screens': await T(desk.listing), 'cover': self.cover, 'filming': bool(self.filming)}
        if act == 'film': return *await self.film(d), None
        if act == 'clips': return True, '' if trust.setting('clips') else 'The history is switched off on the laptop.', [{k: x.get(k) for k in ('n', 'at', 'kind', 'text', 'pin', 'from', 'names', 'pic')} | {'text': (x.get('text') or '')[:4000]} for x in self.clips.find(d.get('words'), 100)]
        if act == 'clipuse': return *await self.clip_use(int(v)), None
        if act == 'clippin': x = self.clips.get(int(v)); x and x.__setitem__('pin', not x.get('pin')); self.clips.dirty = True; return bool(x), '', None
        if act == 'clipdrop': return self.clips.remove(int(v)), '', None
        if act == 'clipclear': self.clips.clear(); return True, 'The history is empty. What was pinned is still there.', None
        if act == 'clip': return *await self.clip_in(d if d else str(v), name), None
        if act == 'clipget': return await self.clip_out()
        if act == 'notes': return True, '', self.notes.find(d.get('words'), 200)
        if act == 'notesclear': self.notes.clear(); return True, '', None
        if act == 'noteoff': l = trust.setting('notesoff', []); l = sorted({*l, str(v)}) if v not in l else [x for x in l if x != v]; trust.settle(notesoff=l); return True, '', l
        if act == 'box': return True, '', [{k: v for k, v in x.items() if k != 'own'} for x in self.box.find(d.get('words'), 100)]
        if act == 'sounds': return True, '', await T(ears.streams)
        if act == 'handoff': return await self.handoff(d)
        if act == 'link': self.box.add(kind='link', text=str(v)[:2000], **{'from': name})
        ok, say = await T(facts.do, act, {**a, 'who': name}); return ok, say, None
    async def panel_act(self, who, name, app, i, v):
        x = await asyncio.to_thread(panels.act, app, i, v); g = x.get('give'); back = {k: x[k] for k in ('panel', 'open', 'text') if k in x}
        if isinstance(g, dict) and isinstance(g.get('path'), str) and os.path.isfile(g['path']): p = os.path.realpath(g['path']); self.lent[p] = time.monotonic() + 600; back['give'] = {**g, 'path': p, 'name': g.get('name') or os.path.basename(p), 'size': os.path.getsize(p)}
        return bool(x.get('ok')), str(x.get('say') or ''), back or None
    # workspaces, rules, profiles
    def show_spaces(self): l = self.list(); return {'spaces': [{'id': s['id'], 'name': s['name'], 'icon': s.get('icon', 'play'), 'does': [{'say': (w := mind.words(x, l))[0], 'can': w[1]} for x in s.get('do', [])]} for s in mind.spaces()], 'now': self.space, 'back': bool(self.before), 'profiles': [{'id': p['id'], 'name': p['name']} for p in mind.profiles()], 'profile': trust.setting('profile', 'normal')}
    def profile(self, i):
        p = next((p for p in mind.profiles() if p['id'] == i), None)
        if not p: return False, 'There is no such profile.'
        trust.settle(**{**mind.PROFILES[0]['set'], 'clipsync': trust.setting('clipsync_wish', False), **p.get('set', {}), 'profile': i}); self.look_at_cover(); return True, f'Profile: {p["name"]}'
    async def go(self, i, who='laptop'):
        s = next((s for s in mind.spaces() if s['id'] == i), None)
        if not s: return False, 'There is no such workspace.'
        run = await asyncio.to_thread(apps.scopes); self.here.update(await asyncio.to_thread(facts.volume)); self.before = {'volume': self.here.get('volume'), 'light': self.here.get('light'), 'profile': trust.setting('profile', 'normal'), 'apps': [x['v'] for x in s.get('do', []) if x.get('act') == 'app' and x['v'].lower() not in {k.lower() for k in run}]}; bad = await self.steps(s.get('do', []), who); self.space = i
        return True, f'{s["name"]} is ready' if not bad else f'{s["name"]}: {len(bad)} {"step" if len(bad) == 1 else "steps"} did not work: {bad[0]}'
    async def go_back(self):
        """Closes what the workspace opened and puts volume, light and profile back."""
        b, self.before, self.space = self.before, None, None
        if not b: return False, 'There is nothing to go back to.'
        for x in b['apps']: await asyncio.to_thread(apps.close, x)
        for k in ('volume', 'light'):
            if b[k] is not None: await asyncio.to_thread(facts.do, k, {'v': b[k]})
        self.profile(b['profile']); return True, 'Everything is as it was before'
    async def steps(self, l, who='laptop', depth=0):
        bad = []; on = [i for i in self.on]
        for s in l[:40]:
            a, v, to = s.get('act'), s.get('v'), s.get('to'); say = ''
            try:
                if a == 'app':
                    if apps.match(str(v), await asyncio.to_thread(apps.scopes)): continue
                    ok, say = await asyncio.to_thread(apps.start, str(v))
                elif a == 'close': ok, say = await asyncio.to_thread(apps.close, str(v)); ok = True
                elif a == 'file': p = os.path.expanduser(str(v)); ok = os.path.exists(p) and apps.spawn(['xdg-open', p], 'open'); say = f'{os.path.basename(p)} is not there'
                elif a in ('extra', 'view'):
                    t = to if to in self.on else who if who in self.on else on[0] if on else None; ok, say = await self.pass_on('laptop', 'Knit', t, {'act': 'view', 'v': 'extra' if a == 'extra' else 'screen', 'side': v}) if t else (False, 'No device is connected')
                elif a == 'ring': ok = True; [self.on[x].line.put({'t': 'do', 'act': 'ring', 'n': 0, 'who': 'Knit'}) for x in ([to] if to in self.on else on)]
                elif a == 'say': ok = True; facts.notify('Knit', str(v)); [self.on[x].line.put({'t': 'do', 'act': 'say', 'v': str(v), 'n': 0, 'who': 'Knit'}) for x in on]
                elif a == 'profile': ok, say = self.profile(str(v))
                elif a == 'space': ok, say = await self.go(str(v), who) if depth == 0 else (False, '')
                elif a == 'panel': x = await asyncio.to_thread(panels.act, str(s.get('app')), str(s.get('id')), v); ok, say = bool(x.get('ok')), x.get('say') or ''
                elif a in ('link', 'run', 'volume', 'light', 'media', 'mute', 'lock', 'sleep'): ok, say = await asyncio.to_thread(facts.do, a, {'v': v})
                else: ok = False
            except Exception as e: ok = False; print('step:', a, repr(e), file=sys.stderr)
            if not ok: bad.append(say or str(a))
        return bad
    async def think(self):
        """Every three seconds: covers, rules, old things out."""
        rules = [r for r in mind.rules() if r.get('active') is not False] if trust.setting('rules', True) else []; private = trust.setting('private', []); run = await asyncio.to_thread(apps.names) if rules or private else set(); self.look_at_cover(run)
        now = {'on': set(self.on), 'run': run, 'battery': {'laptop': self.here.get('battery'), **{i: d.state.get('battery') for i, d in self.on.items()}}, 'charge': bool(self.here.get('charging')), 'locked': bool(self.here.get('locked')), 'phones': await asyncio.to_thread(mind.phones_in) if any(r.get('when') in ('phones', 'nophones') for r in rules) else False, 'clock': time.time()}
        for r in self.mind.look(now, rules): print('rule:', mind.said(r, self.list()), flush=True); asyncio.ensure_future(self.steps(r.get('do', [])))
        self.clips.trim(int(trust.setting('clipdays', 1) or 0) * 86400 or 1); self.notes.trim(int(trust.setting('notedays', 7) or 0) * 86400 or 1)
        for s in (self.notes, self.clips, self.box): s.dirty and await asyncio.to_thread(s.save)
        self.lent = {k: t for k, t in self.lent.items() if t > time.monotonic()}; await self.look_at_board(); await self.look_at_edge(); await self.look_at_notes()
    # covers
    def look_at_cover(self, run=None):
        private = trust.setting('private', []); run = apps.names() if run is None and private else run or set(); c = 'Sharing is paused on the laptop.' if trust.setting('pause') else next((f'Covered while {n} is open.' for n in private if apps.match(n, run)), '')
        if c != self.cover: self.cover = c; self.loop.call_soon_threadsafe(self.veil)
    def veil(self): [self.to_eyes(p, ['veil', bool(self.cover), self.cover]) for p in list(self.eyes)]; self.cover and self.filming and self.filming[0].stdin.close(); self.tell_all()
    def cut(self):
        """Ends everything that is shown, heard or steered, and pauses it."""
        trust.settle(pause=True); self.look_at_cover(); self.match(); [x['line'].close() for x in list(self.live.values()) if x.get('line')]; self.typing.submit(self.let_go); facts.notify('Knit has stopped everything', 'Nothing is shown or steered until you switch the pause off in Knit.')
    def let_go(self): self.hands and (self.hands.close(), setattr(self, 'hands', None))
    # films
    async def film(self, d):
        if self.filming and not d.get('on'): p, path, key = self.filming; p.stdin.close(); return True, 'Saved in Videos, Knit'
        if self.filming or not d.get('on'): return False, 'A recording is running already.' if self.filming else 'Nothing is being recorded.'
        if self.cover: return False, self.cover
        os.makedirs(films(), exist_ok=True); kind = 'mkv' if d.get('kind') == 'mkv' else 'mp4'; path = os.path.join(films(), time.strftime('Screen %Y-%m-%d %H.%M.%S.') + kind); p = await asyncio.create_subprocess_exec(sys.executable, '-m', 'knit.film', json.dumps({'path': path, **{k: d[k] for k in ('sound', 'mic', 'fps', 'quality', 'plug') if k in d}}), stdin=subprocess.PIPE, stdout=subprocess.PIPE); key = f'r{p.pid}'
        if (await p.stdout.readline()).strip() != b'on': return False, 'The recording did not start.'
        self.filming = (p, path, key); self.shows(key, 'This screen is being recorded', 'film')
        async def end(): await p.wait(); self.filming = None; self.hides(key); os.path.exists(path) and (self.box.add(kind='file', name=os.path.basename(path), path=path, **{'from': 'This laptop'}), facts.notify('The recording is saved', path, 'folder-videos-symbolic'))
        asyncio.ensure_future(end()); return True, 'Recording'
    # clipboard
    async def look_at_board(self):
        want = bool(trust.setting('clips') or trust.setting('clipsync')) and not trust.setting('pause')
        if want and not self.board: await self.open_board()
        elif not want and self.board: self.board.stdin.close(); self.board = None
    async def open_board(self):
        if self.board and self.board.returncode is None: return self.board
        self.board = p = await asyncio.create_subprocess_exec(sys.executable, '-m', 'knit.board', stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, limit=64 << 20)
        async def read():
            while (l := await p.stdout.readline()):
                try: self.clip_new(json.loads(l))
                except (ValueError, OSError) as e: print('clipboard:', repr(e), file=sys.stderr)
            if self.board is p: self.board = None
        asyncio.ensure_future(read()); return p
    def clip_new(self, x, by='This laptop'):
        k = x.get('kind')
        if k not in ('text', 'image', 'files'): return
        t = x.get('text') or ''; same = x.get('data') or x.get('paths') or t; mine = same == self.echo; self.echo = None
        if k == 'text' and trust.setting('clipsecret', True) and shelf.looks_secret(t): return
        self.last_clip = t if k == 'text' else ''
        if trust.setting('clips') and not mine:
            for o in [o for o in self.clips.l[:30] if not o.get('pin') and o['kind'] == k and o.get('key') == str(hash(str(same)))]: self.clips.drop(o)
            e = {'kind': k, 'from': by, 'key': str(hash(str(same)))}
            if k == 'text': e.update(text=t[:200000], **({'html': x['html']} if x.get('html') else {}))
            elif k == 'files': e.update(paths=x['paths'], names=[os.path.basename(p) for p in x['paths']], text=', '.join(os.path.basename(p) for p in x['paths'])[:300])
            else:
                os.makedirs(shelf.HOME, 0o700, exist_ok=True); b = base64.b64decode(x['data']); p = os.path.join(shelf.HOME, f'{time.time_ns()}.png'); open(p, 'wb').write(b); e.update(own=p, text='Picture', pic=little(p))
            self.clips.add(**e)
        if trust.setting('clipsync') and not mine and k == 'text': self.clip_to_all(t)
    def clip_to_all(self, t, but=None): [d.line.put({'t': 'do', 'act': 'clip', 'v': t[:200000], 'n': 0, 'who': 'This laptop', 'quiet': True}) for i, d in self.on.items() if i != but and self.trust.right(i, 'clip') == 'yes']
    async def clip_put(self, x):
        p = await self.open_board(); self.echo = x.get('data') or x.get('paths') or x.get('text'); p.stdin.write(json.dumps(x).encode() + b'\n'); await p.stdin.drain(); return True
    async def clip_in(self, v, name):
        """Something from a device for the laptop's clipboard."""
        if isinstance(v, dict): x = {k: v[k] for k in ('text', 'html') if isinstance(v.get(k), str)}; x['kind'] = 'text'
        else: x = {'kind': 'text', 'text': v}
        self.clip_new(dict(x), name) if trust.setting('clips') else None
        if self.board or x.get('html'): return await self.clip_put(x), 'In the laptop\'s clipboard'
        return await asyncio.to_thread(facts.do, 'clip', {'v': x['text']})
    async def clip_use(self, n):
        x = self.clips.get(n)
        if not x: return False, 'It is not in the history any more.'
        y = {'kind': x['kind'], **{k: x[k] for k in ('text', 'html', 'paths') if k in x}}
        if x['kind'] == 'image': y['data'] = base64.b64encode(open(x['own'], 'rb').read()).decode()
        return await self.clip_put(y), 'In the clipboard'
    async def clip_out(self):
        t = await asyncio.to_thread(facts.clip_get)
        if t is not None: return True, t, None
        x = next((x for x in self.clips.l[:1] if x['kind'] in ('image', 'files')), None)
        if x: p = [x['own']] if x['kind'] == 'image' else [p for p in x['paths'] if os.path.isfile(p)][:20]; self.lent.update({os.path.realpath(q): time.monotonic() + 600 for q in p}); return True, '', {'files': [{'path': os.path.realpath(q), 'name': 'Picture.png' if x['kind'] == 'image' else os.path.basename(q)} for q in p]}
        return False, 'The clipboard has no text.', None
    # what plays here goes on there
    async def handoff(self, d):
        m = await asyncio.to_thread(facts.media); u = m and m.get('url') or ''
        if not m: return False, 'Nothing is playing.', None
        if u.startswith('http'): await asyncio.to_thread(facts.press, 'pause'); return True, '', {'url': u, 'pos': m['pos'], 'title': m['title']}
        if u.startswith('file:'):
            from gi.repository import GLib; p = GLib.filename_from_uri(u)[0]
            if os.path.isfile(p): await asyncio.to_thread(facts.press, 'pause'); self.lent[os.path.realpath(p)] = time.monotonic() + 3600; return True, '', {'path': os.path.realpath(p), 'name': os.path.basename(p), 'size': os.path.getsize(p), 'pos': m['pos'], 'title': m['title']}
        return False, f'{m["name"]} does not tell where its film or music comes from.', None
    # notifications
    def note(self, d, m):
        pkg = str(m.get('pkg') or '')[:120]; title, text = str(m.get('title') or '')[:200], str(m.get('text') or '')[:2000]
        if m.get('t') == 'noteoff': x = next((x for x in self.notes.l[:200] if x.get('key') == m.get('key') and x.get('of') == d.id), None); x and x.update(gone=True); return
        if self.trust.right(d.id, 'notes') == 'no' or pkg in trust.setting('notesoff', []): return
        old = next((x for x in self.notes.l[:200] if m.get('key') and x.get('key') == m['key'] and x.get('of') == d.id), None); old and self.notes.drop(old); e = {'of': d.id, 'from': d.name, 'pkg': pkg, 'app': str(m.get('app') or '')[:60], 'title': title, 'text': text, 'key': m.get('key'), 'acts': [str(a)[:40] for a in m.get('acts') or []][:4], 'reply': m.get('reply'), 'link': next(iter(re.findall(r'https?://\S+', text)), '')}
        if trust.setting('notedays', 7): e = self.notes.add(**e); self.tell_windows({'t': 'note'})
        if not trust.setting('notes', True): return
        say = f'{e["app"]}: {title}' if e['app'] and e['app'] not in title else title; b = ([('reply', 'Reply')] if e['reply'] is not None else []) + ([('link', 'Open link')] if e['link'] else []) + [(f'a{i}', a) for i, a in enumerate(e['acts']) if i != e['reply']][:2] + ([('gone', 'Dismiss')] if e['key'] else []); loop = asyncio.get_running_loop()
        facts.notify(say, text[:500], 'phone-symbolic', b[:4] if m.get('key') else (), lambda a: a and loop.call_soon_threadsafe(self.note_do, e, a))
    def note_do(self, e, a, text=None):
        d = self.on.get(e['of'])
        if a == 'link': apps.spawn(['xdg-open', e['link']], 'link'); return
        if a == 'reply' and text is None: apps.spawn([sys.executable, '-m', 'knit', 'reply', str(e.get('n') or 0)] if os.environ.get('KNIT_SOCKET') else ['knit', 'reply', str(e.get('n') or 0)], 'reply'); return
        if d: d.line.put({'t': 'do', 'act': 'note', 'n': 0, 'who': 'This laptop', 'v': {'key': e['key'], 'do': 'gone' if a == 'gone' else 'reply' if a == 'reply' else 'act', 'i': e['reply'] if a == 'reply' else int(a[1:]) if a[1:].isdigit() else 0, 'text': text}}); a == 'gone' and e.update(gone=True)
    async def look_at_notes(self):
        """The laptop's own notifications, for the devices, if wanted."""
        want = trust.setting('notesout', False) and bool(self.on)
        if want and not self.out:
            try: p = self.out = await asyncio.create_subprocess_exec('busctl', '--user', 'monitor', '--json=short', "--match=type='method_call',interface='org.freedesktop.Notifications',member='Notify'", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, limit=16 << 20)
            except OSError: return
            async def read():
                while (l := await p.stdout.readline()):
                    try: x = json.loads(l); a = x['payload']['data']; app, title, text = a[0], a[3], a[4]
                    except (ValueError, KeyError, IndexError, TypeError): continue
                    if x.get('member') == 'Notify' and app != 'Knit' and not trust.setting('pause'): [d.line.put({'t': 'do', 'act': 'lapnote', 'n': 0, 'v': {'app': str(app)[:60], 'title': str(title)[:200], 'text': re.sub(r'<[^>]+>', '', str(text))[:1000]}}) for d in self.on.values()]
                self.out = None
            asyncio.ensure_future(read())
        elif not want and self.out: self.out.terminate(); self.out = None
    # the mouse that walks onto a device
    async def look_at_edge(self):
        e = {s: i for s, i in (trust.setting('edges') or {}).items() if i in self.on and self.on[i].state.get('hands')} if not trust.setting('pause') else {}
        if e == self.edge_for and (self.edge is None or self.edge.returncode is None): return
        if self.edge: self.edge.stdin.close(); self.edge = None; self.leave()
        self.edge_for = e
        if not e: return
        p = self.edge = await asyncio.create_subprocess_exec(sys.executable, '-m', 'knit.edge', json.dumps(e), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        async def read():
            while (l := await p.stdout.readline()):
                try: self.walk(json.loads(l), p)
                except (ValueError, IndexError, KeyError) as x: print('edge:', repr(x), file=sys.stderr)
            self.leave()
        asyncio.ensure_future(read())
    def leave(self):
        if self.over: d = self.on.get(self.over['id']); d and d.line.put({'t': 'mouse', 'v': ['out']}); self.hides('edge')
        self.over = None
    def walk(self, m, p):
        """The place of the mouse on the device is kept here; beyond the edge it came over, it goes back."""
        from .hands import CHARS; k = m[0]
        if k == 'in':
            d = self.on.get(m[1])
            if not d: p.stdin.write(b'{"back": null}\n'); return
            w, h = float(d.state.get('w') or 400), float(d.state.get('h') or 800); s, at = m[2], m[3]; self.over = {'id': m[1], 'side': s, 'w': w, 'h': h, 'x': {'right': 2, 'left': w - 2}.get(s, at * w), 'y': {'bottom': 2, 'top': h - 2}.get(s, at * h), 'mods': set()}; self.shows('edge', f'Mouse and keyboard are on {d.name}', 'edge', None, m[1]); d.line.put({'t': 'mouse', 'v': ['p', self.over['x'] / w, self.over['y'] / h]}); return
        o = self.over
        if k == 'out': return self.leave()
        d = o and self.on.get(o['id'])
        if not d: p.stdin.write(b'{"back": null}\n'); return
        put = lambda *v: d.line.put({'t': 'mouse', 'v': list(v)})
        if k == 'm':
            o['x'] += m[1]; o['y'] += m[2]; s = o['side']; gone = {'right': o['x'] < 0, 'left': o['x'] > o['w'], 'top': o['y'] > o['h'], 'bottom': o['y'] < 0}[s]
            if gone: p.stdin.write(json.dumps({'back': o['y'] / o['h'] if s in ('left', 'right') else o['x'] / o['w']}).encode() + b'\n'); return
            o['x'], o['y'] = max(0, min(o['w'], o['x'])), max(0, min(o['h'], o['y'])); put('p', o['x'] / o['w'], o['y'] / o['h'])
        elif k in ('b', 's'): put(*m)
        elif k == 'c':
            n, down = m[1], m[2]; M = {42: 'shift', 54: 'shift', 29: 'ctrl', 97: 'ctrl', 56: 'alt', 100: 'alt', 125: 'super'}
            if n in M: (o['mods'].add if down else o['mods'].discard)(M[n]); return
            if not down: return
            S = {14: 0xff08, 111: 0xffff, 28: 0xff0d, 96: 0xff0d, 15: 0xff09, 105: 0xff51, 103: 0xff52, 106: 0xff53, 108: 0xff54, 102: 0xff50, 107: 0xff57, 1: 0xff1b}
            if 'ctrl' in o['mods']:
                if n == 47: asyncio.ensure_future(self.paste_there(put))
                return
            if 'super' in o['mods']: return n in (35, 14, 19) and put('g', {35: 'home', 14: 'back', 19: 'recents'}[n])
            if n in S: return put('k', S[n], 1)
            c = next((c for c, (q, up) in CHARS.items() if q == n and up == ('shift' in o['mods'])), None); c and c.isprintable() and put('x', c)
    async def paste_there(self, put): t = await asyncio.to_thread(facts.clip_get); t and put('x', t[:20000])
def little(p, size=320):
    b = None
    try:
        import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf
        b = bytes(GdkPixbuf.Pixbuf.new_from_file_at_scale(p, size, size, True).save_to_bufferv('png', [], [])[1])
    except Exception: pass
    return base64.b64encode(b).decode() if b else None

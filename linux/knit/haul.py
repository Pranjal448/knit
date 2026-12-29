"""Files between any two devices: from a pendrive in the laptop to a phone, from a phone to a tablet, whole folders as well. The laptop asks one side and tells the other; the content only passes through."""
import asyncio, errno, hashlib, os, secrets, shutil, time
from . import disk, drives
def bytes_(n): return f'{n / 1e9:.1f} GB' if n >= 1e9 else f'{n / 1e6:.0f} MB'
class No(Exception): pass
class Off:
    """A file of this laptop, as if a device were sending it."""
    def __init__(self, path, job): self.f = open(path, 'rb'); self.job = job; self.s = hashlib.sha256(); self.over = False
    async def send(self, x): pass
    async def get(self):
        if self.over or self.job['stop']: return None
        d = await asyncio.to_thread(self.read)
        if d: return 1, d
        self.over = True; return 0, {'end': 1, 'sha': self.s.hexdigest()}
    def read(self): d = self.f.read(1 << 18); self.s.update(d); return d
class Haul:
    def haul_begin(self): self.hauls, self.tickets = {}, {}
    def page(self, who): return self.trust.devices.get(who, {}).get('what') == 'browser'
    FILES = ('ls', 'find', 'mkdir', 'rename', 'move', 'trash', 'small', 'copy', 'eject', 'ticket')
    async def ticket(self, who, name, d):
        """A link for a browser: this one file, for ten minutes."""
        dev, path = str(d.get('of') or 'laptop'), str(d.get('path') or '')
        if not await self.may(who, name, 'disk'): return False, self.NO, None
        if dev == 'laptop':
            try: path = await asyncio.to_thread(disk.ok, path)
            except OSError: return False, 'That is not shared.', None
        now = time.monotonic(); self.tickets = {k: x for k, x in self.tickets.items() if x[-1] > now}; k = secrets.token_urlsafe(24); self.tickets[k] = (who, name, dev, path, str(d.get('name') or os.path.basename(path)), str(d.get('mime') or ''), now + 600); return True, '', k
    async def files_of(self, dev, act, wait=30, **v):
        """An order about files to any device; brings its data back."""
        if dev == 'laptop': ok, say, d = await asyncio.to_thread(disk.do, act, {'v': v})
        else: r = await self.pass_on('laptop', 'Knit', dev, {'act': act, 'v': v}, True); ok, say, d = (*r, None)[:3]
        if not ok: raise No(say or 'That did not work.')
        return d
    async def copy(self, who, name, v):
        """{from, items: [{path, name, dir, size}], to, folder, move}: starts, and says so at once; the rest is seen in the list of transfers."""
        src, dst, folder = str(v.get('from')), str(v.get('to')), v.get('folder') or ''; items = [x for x in v.get('items') or [] if isinstance(x, dict) and x.get('path')][:2000]
        if not items: return False, 'Nothing was chosen.'
        if who == 'laptop' and 'up/' in (src[:3], dst[:3]): return (await self.guest.copy(v))[:2]
        for d in {src, dst}:
            if (d == 'laptop' or self.page(who)) and not await self.may(who, name, 'disk'): return False, self.NO
            if d != 'laptop' and d not in self.on: return False, 'That device is not connected right now.'
        if src == dst and any((folder + '/').startswith(str(x['path']).rstrip('/') + '/') for x in items): return False, 'A folder cannot go into itself.'
        if dst == 'laptop':
            try: folder = folder and self.spot(folder, who == 'laptop')
            except OSError: return False, 'That lies outside the shared folders.'
        if v.get('move') and src == dst:
            try: [await self.files_of(src, 'move', path=x['path'], to=folder) for x in items]
            except No as e: return False, str(e)
            return True, 'Moved'
        self.n += 1; k = f'h{self.n}'; names = {'laptop': 'the laptop', **{i: d.name for i, d in self.on.items()}}; j = self.jobs[k] = {'id': k, 'name': items[0].get('name') or 'Files' if len(items) == 1 else f'{len(items)} things', 'size': 0, 'done': 0, 'from': src, 'to': dst, 'state': 'on', 'by': who, 'files': 0, 'gone': 0}; h = self.hauls[k] = {'job': j, 'base': 0, 'part': 0, 'stop': False, 'line': None, 'end': None, 'own': who == 'laptop'}
        class Stop: close = staticmethod(lambda: self.halt(h))
        j['_line'] = Stop; asyncio.ensure_future(self.carry(k, h, j, src, dst, folder, items, bool(v.get('move')), names)); self.tell_all(); return True, f'Copying to {names.get(dst, "the device")}'
    @staticmethod
    def spot(path, own):
        """Who sits at this laptop may use every folder; the others only the shared ones."""
        if own and os.path.isdir(path): return os.path.realpath(path)
        return disk.ok(path)
    @staticmethod
    def halt(h): h['stop'] = True; h['line'] and h['line'].close(); h['end'] and not h['end'].done() and h['end'].set_result((False, 'Stopped.'))
    async def carry(self, k, h, j, src, dst, folder, items, move, names):
        ok, say = False, 'It was interrupted.'
        try:
            todo, dirs = [], []; size = 0
            async def walk(x, way):
                nonlocal size
                if h['stop']: raise No('Stopped.')
                if len(todo) + len(dirs) > 50000: raise No('These are too many files at once.')
                if not x.get('dir'): todo.append((x, way)); size += x.get('size') or 0; j['size'] = size; return
                me = (*way, x['name']); dirs.append(me)
                for y in await (asyncio.to_thread(disk.ls, x['path'], h['own']) if src == 'laptop' else self.files_of(src, 'ls', path=x['path'])): await walk(y, me)
            for x in items: await walk(x, ())
            j['files'] = len(todo); from .hub import free_name; free = await self.room(dst, folder)
            if free is not None and size > free - (20 << 20): raise No(f'There is not enough space there: {bytes_(size)} are needed, {bytes_(max(0, free))} are free.')
            where = {(): folder}
            if dirs and not folder:   # the place where a device keeps what it gets
                if dst != 'laptop': raise No('Choose a folder for that.')
                where[()] = self.folder; os.makedirs(self.folder, exist_ok=True)
            for d in dirs:
                if dst == 'laptop': p = free_name(where[d[:-1]], d[-1]); os.mkdir(p); where[d] = p
                else: where[d] = str(await self.files_of(dst, 'mkdir', path=where[d[:-1]], name=d[-1], other=1))
            last = 0
            for n, (x, way) in enumerate(todo):
                if h['stop']: raise No('Stopped.')
                h['part'] = 0; good, why = await self.one_file(k, h, src, dst, where[way], x, len(todo) - 1 - n, bool(way))
                if not good: raise No(why or 'It did not arrive whole.')
                h['base'] += x.get('size') or 0; j['gone'] = n + 1; j['done'] = h['base']; h['part'] = 0
                if time.monotonic() - last > .4: last = time.monotonic(); self.tell_all()
            if move: [await self.files_of(src, 'trash', path=x['path']) for x in items]
            if dst == 'laptop' and (x := await asyncio.to_thread(drives.at, folder or '/')) and x['out']: await asyncio.to_thread(self.settle_disk, x['path'])
            ok, say = True, (j['name'] if len(items) == 1 else f'{len(todo)} files') + ' arrived'
        except No as e: say = str(e)
        except (OSError, KeyError, TypeError) as e: say = self.reason(e)
        except Exception as e: import sys; print('haul:', repr(e), file=sys.stderr)
        finally: j.pop('_line', None); j['state'] = 'ok' if ok else 'bad'; j['say'] = say; self.hauls.pop(k, None); self.tell_all(); asyncio.get_running_loop().call_later(120 if ok else 600, lambda: self.jobs.pop(k, None))
    @staticmethod
    def reason(e): return {errno.ENOSPC: 'There is no space left.', errno.EFBIG: 'One file is larger than 4 GB, and this drive (FAT32) cannot hold that.', errno.EROFS: 'This drive is locked against writing.', errno.EIO: 'The drive was pulled out, or it is damaged.', errno.EACCES: 'This place cannot be written.', errno.ENOENT: 'It is not there any more.'}.get(getattr(e, 'errno', None), 'The file could not be written.')
    @staticmethod
    def settle_disk(p):
        """A pendrive has everything before we say so."""
        try: fd = os.open(p, os.O_RDONLY); import ctypes; ctypes.CDLL(None).syncfs(fd); os.close(fd)
        except OSError: pass
    async def room(self, dev, folder):
        if dev == 'laptop':
            try: return shutil.disk_usage(folder or self.folder).free
            except OSError: return None
        try: l = await self.files_of(dev, 'ls', path='')
        except No: return None
        r = max((x for x in l or [] if folder.startswith(str(x.get('path')))), key=lambda x: len(x['path']), default=None); return (r or {}).get('free') or self.on[dev].state.get('free') if dev in self.on else None
    async def one_file(self, k, h, src, dst, folder, x, left, deep):
        """One file, whichever way it goes. Two of three ways need the laptop only as a post office."""
        if src == 'laptop' and dst == 'laptop': return await asyncio.to_thread(self.here_to_here, h, x, folder or self.folder)
        if src == 'laptop':
            p = os.path.realpath(x['path']) if h['own'] else disk.ok(x['path']); j = Part(h, {'to': dst, 'name': x['name'], 'size': os.path.getsize(p), 'done': 0}); o = Off(p, h)
            try: return await self.on_to(o, {'folder': folder or None, 'left': left, 'mime': x.get('mime'), 'quiet': 1}, j, 'The laptop')
            finally: o.f.close()
        f = h['end'] = asyncio.get_running_loop().create_future(); await self.files_of(src, 'fetch', path=x['path'], **{'for': dst, 'haul': k, **({'folder': folder} if folder else {})}); seen, at = -1, time.monotonic()
        while not f.done():
            await asyncio.wait({f}, timeout=2)
            if h['part'] != seen: seen, at = h['part'], time.monotonic()
            elif time.monotonic() - at > 60 or src not in self.on: h['line'] and h['line'].close(); return False, 'The other device did not answer any more.'
        return f.result()
    def here_to_here(self, h, x, folder):
        from .hub import free_name; p = os.path.realpath(x['path']) if h['own'] else disk.ok(x['path']); q = free_name(folder, x['name']); t = q + '.part'
        try:
            with open(p, 'rb') as a, open(t, 'xb') as b:
                while (d := a.read(1 << 20)):
                    if h['stop']: return False, 'Stopped.'
                    b.write(d); h['part'] += len(d); h['job']['done'] = h['base'] + h['part']
            shutil.copystat(p, t); os.replace(t, q); return True, ''
        except OSError as e: return False, self.reason(e)
        finally:
            if os.path.exists(t): os.remove(t)
    async def hauled(self, line, h, name):
        """A device brings a file that was asked for in here."""
        w = self.hauls.get(h.get('haul')); f = w and w['end']
        if not f or f.done() or w['stop']: await line.send({'ok': False, 'say': 'Stopped.'}); return
        if h.get('bad'): f.set_result((False, str(h['bad'])[:200])); return
        w['line'] = line; to = w['job']['to']; j = Part(w, {'from': w['job']['from'], 'to': to, 'name': str(h.get('name'))[:200], 'size': int(h.get('size') or 0), 'done': 0}); ok, say = False, 'It was interrupted.'; g = {**{k: h.get(k) for k in ('name', 'size', 'mime', 'folder', 'left')}, 'quiet': 1}
        try: ok, say = await (self.keep(line, g, j, name) if to == 'laptop' else self.on_to(line, g, j, name))
        except OSError as e: say = self.reason(e)
        finally:
            w['line'] = None; f.done() or f.set_result((ok, say))
            try: await line.send({'ok': ok, 'say': say})
            except Exception: pass
    async def fetched(self, who, name, dev, path, start=0):
        """(head, line, done) for a file on another device, from any place in it; the caller reads the line and calls done."""
        if dev not in self.on: raise No('That device is not connected right now.')
        self.n += 1; sid = f'f{self.n}'; f = self.waits[sid] = asyncio.get_running_loop().create_future(); self.on[dev].line.put({'t': 'do', 'act': 'read', 'n': self.n, 'who': name, 'v': {'path': path, 'from': start, 'sid': sid}})
        try: line, over = await asyncio.wait_for(f, 20)
        except asyncio.TimeoutError: raise No('The other device did not answer.') from None
        finally: self.waits.pop(sid, None)
        a = await asyncio.wait_for(line.get(), 30)
        if not a or a[0] or not a[1].get('ok'): over.set(); raise No(a[1].get('say') if a and not a[0] else 'The other device did not answer.')
        return a[1], line, over.set
class Part(dict):
    """The progress of one file, counted into the whole."""
    def __init__(self, h, d): super().__init__(d); self.h = h
    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        if k == 'done': self.h['part'] = v; self.h['job']['done'] = self.h['base'] + v

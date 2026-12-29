"""Terminals that stay: a shell goes on while no device looks at it, and shows its last pages when one comes back."""
import asyncio, fcntl, os, pty, signal, struct, termios, time
class Shell:
    def __init__(self, n, cols, rows, over):
        self.n, self.over = n, over; self.back = bytearray(); self.lines = set(); self.since = time.time(); self.title = 'Terminal ' + str(n); self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.chdir(os.path.expanduser('~')); e = {k: v for k, v in os.environ.items() if not k.startswith(('KNIT_', 'PYTHON'))}; e.update(TERM='xterm-256color', COLORTERM='truecolor'); sh = os.environ.get('SHELL') or '/bin/bash'
            try: os.execvpe(sh, ['-' + os.path.basename(sh)], e)
            finally: os._exit(127)
        os.set_blocking(self.fd, False); self.size(cols, rows); self.loop = asyncio.get_running_loop(); self.loop.add_reader(self.fd, self.heard); self.queue = b''
    def size(self, cols, rows):
        try: fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', max(2, min(500, int(rows))), max(10, min(500, int(cols))), 0, 0))
        except (OSError, ValueError, TypeError): pass
    def heard(self):
        try: d = os.read(self.fd, 65536)
        except BlockingIOError: return
        except OSError: d = b''
        if not d: return self.end()
        self.back += d; del self.back[:-200000]
        for l in list(self.lines): l.put(d) if l.waiting() < 4 << 20 else l.close()
    def write(self, d):
        self.queue += d
        try: n = os.write(self.fd, self.queue); self.queue = self.queue[n:]
        except BlockingIOError: pass
        except OSError: self.queue = b''; return
        if self.queue: self.loop.call_later(.02, self.write, b'')
    def now(self):
        """What runs in it at the moment."""
        try: return open(f'/proc/{os.tcgetpgrp(self.fd)}/comm').read().strip()
        except OSError: return ''
    def end(self):
        if self.fd < 0: return
        self.loop.remove_reader(self.fd); os.close(self.fd); self.fd = -1
        try: os.kill(self.pid, signal.SIGHUP)
        except OSError: pass
        self.loop.run_in_executor(None, self.reap); [(l.put({'over': True}), l.close()) for l in list(self.lines)]; self.over(self)
    def reap(self):
        for i in range(30):
            try:
                if os.waitpid(self.pid, os.WNOHANG)[0]: return
            except OSError: return
            time.sleep(.1)
            if i == 20:
                try: os.kill(self.pid, signal.SIGKILL)
                except OSError: return
class Shells:
    def __init__(self): self.all = {}; self.n = 0
    def list(self): return [{'n': s.n, 'title': s.title, 'now': s.now(), 'since': int(s.since), 'seen': len(s.lines)} for s in self.all.values()]
    async def attend(self, line, h):
        s = self.all.get(h.get('n'))
        if not s:
            if len(self.all) >= 12: await line.send({'ok': False, 'say': 'Twelve terminals are open already.'}); return
            self.n += 1; s = self.all[self.n] = Shell(self.n, h.get('cols') or 80, h.get('rows') or 24, lambda x: self.all.pop(x.n, None))
        else: s.size(h.get('cols') or 80, h.get('rows') or 24)
        await line.send({'ok': True, 'n': s.n}); s.back and line.put(bytes(s.back)); s.lines.add(line)
        try:
            while (f := await line.get()):
                if f[0]: s.write(f[1])
                elif isinstance(f[1], dict):
                    if 'cols' in f[1]: s.size(f[1]['cols'], f[1].get('rows') or 24)
                    if f[1].get('end'): s.end()
        finally: s.lines.discard(line)
    def close(self): [s.end() for s in list(self.all.values())]

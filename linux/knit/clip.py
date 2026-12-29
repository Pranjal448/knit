"""The clipboard of the desktop, read and written without a window: a short remote-control session does it, GNOME then keeps the text."""
import os, select, sys
KINDS = ['text/plain;charset=utf-8', 'text/plain', 'UTF8_STRING', 'STRING', 'TEXT']
def work(put=None, paste=False):
    """put: text for the clipboard. With paste it is also pasted into the app in front, and the old text comes back: GNOME cannot type letters that the keyboard does not have."""
    import time; from gi.repository import GLib, Gio; from .mutter import Remote, RD, V
    r = Remote(); f = RD + '.Session'; now = [put]; given = [0, 0.0]; c = GLib.MainContext.default()
    def ask(how, args): return r.b.call_with_unix_fd_list_sync(RD, r.path, f, how, args, None, 0, 3000, None, None)
    def give(b, n, p, i, s, a):
        kind, serial = a.unpack(); ok = False
        try:
            x, l = ask('SelectionWrite', V('(u)', (serial,))); fd = l.get(x.unpack()[0])
            with os.fdopen(fd, 'wb') as h: h.write(now[0].encode())
            ok = True
        finally: r.tell('SelectionWriteDone', '(ub)', serial, ok); given[0] += ok; given[1] = time.monotonic()
    def offer(t): now[0] = t; given[0] = 0; r.call(RD, r.path, f, 'SetSelection', V('(a{sv})', ({'mime-types': V('as', KINDS)},)))
    def pump(most, quiet):
        """Until nobody has asked for the text for a while."""
        end = time.monotonic() + most
        while time.monotonic() < end and not (given[0] and time.monotonic() - given[1] > quiet): c.iteration(False) or time.sleep(.004)
        return given[0] > 0
    def read():
        for k in KINDS:
            try:
                x, l = ask('SelectionRead', V('(s)', (k,)))
                fd = l.get(x.unpack()[0]); os.set_blocking(fd, False); d = b''; end = time.monotonic() + 1.5
                while time.monotonic() < end and len(d) < 1 << 20:   # older programs take a moment before they hand it over
                    if not select.select([fd], [], [], .3)[0]: continue
                    p = os.read(fd, 1 << 16)
                    if not p: break
                    d += p
                os.close(fd)
                if d: return d.decode('utf-8', 'replace')
            except (GLib.Error, OSError): continue
    r.b.signal_subscribe(RD, f, 'SelectionTransfer', r.path, None, 0, give); r.start(); r.call(RD, r.path, f, 'EnableClipboard', V('(a{sv})', ({},)))
    if put is None: x = read()
    elif paste:
        old = read(); offer(put); pump(.25, .03); [r.key(k, d) for k, d in ((29, True), (47, True), (47, False), (29, False))]; given[0] = 0; x = pump(.45, .12)
        if not x: time.sleep(.1)   # GNOME gave it out itself
        x = True; old is not None and (offer(old), pump(.5, .05))
    else: offer(put); x = pump(1.5, .25)
    r.stop(); return x
def child(*a, text=None):
    import subprocess
    try: p = subprocess.run([sys.executable, '-m', 'knit.clip', *a], input=text, capture_output=True, text=True, timeout=8); return p.returncode == 0, p.stdout
    except (OSError, subprocess.SubprocessError): return False, ''
def put(t): return child('put', text=t)[0]
def paste(t): return child('paste', text=t)[0]
def get(): ok, t = child('get'); return t if ok else None
if __name__ == '__main__':
    try: x = work() if sys.argv[1] == 'get' else work(sys.stdin.read(), sys.argv[1] == 'paste')
    except Exception as e: print(e, file=sys.stderr); sys.exit(1)
    if sys.argv[1] == 'get' and x is not None: sys.stdout.write(x)
    sys.exit(0 if (x if sys.argv[1] != 'get' else x is not None) else 1)

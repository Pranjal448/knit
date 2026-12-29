"""The phone's terminal against GNOME's own (VTE): the same bytes must give the same page. Real programs, and random orders."""
import gi, os, pty, random, subprocess, sys, time, fcntl, termios, struct, select; gi.require_version('Gtk', '3.0'); gi.require_version('Vte', '2.91'); from gi.repository import Gtk, Vte, GLib
S = os.environ.get('VT', '/tmp/claude-1000/s/793112553818/scratchpad/vt'); JAVA = os.path.expanduser('~/app-builder/tools/java/bin/java'); W, H = 80, 24; good = bad = 0; os.makedirs(S, exist_ok=True); D = os.path.dirname(os.path.abspath(__file__)); subprocess.run([JAVA + 'c', '-d', S, D + '/../android/app/src/main/java/io/github/knit/Vt.java', D + '/java/VtTest.java'], check=True)
def record(cmd, keys=()):
    pid, fd = pty.fork()
    if pid == 0: os.environ.update(TERM='xterm-256color', LANG='C.UTF-8', LESS='', HISTFILE='/dev/null'); os.execvp(cmd[0], cmd)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', H, W, 0, 0)); out = b''; todo = list(keys); quiet = time.monotonic()
    while True:
        r = select.select([fd], [], [], .25)[0]
        if r:
            try: d = os.read(fd, 65536)
            except OSError: break
            if not d: break
            out += d; quiet = time.monotonic()
        elif todo: k = todo.pop(0); os.write(fd, k)
        elif time.monotonic() - quiet > .6: break
    try: os.kill(pid, 9)
    except OSError: pass
    os.close(fd); os.waitpid(pid, 0); return out
win = Gtk.Window(); term = Vte.Terminal(); term.set_size(W, H); term.set_scrollback_lines(0); win.add(term); win.show_all(); l = GLib.MainLoop(); GLib.timeout_add(500, l.quit); l.run()
import unicodedata
def cells(c): return 0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1
def cut(l):
    out, n = [''], 0
    for c in l:
        w = cells(c)
        if n + w > W: out.append(''); n = 0
        out[-1] += c; n += w
    return [x.rstrip() for x in out]
def theirs(d):
    term.reset(True, True); term.set_size(W, H); term.feed(d); l = GLib.MainLoop(); GLib.timeout_add(60, l.quit); l.run(); t = term.get_text_format(Vte.Format.TEXT) or ''; r = [y for x in t.split('\n') for y in cut(x.expandtabs(8))][:H]; return r + [''] * (H - len(r))
def ours(d, n=4096): open(S + '/in', 'wb').write(d); p = subprocess.run([JAVA, '-cp', S, 'io.github.knit.VtTest', S + '/in', str(W), str(H), str(n)], capture_output=True); r = [x.rstrip() for x in p.stdout.decode().split('\n')][:H]; return r + [''] * (H - len(r)), p.stderr.decode()
def check(name, d):
    global good, bad; a = theirs(d); b, e = ours(d); c, _ = ours(d, 3); same = a == b; good += same and b == c; bad += not (same and b == c); print('ok  ' if same and b == c else 'FAIL', name, len(d), e.strip()[-90:] if not same else '')
    if not same: [print(f'  {i:2} vte |{x[:76]}|\n     we |{y[:76]}|') for i, (x, y) in enumerate(zip(a, b)) if x != y][:0]; k = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:4]; [print(f'  {i} vte |{x[:90]}|\n    we |{y[:90]}|') for i, x, y in k]
    elif b != c: print('   differs when cut into bytes')
F = '/usr/share/common-licenses/GPL-3'
for name, cmd, keys in (('ls', ['ls', '--color', '-la', '/etc'], []), ('less', ['less', F], [b' ', b' ', b'k', b'/warranty\r', b'G']), ('vim', ['vi', F], [b'10j', b'dd', b'ihello \xe2\x82\xac w\xc3\xb6rld\x1b', b':set nu\r', b'G', b'\x02']), ('nano', ['nano', F], [b'\x16', b'\x16', b'abc', b'\x1b[A']), ('top', ['top', '-n', '2', '-d', '0.3'], []), ('htop', ['htop'], [b'\x1b[B', b't']), ('man', ['man', 'ls'], [b' ', b'b']), ('git', ['git', '--help'], []), ('dialog', ['whiptail', '--yesno', 'Is this fine?', '10', '40'], [b'\t']), ('python', ['python3', '-c', 'print("\\u4f60\\u597d wide \\U0001f600 x" * 9); print("a\\tb\\tc"); print("e\\u0301" * 90)'], []), ('bash', ['bash', '--norc', '-i'], [b'echo one two\x01\x0b\x19\x19\r', b'printf "\\e[5;10Hhere\\e[1;1H"\r', b'seq 50\r', b'clear\r', b'ls /\r'])):
    if subprocess.run(['which', cmd[0]], capture_output=True).returncode: print('--  ', name, 'is not installed'); continue
    check(name, record(cmd, keys))
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 7); R = random.randint
for n in range(int(sys.argv[2]) if len(sys.argv) > 2 else 60):
    d = b''
    for i in range(R(20, 400)):
        k = R(0, 24); a, b = R(0, 30), R(0, 90)
        d += [b'word %d ' % i, b'\r\n', b'\x1b[%d;%dH' % (a, b), b'\x1b[%dA' % a, b'\x1b[%dB' % a, b'\x1b[%dC' % b, b'\x1b[%dD' % b, b'\x1b[%dJ' % R(0, 2), b'\x1b[%dK' % R(0, 2), b'\x1b[%dL' % R(1, 5), b'\x1b[%dM' % R(1, 5), b'\x1b[%dP' % R(1, 9), b'\x1b[%d@' % R(1, 9), b'\x1b[%dX' % R(1, 9), b'\x1b[%d;%dr' % (R(1, 10), R(12, 24)), b'\x1bM', b'\x1bD', b'\x1b7', b'\x1b8', b'\x1b[%dS' % R(1, 4), b'\x1b[%dT' % R(1, 4), b'x' * R(1, 100), b'\t', b'\x08' * R(1, 9), b'\x1b[%dG' % b][k]
    a, b = theirs(d), ours(d)[0]; good += a == b; bad += a != b
    if a != b:
        lo, hi = 0, len(d)   # the first place where they part
        print('FAIL random', n, len(d)); k = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:2]; [print(f'  {i} vte |{x[:90]}|\n    we |{y[:90]}|') for i, x, y in k]; open(S + f'/bad{n}', 'wb').write(d)
        if bad > 12: break
print(good, 'good', bad, 'bad')

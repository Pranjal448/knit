"""What other programs get from the clipboard after Knit has filled it: pictures, files, formatted text."""
import base64, json, os, subprocess, sys, time
from knit.mutter import Remote, RD, V
from gi.repository import GLib
def ok(t, y, i=''): print('ok  ' if y else 'FAIL', t, '' if y else str(i)[:400], flush=True)
p = subprocess.Popen([sys.executable, '-m', 'knit.board'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); time.sleep(.8)
def put(**x): p.stdin.write(json.dumps(x) + '\n'); p.stdin.flush(); time.sleep(.5)
def read(kind):
    r = Remote(); f = RD + '.Session'; r.start(); r.call(RD, r.path, f, 'EnableClipboard', V('(a{sv})', ({},)))
    try: x, l = r.b.call_with_unix_fd_list_sync(RD, r.path, f, 'SelectionRead', V('(s)', (kind,)), None, 0, 3000, None, None); fd = l.get(x.unpack()[0]); os.set_blocking(fd, True); return os.fdopen(fd, 'rb').read()
    except GLib.Error as e: return e.message.encode()
    finally: r.stop()
png = subprocess.run(['ffmpeg', '-v', 'quiet', '-f', 'lavfi', '-i', 'color=red:s=64x64', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True).stdout
put(kind='image', data=base64.b64encode(png).decode()); b = read('image/png'); ok('picture', b[:4] == b'\x89PNG', b[:80]); put(kind='text', text='fat', html='<b>fat</b>'); b = read('text/html'); ok('formatted', b == b'<b>fat</b>', b); b = read('text/plain;charset=utf-8'); ok('and plain', b == b'fat', b); put(kind='files', paths=['/etc/host name.txt', '/etc/passwd']); b = read('text/uri-list'); ok('files', b == b'file:///etc/host%20name.txt\r\nfile:///etc/passwd\r\n', b); b = read('x-special/gnome-copied-files'); ok('files for the file manager', b.startswith(b'copy\nfile:///'), b); p.stdin.close(); time.sleep(.4); ok('ends', p.poll() == 0)

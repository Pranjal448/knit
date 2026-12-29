"""The phone as microphone, camera and loudspeaker of this laptop."""
import fcntl, glob, json, os, re, struct, subprocess, sys, threading
MIC = '{ media.class = Audio/Source, node.name = knit_mic, node.description = "Phone microphone", node.nick = "Phone microphone", node.virtual = true }'
DIE = ['setpriv', '--pdeathsig', 'TERM']   # ends together with the hub
def mic(name, hz=48000):
    d = MIC.replace('Phone microphone', name.replace('"', '').replace('\\', '')[:40] + ' microphone'); p = subprocess.Popen([*DIE, 'pw-cat', '--playback', '--raw', '--format', 's16', '--rate', str(max(8000, min(48000, hz))), '--channels', '1', '--latency', '20ms', '-P', d, '-'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0)
    fcntl.fcntl(p.stdin, 1031, 8192); os.set_blocking(p.stdin.fileno(), False); return p   # little fits in, so nothing old is heard when an app starts to listen
def say(p, d):
    """Sound for the microphone; it is lost while no app listens."""
    for i in range(0, len(d), 3840):
        try: os.write(p.stdin.fileno(), d[i:i + 3840])
        except BlockingIOError: return
        except OSError: return
def sound(app=None): return subprocess.Popen([*DIE, 'pw-cat', '--record', *(['--target', str(int(app))] if app else []), '--raw', '--format', 's16', '--rate', '48000', '--channels', '2', '--latency', '20ms', '-P', '{ ' + ('' if app else 'stream.capture.sink = true, ') + 'node.name = knit_sound, media.name = "Sound for the phone" }', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
def packed(p):
    """The same sound as Opus, 96 kbit/s instead of 1500: each packet with its length and an RTP header before it."""
    return subprocess.Popen([*DIE, 'gst-launch-1.0', '-q', 'fdsrc', 'blocksize=3840', '!', 'rawaudioparse', 'format=pcm', 'pcm-format=s16le', 'sample-rate=48000', 'num-channels=2', '!', 'opusenc', 'bitrate=96000', 'frame-size=20', '!', 'rtpopuspay', '!', 'rtpstreampay', '!', 'fdsink', 'sync=false'], stdin=p.stdout, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
def speaker(name):
    p = subprocess.Popen([*DIE, 'pw-cat', '--playback', '--raw', '--format', 's16', '--rate', '48000', '--channels', '2', '--latency', '40ms', '-P', '{ node.name = knit_play, media.name = "' + re.sub(r'["\\\\]', '', name)[:40] + '" }', '-'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0); fcntl.fcntl(p.stdin, 1031, 32768); os.set_blocking(p.stdin.fileno(), False); return p
def streams():
    """Apps that play something now, so that a phone can hear just one of them."""
    try: l = json.loads(subprocess.run(['pw-dump'], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.SubprocessError): return []
    out = []
    for x in l:
        p = (x.get('info') or {}).get('props') or {}
        if p.get('media.class') == 'Stream/Output/Audio' and p.get('node.name') != 'knit_play': out.append({'id': p.get('object.serial', x['id']), 'name': p.get('application.name') or p.get('node.name') or 'App', 'title': p.get('media.name') or ''})
    return out
def loop_devices():
    """The video devices that apps see as cameras; there only after the one-time set-up."""
    out = []
    for n in glob.glob('/sys/class/video4linux/video*/name'):
        try: open(n).read().strip().startswith(('Phone camera', 'Knit camera')) and out.append('/dev/' + n.split('/')[4])
        except OSError: pass
    return sorted(out, key=lambda x: int(x[10:]))
def loop_device(): l = loop_devices(); return l[0] if l else None
SETUP = '''set -e
echo 'options v4l2loopback devices=4 video_nr=42,43,44,45 card_label="Knit camera 1,Knit camera 2,Knit camera 3,Knit camera 4" exclusive_caps=1,1,1,1' > /etc/modprobe.d/knit.conf
echo v4l2loopback > /etc/modules-load.d/knit.conf
modprobe -r v4l2loopback 2>/dev/null || true
modprobe v4l2loopback'''
def set_up():
    """Asks for the password once; afterwards the camera is there after every start."""
    try: return subprocess.run(['pkexec', 'sh', '-c', SETUP], capture_output=True, timeout=180).returncode == 0 and loop_device() is not None
    except (OSError, subprocess.SubprocessError): return False
def cam(turn=0, w=1280, h=720, mirror=False): d = os.environ.get('KNIT_CAMERA') or loop_device(); return d and subprocess.Popen([sys.executable, '-m', 'knit.ears', d, str(turn), str(w), str(h), str(int(mirror))], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
def picture(device, turn=0, w=1280, h=720, mirror=0, name='Knit camera'):
    """H.264 in, moving pictures out; 1280x720 or what the phone sends."""
    import gi; gi.require_version('Gst', '1.0'); from gi.repository import Gst, GLib; Gst.init(None); sink = f'v4l2sink device={device} sync=false' if device.startswith('/dev/') else 'pipewiresink name=pw mode=provide sync=false' if device == 'pipewire' else device
    p = Gst.parse_launch(f'appsrc name=in is-live=true format=time do-timestamp=true caps=video/x-h264,stream-format=byte-stream,alignment=au max-bytes=8000000 ! h264parse ! avdec_h264 max-threads=2 ! videoflip method={ {90: 'clockwise', 180: 'rotate-180', 270: 'counterclockwise'}.get(turn, 'none') } ! {"videoflip method=horizontal-flip ! " if mirror else ""}videoscale add-borders=true ! videoconvert ! video/x-raw,format=YUY2,width={w},height={h},pixel-aspect-ratio=1/1 ! {sink}')
    if device == 'pipewire': import hashlib; p.get_by_name('pw').set_property('stream-properties', Gst.Structure.new_from_string('p,media.class=Video/Source,media.role=Camera,node.name=knit_cam_%s,node.description="%s"' % (hashlib.md5(name.encode()).hexdigest()[:8], name.replace('"', ''))))   # without the set-up: programs that ask PipeWire for cameras see it
    src = p.get_by_name('in'); loop = GLib.MainLoop(); b = p.get_bus(); b.add_signal_watch(); b.connect('message::error', lambda *_: loop.quit()); p.set_state(Gst.State.PLAYING)
    def feed():
        i = sys.stdin.buffer
        while (h := i.read(4)) and len(h) == 4: src.emit('push-buffer', Gst.Buffer.new_wrapped(i.read(struct.unpack('>I', h)[0])))
        GLib.idle_add(loop.quit)
    threading.Thread(target=feed, daemon=True).start(); loop.run(); p.set_state(Gst.State.NULL); os._exit(0)
if __name__ == '__main__': picture(sys.argv[1], *(int(x) for x in sys.argv[2:6]), *sys.argv[6:7])

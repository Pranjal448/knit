"""Records the screen, with what is heard, into a film. A process of its own: it ends properly when stdin closes. argv: JSON {path, plug, sound, mic, fps, quality}."""
import json, os, sys, threading, time
import gi; gi.require_version('Gst', '1.0'); from gi.repository import GLib, Gst
from .mutter import Remote
def main():
    # Matroska on the disk: whatever happens, what is there so far can be played
    a = json.loads(sys.argv[1]); raw = os.path.splitext(a['path'])[0] + '.recording.mkv'; Gst.init(None); loop = GLib.MainLoop(); r = Remote(); fps = int(a.get('fps') or 30); q = {'small': 30, 'normal': 24, 'sharp': 18}.get(a.get('quality'), 24); state = {'pl': None, 'end': False}; whole = threading.Event()
    def ready(node):
        sound = [f'pulsesrc device={d} slave-method=re-timestamp do-timestamp=true provide-clock=false ! queue max-size-time=3000000000 max-size-buffers=0 max-size-bytes=0 ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=2 ! mix.' for d, on in (('@DEFAULT_MONITOR@', a.get('sound', True)), ('@DEFAULT_SOURCE@', a.get('mic'))) if on]
        p = f'matroskamux name=mux ! filesink name=out pipewiresrc path={node} do-timestamp=true keepalive-time=200 always-copy=true ! queue max-size-buffers=4 leaky=downstream ! videorate ! video/x-raw,framerate={fps}/1 ! videoconvert n-threads=3 ! video/x-raw,format=I420 ! x264enc speed-preset=superfast pass=quant quantizer={q} key-int-max={fps * 4} bframes=0 threads=4 ! h264parse ! queue name=end0 max-size-time=0 max-size-buffers=0 max-size-bytes=30000000 ! mux. ' + (f'audiomixer name=mix ! audioconvert ! avenc_aac bitrate=160000 ! aacparse ! queue name=end1 max-size-time=0 max-size-buffers=0 max-size-bytes=30000000 ! mux. ' + ' '.join(sound) if sound else '')
        state['pl'] = pl = Gst.parse_launch(p); pl.get_by_name('out').set_property('location', raw); b = pl.get_bus(); b.add_signal_watch(); b.connect('message::eos', lambda *_: (whole.set(), loop.quit())); b.connect('message::error', lambda b, m: (print('film:', m.parse_error()[0].message, file=sys.stderr), loop.quit())); pl.set_state(Gst.State.PLAYING); print('on', flush=True)
    r.picture(False, ready, 1, a.get('plug') or plug(r)); r.start()
    def last(n):
        """Ends one line just before it is written. Telling the sources can lock up for ever (they hold a lock while they wait for the next picture), and the mixer can go on with silence."""
        if q := state['pl'].get_by_name(n): pad = q.get_static_pad('sink'); pad.get_peer().add_probe(Gst.PadProbeType.BUFFER, lambda *_: Gst.PadProbeReturn.DROP); pad.send_event(Gst.Event.new_eos())
    def stop(*_):
        if state['end']: return False
        state['end'] = True; GLib.timeout_add(8000, loop.quit); t = threading.Timer(12, finish); t.daemon = True; t.start()  # even if everything here hangs
        if state['pl']: [threading.Thread(target=last, args=(n,), daemon=True).start() for n in ('end0', 'end1')]  # each by itself: one may wait for the other
        else: loop.quit()
        return False
    once = threading.Lock()
    def finish():
        if not once.acquire(blocking=False): time.sleep(3600)
        code = 0
        try:
            if os.path.exists(raw) and os.path.getsize(raw) < 3000: os.remove(raw)  # stopped before the first picture
            elif os.path.exists(raw):
                if a['path'].endswith('.mkv') or not into_mp4(raw, a['path'], a.get('sound', True) or a.get('mic')): os.replace(raw, os.path.splitext(a['path'])[0] + '.mkv')
                else: os.remove(raw)
        except OSError as e: print('film:', e, file=sys.stderr); code = 1
        os._exit(code)
    GLib.io_add_watch(GLib.IOChannel.unix_new(0), 0, GLib.IOCondition.IN | GLib.IOCondition.HUP, lambda *_: stop()); GLib.timeout_add(500, lambda: (r.over and stop(), not r.over)[1]); loop.run()
    if whole.is_set(): finish()  # everything is on the disk: no tidying up that could hang
    t = threading.Timer(4, finish); t.daemon = True; t.start()
    if state['pl']: state['pl'].set_state(Gst.State.NULL)
    r.stop(); finish()
def into_mp4(raw, path, sound):
    """The same pictures and sound in an MP4, nothing is computed anew. Written beside the film, not in /tmp, which is memory."""
    part = path + '.part'; pl = None
    try:
        room = 'queue max-size-time=0 max-size-buffers=0 max-size-bytes=40000000'; pl = Gst.parse_launch(f'filesrc name=a ! matroskademux name=d mp4mux name=m ! filesink name=o {room} name=video ! h264parse ! m. ' + (f'{room} name=audio ! aacparse ! m.' if sound else '')); pl.get_by_name('a').set_property('location', raw); pl.get_by_name('o').set_property('location', part)
        def more(d, pad): q = pl.get_by_name(pad.get_name().split('_')[0]); q and pad.link(q.get_static_pad('sink'))
        pl.get_by_name('d').connect('pad-added', more); pl.set_state(Gst.State.PLAYING); m = pl.get_bus().timed_pop_filtered(1800 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR); good = m and m.type == Gst.MessageType.EOS; pl.set_state(Gst.State.NULL)
        if good: os.replace(part, path); return True
        print('film:', m and m.parse_error(), file=sys.stderr)
    except (GLib.Error, OSError) as e: print('film:', e, file=sys.stderr)
    if os.path.exists(part): os.remove(part)
    return False
def plug(r): from . import desk; l = desk.state(r.b)[1]; return next((x['plug'] for x in l if x['first']), l[0]['plug'])
if __name__ == '__main__': main()

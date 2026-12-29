import os, signal, sys
def serve(main):
    """Ends at once when it is told to, even while a question on the screen waits for its answer."""
    n = 0
    try: n = main() or 0
    except SystemExit: pass
    finally: sys.stdout.flush(); sys.stderr.flush(); os._exit(n)
def main():
    a = sys.argv[1:]
    if a[:1] == ['service']: n = 0; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0)); from .hub import main; n = serve(main)
    if a[:1] in (['cut'], ['space'], ['state'], ['profile']):
        from .link import once
        if a[0] == 'state': import json; print(json.dumps(once(None), indent=1, ensure_ascii=False)); return 0
        ok, say = once({'t': 'cut'}) if a[0] == 'cut' else once({'t': 'do', 'to': 'laptop', 'act': 'space' if a[0] == 'space' else 'profile', 'v': ' '.join(a[1:])}); print(say); return 0 if ok else 1
    if a[:1] in (['-h'], ['--help']): print('knit                 the window\nknit send FILE…      choose a device for these files\nknit space NAME      start a workspace, for example: knit space research\nknit join            make this computer a member of another one\'s Knit\nknit cut             stop everything that is shown or steered, and pause sharing\nknit state           what is connected, as JSON\nknit service         the part in the background'); return 0
    if a[:1] == ['watch'] and len(a) > 1: from .see import watch; return watch(*a[1:4])
    if a[:1] == ['join']: from .join import main as join; return join(a[1:])
    if a[:1] == ['reply'] and len(a) > 1: os.environ['KNIT_REPLY'] = a[1]; from .window import App; return App().run([sys.argv[0], 'knit-reply:' + a[1]])
    from .window import App; return App().run([sys.argv[0], *([os.path.abspath(x) for x in a[1:]] if a[:1] == ['send'] else [])])
sys.exit(main())

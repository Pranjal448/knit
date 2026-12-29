"""The camera without the one-time set-up: a PipeWire camera that programs find by themselves."""
from lender import *; from fake import local, until; import subprocess
async def main():
    w = await local(); w.put({'t': 'invite'}); q = await until(w, lambda m: m.get('t') == 'invite'); l = await Page_cam(w, q)
async def Page_cam(w, q):
    # a real H.264 stream from this laptop's own test camera, handed back as if it were a phone's
    from knit import ports; f = await ports.Film(os.environ['KNIT_FAKE_CAMERA']).begin(); s = ports.Seen({'size': f.head['size'], 'turn': 90}, 'Back camera (My phone)'); end = time.monotonic() + 3
    async def feed():
        while (x := await f.get()): s.give(x[1])
    t = asyncio.ensure_future(feed()); await asyncio.sleep(1.5); n = [p for x in json.loads(subprocess.run(['pw-dump'], capture_output=True, text=True).stdout) if (p := (x.get('info') or {}).get('props') or {}).get('media.class') == 'Video/Source']; print('camera nodes:', [(p['node.description'], p.get('media.role')) for p in n])
    if n:
        r = await asyncio.to_thread(subprocess.run, ['timeout', '6', 'gst-launch-1.0', '-q', 'pipewiresrc', f'target-object={n[0]["object.serial"]}', 'num-buffers=30', '!', 'videoconvert', '!', 'video/x-raw,format=I420', '!', 'filesink', 'location=/dev/stdout'], capture_output=True); print('bytes read by a program:', len(r.stdout), r.stderr.decode()[-300:], 'ok' if len(r.stdout) > 480 * 640 * 1.5 * 20 else 'FAIL')
    t.cancel(); f.close(); s.close()
asyncio.run(main())

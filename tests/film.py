"""Records the hidden screen and listens whether the tone is in the film, at the right time."""
import json, os, subprocess, sys, time, numpy as np; d = '/run/media/pranjal/hdd/claude-night/knit/filmt'; from subprocess import run
for k in range(9):
    run(['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', '0']); run(['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '0.8']); f = f'{d}/s.mkv'; [os.remove(f'{d}/{x}') for x in os.listdir(d)]
    p = subprocess.Popen([sys.executable, '-m', 'knit.film', json.dumps({'path': f, 'fps': 30, 'mic': k % 2 == 1})], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, 'PYTHONPATH': os.path.expanduser('~/knit/linux')}); p.stdout.readline(); t0 = time.time(); time.sleep(1.5); at = []
    for _ in range(2): at.append(round(time.time() - t0, 2)); run(['pw-play', '--volume', '1.0', '/tmp/tone.wav']); time.sleep(1)
    p.stdin.close(); p.wait(20); x = np.abs(np.frombuffer(run(['ffmpeg', '-v', 'error', '-i', f, '-f', 's16le', '-ac', '1', '-ar', '48000', '-'], capture_output=True).stdout, np.int16).astype(int)) > 25; e = [0]; 
    i = np.flatnonzero(x) / 48000; on = [float(v) for n, v in enumerate(i) if n == 0 or v - i[n - 1] > .5]; print('played', at, 'heard', [round(v, 2) for v in on], 'length', len(x) / 48000)

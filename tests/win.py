import os, subprocess, sys, time; S = os.environ['S']; O = '/run/media/pranjal/hdd/claude-night/knit/shots/'
p = subprocess.Popen([sys.executable, '-m', 'knit', *sys.argv[1:]], env={**os.environ, 'KNIT_APP': '.Test'}); time.sleep(float(os.environ.get('W', 4))); subprocess.run([S, 'shot', O + 'w1.png'], capture_output=True); p.terminate(); p.wait(5)

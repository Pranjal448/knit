"""sheet.py COLUMNS WIDTH name...  puts pictures of the tests on one sheet"""
import sys; from PIL import Image
c, w = int(sys.argv[1]), int(sys.argv[2]); d = '/run/media/pranjal/hdd/claude-night/knit/shots/'; l = [Image.open(d + n + '.png').convert('RGB') for n in sys.argv[3:]]; l = [x.resize((w, int(w * x.height / x.width))) for x in l]; h = max(x.height for x in l) + 8; o = Image.new('RGB', (c * (w + 8), h * -(-len(l) // c)), 'white')
for i, x in enumerate(l): o.paste(x, ((w + 8) * (i % c), h * (i // c)))
o.save(d + 'sheet.png')

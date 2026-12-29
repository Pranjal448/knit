import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'linux')); from knit import qr; from PIL import Image
d = sys.argv[1]; os.makedirs(d, exist_ok=True)
for i, n in enumerate((14, 26, 42, 62, 84, 106, 122, 152, 180, 213, 251, 287, 331, 362, 412, 450)):
    t = ('ä=' + 'knit://pair?a=192.168.0.139&f=' * 30).encode()[:n].decode(); q = qr.make(t); s = len(q); im = Image.new('L', ((s + 8) * 6,) * 2, 255); assert s == 21 + 4 * i, (s, i)
    for r in range(s):
        for c in range(s):
            if q[r][c]: im.paste(0, ((c + 4) * 6, (r + 4) * 6, (c + 5) * 6, (r + 5) * 6))
    im.save(f'{d}/{i + 1}.png'); open(f'{d}/{i + 1}.txt', 'w').write(t)

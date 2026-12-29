"""A photo of a page becomes a straight page: finds the corners, pulls it flat, cleans the paper."""
import subprocess, os, tempfile
import numpy as np
from PIL import Image, ImageFilter, ImageOps
def corners(im):
    """The four corners of the paper as parts of width and height, clockwise from the upper left; the whole picture if no sheet stands out."""
    whole = [(0, 0), (1, 0), (1, 1), (0, 1)]; s = im.convert('L'); s.thumbnail((220, 220)); a = np.asarray(s.filter(ImageFilter.GaussianBlur(2)), dtype=np.float32); h, w = a.shape; hist = np.bincount(a.astype(np.uint8).ravel(), minlength=256).astype(float); n = np.cumsum(hist); m = np.cumsum(hist * np.arange(256)); f = n[-1] - n
    with np.errstate(divide='ignore', invalid='ignore'): t = int(np.nanargmax(np.where((n > 0) & (f > 0), n * f * (m / n - (m[-1] - m) / f) ** 2, 0)))
    mask = a > t; seen = np.zeros_like(mask); best = []
    for y0 in range(h // 8, h, max(1, h // 8)):
        for x0 in range(w // 8, w, max(1, w // 8)):
            if not mask[y0, x0] or seen[y0, x0]: continue
            seen[y0, x0] = True; todo = [(y0, x0)]; got = []
            while todo:
                y, x = todo.pop(); got.append((y, x))
                for p, q in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= p < h and 0 <= q < w and mask[p, q] and not seen[p, q]: seen[p, q] = True; todo.append((p, q))
            best = max(best, got, key=len)
    if len(best) < .12 * w * h: return whole
    p = np.array(best, dtype=float); y, x = p[:, 0], p[:, 1]; c = [p[np.argmin(x + y)], p[np.argmax(x - y)], p[np.argmax(x + y)], p[np.argmin(x - y)]]; q = [(b, a) for a, b in c]; area = abs(sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))) / 2
    e = [np.hypot(q[i][0] - q[(i + 1) % 4][0], q[i][1] - q[(i + 1) % 4][1]) + 1 for i in range(4)]
    if min(e[0] / e[2], e[2] / e[0], e[1] / e[3], e[3] / e[1]) < .55: return whole   # no sheet has such a shape
    if area < .1 * w * h or not .8 < len(best) / max(area, 1) < 1.25: return whole
    return [(min(1, max(0, a / (w - 1))), min(1, max(0, b / (h - 1)))) for a, b in q]
def flat(im, c):
    """The page between the corners, as a rectangle."""
    W, H = im.size; p = [(x * (W - 1), y * (H - 1)) for x, y in c]; d = lambda a, b: float(np.hypot(a[0] - b[0], a[1] - b[1])); w, h = int(max(d(p[0], p[1]), d(p[3], p[2]))), int(max(d(p[0], p[3]), d(p[1], p[2])))
    if min(w, h) < 20 or c == [(0, 0), (1, 0), (1, 1), (0, 1)]: return im
    A, B = [], []
    for (x, y), (u, v) in zip([(0, 0), (w, 0), (w, h), (0, h)], p): A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; B += [u, v]
    try: k = np.linalg.solve(np.array(A, float), np.array(B, float))
    except np.linalg.LinAlgError: return im
    return im.transform((w, h), Image.Transform.PERSPECTIVE, k.tolist(), Image.Resampling.BICUBIC)
def clean(im, how):
    """photo: as it is; colour: white paper, colours stay; grey; black."""
    if how == 'photo': return im
    s = im.convert('RGB') if how == 'colour' else im.convert('L'); z = max(1, max(s.size) // 500); small = s.resize((max(1, s.width // z), max(1, s.height // z)), Image.Resampling.BOX).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)); a = np.asarray(s, np.float32); b = np.asarray(small.resize(s.size, Image.Resampling.BILINEAR), np.float32); r = np.clip(a / np.maximum(b, 24), 0, 1)
    if how == 'black': return Image.fromarray(np.where(r > .72, 255, 0).astype(np.uint8)).convert('1', dither=Image.Dither.NONE)
    return Image.fromarray((np.clip((r - .12) / .8, 0, 1) * 255).astype(np.uint8))
def make(p, small=0):
    """One page as it will be in the PDF; p: {path, corners, turn, look}."""
    im = ImageOps.exif_transpose(Image.open(p['path'])).convert('RGB'); small and im.thumbnail((small, small)); return clean(flat(im, p['corners']).rotate(-p.get('turn', 0), expand=True), p.get('look', 'colour'))
def pdf(pages, path, words=False):
    """All pages in one PDF; with words, its text can be searched and copied. Says whether the words are in."""
    l = [make(p) for p in pages]; l = [x if x.mode in ('1', 'L') else x.convert('RGB') for x in l]; dpi = [max(72, round(max(x.size) / 11.69)) for x in l]; tmp = path + '.part.pdf'; l[0].save(tmp, 'PDF', save_all=True, append_images=l[1:], resolution=dpi[0], **({} if any(x.mode == '1' for x in l) else {'quality': 85})); ok = False
    if words:
        with tempfile.TemporaryDirectory(prefix='knit-') as t:
            q = os.path.join(t, 'o.pdf')
            try: ok = subprocess.run(['ocrmypdf', '--quiet', '--output-type', 'pdf', '--optimize', '0', '--skip-text', '-l', 'eng', tmp, q], capture_output=True, timeout=60 + 40 * len(l)).returncode == 0 and os.path.getsize(q) > 0
            except (OSError, subprocess.TimeoutExpired): ok = False
            if ok: open(tmp, 'wb').write(open(q, 'rb').read())
    os.replace(tmp, path); return ok

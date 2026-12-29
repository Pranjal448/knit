"""Turns what a real keyboard and mouse do into what a phone understands: an arrow with a place, letters, and names of keys."""
import asyncio
from .hands import CHARS
MODS = {42: 'shift', 54: 'shift', 29: 'ctrl', 97: 'ctrl', 56: 'alt', 100: 'alt', 125: 'super', 126: 'super'}
KEYS = {14: 0xff08, 111: 0xffff, 28: 0xff0d, 96: 0xff0d, 15: 0xff09, 105: 0xff51, 103: 0xff52, 106: 0xff53, 108: 0xff54, 102: 0xff50, 107: 0xff57, 1: 0xff1b}
MEDIA = {113: ('volume', '0'), 114: ('volume', 'down'), 115: ('volume', 'up'), 163: ('media', 'next'), 164: ('media', 'play'), 165: ('media', 'previous')}
CODES = {v: c for c, v in CHARS.items() if c.isprintable()}
class Touchy:
    def __init__(self, d, paste): self.d, self.paste = d, paste; self.w, self.h = float(d.state.get('w') or 400), float(d.state.get('h') or 800); self.x, self.y = self.w / 2, self.h / 2; self.mods = set(); self.caps = False
    def put(self, *v): self.d.line.put({'t': 'mouse', 'v': list(v)})
    def order(self, o):
        k = o[0]
        if k == 'm': w, h = float(self.d.state.get('w') or self.w), float(self.d.state.get('h') or self.h); self.x, self.y = self.x * w / self.w, self.y * h / self.h; self.w, self.h = w, h; self.x, self.y = max(0, min(w, self.x + float(o[1]))), max(0, min(h, self.y + float(o[2]))); self.put('p', self.x / w, self.y / h)
        elif k in ('b', 's'): self.put(*o)
        elif k == 'c':
            n, down = int(o[1]), bool(o[2])
            if n in MODS: (self.mods.add if down else self.mods.discard)(MODS[n]); return
            if not down: return
            if n == 58: self.caps = not self.caps
            elif n in MEDIA: a, v = MEDIA[n]; self.d.line.put({'t': 'do', 'act': a, 'v': v, 'n': 0, 'who': 'A keyboard'})
            elif 'ctrl' in self.mods: n == 47 and asyncio.ensure_future(self.paste(self.put))
            elif 'super' in self.mods or 'alt' in self.mods: n in (35, 14, 19, 15, 105) and self.put('g', {35: 'home', 14: 'back', 105: 'back', 19: 'recents', 15: 'recents'}[n])
            elif n in KEYS: self.put('k', KEYS[n], 1)
            elif n in PAD: self.put('x', PAD[n])
            else:
                c = CODES.get((n, 'shift' in self.mods))
                if c: self.put('x', c.swapcase() if self.caps and c.isalpha() else c)
PAD = {71: '7', 72: '8', 73: '9', 74: '-', 75: '4', 76: '5', 77: '6', 78: '+', 79: '1', 80: '2', 81: '3', 82: '0', 83: '.', 55: '*', 98: '/'}

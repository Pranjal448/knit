"""Makes QR codes (bytes, error correction M, up to 450 letters)."""
TABLE = {1: (10, 1, 16, 0), 2: (16, 1, 28, 0), 3: (26, 1, 44, 0), 4: (18, 2, 32, 0), 5: (24, 2, 43, 0), 6: (16, 4, 27, 0), 7: (18, 4, 31, 0), 8: (22, 2, 38, 2), 9: (22, 3, 36, 2), 10: (26, 4, 43, 1), 11: (30, 1, 50, 4), 12: (22, 6, 36, 2), 13: (22, 8, 37, 1), 14: (24, 4, 40, 5), 15: (24, 5, 41, 5), 16: (28, 7, 45, 3)}
MARKS = {1: (), 2: (6, 18), 3: (6, 22), 4: (6, 26), 5: (6, 30), 6: (6, 34), 7: (6, 22, 38), 8: (6, 24, 42), 9: (6, 26, 46), 10: (6, 28, 50), 11: (6, 30, 54), 12: (6, 32, 58), 13: (6, 34, 62), 14: (6, 26, 46, 66), 15: (6, 26, 48, 70), 16: (6, 26, 50, 74)}
EXP = [1]
for _ in range(254): x = EXP[-1] << 1; EXP.append(x ^ 0x11d if x > 255 else x)
LOG = {x: i for i, x in enumerate(EXP)}
def mul(a, b): return EXP[(LOG[a] + LOG[b]) % 255] if a and b else 0
def check(data, n):
    g = [1]
    for i in range(n): g = [(g[j] if j < len(g) else 0) ^ mul(g[j - 1] if j else 0, EXP[i]) for j in range(len(g) + 1)]
    r = list(data) + [0] * n
    for i in range(len(data)):
        k = r[i]
        for j in range(1, n + 1): r[i + j] ^= mul(g[j], k)
    return r[-n:]
def bch(v, poly, n):
    r = v << n
    while r.bit_length() > n: r ^= poly << (r.bit_length() - n - 1)
    return v << n | r
MASKS = [lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2, lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2]
def make(text):
    """Rows of True (black) and False."""
    d = text.encode(); v = next(v for v, (e, a, n, b) in TABLE.items() if a * n + b * (n + 1) >= len(d) + (3 if v > 9 else 2)); e, a, n, b = TABLE[v]; room = a * n + b * (n + 1); bits = '0100' + format(len(d), '016b' if v > 9 else '08b') + ''.join(format(x, '08b') for x in d); bits += '0' * min(4, room * 8 - len(bits)); bits += '0' * (-len(bits) % 8); w = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]; w += [(236, 17)[i % 2] for i in range(room - len(w))]
    blocks, at = [], 0
    for k in range(a + b): m = n + (k >= a); blocks.append(w[at:at + m]); at += m
    ec = [check(x, e) for x in blocks]; out = [x[i] for i in range(n + 1) for x in blocks if i < len(x)] + [x[i] for i in range(e) for x in ec]; stream = ''.join(format(x, '08b') for x in out) + '0' * 7; s = 17 + 4 * v; q = [[None] * s for _ in range(s)]
    for r0, c0 in ((0, 0), (0, s - 7), (s - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= r0 + r < s and 0 <= c0 + c < s: q[r0 + r][c0 + c] = 0 <= r < 7 and 0 <= c < 7 and max(abs(r - 3), abs(c - 3)) != 2
    for i in range(8, s - 8): q[6][i] = q[i][6] = i % 2 == 0
    for r in MARKS[v]:
        for c in MARKS[v]:
            if q[r][c] is None or 6 in (r, c) and q[r][c] is not None and not (r < 9 and c < 9 or r < 9 and c > s - 10 or r > s - 10 and c < 9):
                for y in range(-2, 3):
                    for x in range(-2, 3): q[r + y][c + x] = max(abs(x), abs(y)) != 1
    q[s - 8][8] = True; keep = [[(r, c) for c in range(s) if q[r][c] is None and (r == 8 and (c < 9 or c >= s - 8) or c == 8 and (r < 9 or r >= s - 8) or v > 6 and (r < 6 and s - 11 <= c < s - 8 or c < 6 and s - 11 <= r < s - 8))] for r in range(s)]
    for row in keep:
        for r, c in row: q[r][c] = False
    free = [[x is None for x in row] for row in q]; i, up, c = 0, True, s - 1
    while c > 0:
        if c == 6: c -= 1
        for r in (range(s - 1, -1, -1) if up else range(s)):
            for x in (c, c - 1):
                if free[r][x]: q[r][x] = stream[i] == '1'; i += 1
        up = not up; c -= 2
    best = None
    for m, f in enumerate(MASKS):
        z = [[x ^ (free[r][c] and f(r, c) == 0) for c, x in enumerate(row)] for r, row in enumerate(q)]; k = bch(m, 0x537, 10) ^ 0x5412   # M is 00
        for i in range(15):
            t = bool(k >> i & 1); y, x = ((i, 8) if i < 6 else (i + 1, 8) if i < 8 else (s - 15 + i, 8)); z[y][x] = t; y, x = ((8, s - 1 - i) if i < 8 else (8, 7) if i == 8 else (8, 14 - i)); z[y][x] = t
        if v > 6:
            k = bch(v, 0x1f25, 12)
            for i in range(18): t = bool(k >> i & 1); z[i // 3][s - 11 + i % 3] = t; z[s - 11 + i % 3][i // 3] = t
        p = 0
        for l in (z, list(zip(*z))):
            for row in l:
                run = 1; t = ''.join('01'[x] for x in row); p += 40 * (t.count('10111010000') + t.count('00001011101'))
                for a1, b1 in zip(row, row[1:]):
                    if a1 == b1: run += 1; p += 3 if run == 5 else 1 if run > 5 else 0
                    else: run = 1
        p += sum(3 for r in range(s - 1) for c in range(s - 1) if z[r][c] == z[r][c + 1] == z[r + 1][c] == z[r + 1][c + 1]); p += abs(sum(map(sum, z)) * 20 // (s * s) - 10) * 10
        if best is None or p < best[0]: best = p, z
    return best[1]

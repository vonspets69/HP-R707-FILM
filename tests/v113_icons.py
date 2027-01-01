"""Small 2-colour row icons, plus the HP tab chrome with a film symbol."""

import struct
from itertools import groupby

E = 0x08000000 - 0x2984


def raster(n, x, y):
    a, b = abs(x), abs(y)
    r = x * x + y * y
    if n == 0:
        return (a <= 1 and -10 <= y <= 0) or (60 <= r <= 110 and (a > 3 or y >= 0))
    if n == 1:
        return (
            a <= 12
            and b <= 9
            and (b in (6, 9) or a in (11, 12) or b > 6 and x % 5 < 2 or b < 6 and a < 2)
        )
    if n == 2:
        return (
            -12 <= x <= 6
            and -9 <= y <= 4
            and (x in (-12, -11, 5, 6) or y in (-9, -8, 3, 4))
            or -7 <= x <= 11
            and -4 <= y <= 9
            and (x in (-7, -6, 10, 11) or y in (-4, -3, 8, 9))
        )
    if n == 3:
        return (
            -11 <= x <= 11
            and (x + 11) % 6 < 4
            and -8 + 4 * (3 - (x + 11) // 6) <= y <= 8
        )
    if n == 4:
        return 15 <= r <= 35 or (59 < r < 125 and min(a, b, abs(a - b)) <= 1)
    if n == 5:
        return a <= 11 and b <= 8 and (x + (y // 4 % 2) * 2) % 5 < 2 and y % 4 < 2
    if n == 6:
        return 64 <= r <= 102 or r <= 5
    if n == 7:
        return (
            a <= 10
            and b <= 8
            and (a >= 9 or b >= 7 or y == -3 or (x % 5 < 2 and y in (0, 1, 4, 5)))
        )
    if n == 8:
        return a <= 12 and b <= 8 and (a > 10 or b > 6 or r <= 16)
    if n == 9:
        return (
            a <= 10
            and b <= 9
            and (a > 8 or a > 4 and b > 7 or (a < 5 and b < 5 and (a <= 1 or b <= 1)))
        )
    if n == 10:
        return (
            a < 11
            and b < 10
            and (a >= 9 or b >= 8 or y < 0 and a <= 5 or y > 3 and a <= 6)
        )
    if n == 11:
        return (
            a < 10
            and b < 10
            and (a >= 8 or b >= 8 or b <= 5 and -5 <= x <= 5 and x >= b * 2 - 5)
        )
    if n == 12:
        return (
            b < 9
            and -11 <= x <= 10
            and ((x < 0 and x >= b - 10) or (x >= 0 and x >= b + 1))
        )
    return (a <= 10 and b <= 1) or (b <= 7 and 8 - b <= x <= 11 - b)


def film_frame(x, y):
    """24x18: one open frame, five pairs of square perforations."""
    assert 0 <= x < 24 and 0 <= y < 18
    if 4 <= y < 14:
        return x < 3 or x >= 21
    return not (y in (1, 2, 15, 16) and 3 <= x < 21 and (x - 3) % 4 < 2)


def encode(rows):
    out = bytearray()
    for row in rows:
        for value, g in groupby(row):
            out.extend((len(list(g)) - 1, value))
    return out + bytes(-len(out) % 4)


def install(fw, sym, ranges):
    def take(size):
        for slot in reversed(ranges):
            if slot[0] + size <= slot[1]:
                p = slot[0]
                slot[0] += size
                return p
        raise AssertionError("No room for icon")

    def allocate(rows):
        data = encode(rows)
        p = take(16 + len(data))
        struct.pack_into(
            "<4HII", fw, p, 0x811, len(rows[0]), len(rows), 0, 255, E + p + 16
        )
        fw[p + 16 : p + 16 + len(data)] = data
        return E + p

    # Preserve the tab edges, selected/idle variants and dimensions.
    pointers = []
    for addr in [0x815E314, 0x815E324, 0x815E334, 0x815E304, 0x815E344]:
        tag, w, h, _, _, src = struct.unpack_from("<4HII", fw, addr - E)
        assert tag == 0x811
        p = src - E
        pixels = []
        while len(pixels) < w * h:
            t = fw[p]
            p += 1
            n = (t & 127) + 1
            if t & 128:
                pixels.extend(fw[p : p + n])
                p += n
            else:
                pixels.extend([fw[p]] * n)
                p += 1
        assert len(pixels) == w * h
        rows = [pixels[y * w : y * w + w] for y in range(h)]
        if addr == 0x815E344:
            # A separate up-arrow. It never contained the Share glyph.
            pointers.append(addr)
            continue
        top = 3 if h == 23 else 5
        left = w // 2 - 12
        for y in range(18):
            row = rows[top + y]
            background = row[left - 1]
            assert background in (78, 167, 173)
            for x in range(24):
                row[left + x] = 140 if film_frame(x, y) else background
        if addr==0x815E304:
            # One original resource has enough room for the film frame.
            data=encode(rows)
            assert src-E==0xabe08 and len(data)<=p-(src-E)
            assert fw.count(struct.pack("<I",src))==1
            fw[src-E:src-E+len(data)]=data
            pointers.append(addr)
        else:
            pointers.append(allocate(rows))
    indices = list(range(1, 12)) + [10, 11, 12, 0, 13]
    # Reuse the film-frame glyph for settings to free space for the OSD.
    def glyph(i):
        return allocate([[140 if raster(i,x,y) else 255 for x in range(-18,18)] for y in range(-13,13)])
    icon=allocate([[140 if (abs(x)==10 and abs(y)<=7) or (abs(y)==7 and abs(x)<=10) or (abs(y)==5 and x in (-7,-3,1,5)) else 255 for x in range(-18,18)] for y in range(-13,13)])
    pointers.append(icon)
    pos = sym["v9_glyphs"] - E
    assert len(pointers) == 6 and not any(fw[pos : pos + 24])
    struct.pack_into("<6I", fw, pos, *pointers)
    print("UI glyph space remaining:", [q - p for p, q in ranges])

"""Original 36 x 26 Capture glyph. One '.' or '#' per LCD pixel."""

import struct
from itertools import groupby

from build_v8 import PAD, TABLE, B
from check_packed import icon

ROLL = [
    "....................................",
    "....................................",
    "....................................",
    ".........########...................",
    ".........########...................",
    "...####################.............",
    "...####################.............",
    ".....################...............",
    ".....############################...",
    ".....##################...##...##...",
    ".....##################...##...##...",
    ".....############################...",
    ".....###..........###############...",
    ".....###..........###############...",
    ".....###..........###############...",
    ".....###..........###############...",
    ".....############################...",
    ".....##################...##...##...",
    ".....##################...##...##...",
    ".....############################...",
    ".....################...............",
    "...####################.............",
    "...####################.............",
    "....................................",
    "....................................",
    "....................................",
]

# Color's four palette pairs, ordered by HP row fields +8, +12, +16, +20.
PAIRS = ((147, 140), (141, 140), (147, 150), (141, 144))


def encode(bg, fg):
    assert len(ROLL) == 26 and all(len(row) == 36 for row in ROLL)
    colors = {".": bg, "#": fg}
    blob = bytearray()
    for row in ROLL:
        for pixel, group in groupby(row):
            blob.extend((len(list(group)) - 1, colors[pixel]))
    blob.extend(bytes(-len(blob) % 4))
    assert icon(blob) == bytes(colors[p] for row in ROLL for p in row)
    return blob


def install(code, sym, start, data, v8):
    """Populate only the FILM_ICON slots and the two Off label references."""
    base = B + start
    label = sym["vignette_off"]
    off = "Vignette Off\0".encode("utf-16le")
    assert label + len(off) <= sym["film_icons"]
    code[label : label + len(off)] = off
    for p in (PAD + v8["options"] + 11 * 4, TABLE + 20 * 4):
        old = struct.unpack_from("<I", data, p)[0] - B
        assert data[old : old + 22] == "Vignette 0\0".encode("utf-16le")
        struct.pack_into("<I", data, p, base + label)
    assert sym["film_header"] + 64 <= len(code)
    for i, pair in enumerate(PAIRS):
        desc = sym["film_header"] + i * 16
        struct.pack_into("<I", code, sym["film_icons"] + i * 4, base + desc)
        struct.pack_into("<4HII", code, desc, 0x811, 36, 26, 0, 255, base + len(code))
        code.extend(encode(*pair))
    assert start + len(code) <= PAD, "Film roll exceeds the overlay"

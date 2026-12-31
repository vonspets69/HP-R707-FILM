"""Render an offline Analog tab concept through the existing R707 UI in Unicorn."""

import sys
from pathlib import Path

from probe_af_ae import machine, put, start
from probe_analog_display import (
    ALPHA,
    BASE,
    DEV,
    OSD,
    PAL,
    REGIONS,
    ROWS,
    UI,
    WIN,
    call,
    initialize,
    method,
    words,
)
from probe_analog_io import ok, simulate
from probe_analog_menu import LABELS


def render(fw):
    u = machine(fw)
    pool = iter(
        [
            (0xB8, OSD),
            (384 * 262 + 32, BASE),
            (1024, PAL),
            (384 * 262 + 32, ALPHA - 32),
            (0x804, DEV),
            (384, REGIONS),
            (262 * 4, ROWS),
        ]
    )

    def alloc(size, *_):
        expected, addr = next(pool)
        assert expected == size, (size, expected)
        return addr

    simulate(
        u,
        {
            0x400C: ok,
            0x2EE50: alloc,
            0xFF34: alloc,
            0x2ED90: alloc,
            0x2F1C: ok,
            0x41A8: ok,
            0x423C: ok,
        },
        lambda: initialize(u),
    )
    put(u, WIN + 0x14, "4h", 0, 0, 357, 239)
    put(u, WIN + 0x22, "H", 0x8001)
    put(u, WIN + 0x38, "I", WIN + 0x14)
    put(u, WIN + 0x3C, "I", 0x8160850)
    tab = 0x20000
    ptrs = 0x21000
    labels = LABELS
    head = 0x23000
    u.mem_write(head, ("FUJIFILM Analog Mode" + chr(0)).encode("utf-16le"))
    put(
        u,
        tab,
        "13I",
        ptrs,
        2,
        0x815E314,
        0x815E324,
        0x815E334,
        0x815E304,
        0x815E344,
        0x41,
        len(labels),
        0,
        0xA7,
        1,
        0,
    )
    # Synthetic tab icon in RAM, using HP's indexed runs.
    from itertools import groupby

    data = bytearray()
    for y in range(25):
        line = [255] * 50
        n = (5, 3, 2, 1, 1, 0)[min(y, 5)]
        line[n : 50 - n] = [176] * (50 - 2 * n)
        if y >= 2:
            line[2 + n : 48 - n] = [173 if y >= 23 else 167] * (46 - 2 * n)
        if 5 <= y <= 20:
            line[14:26] = [140] * 12
            if y in (5, 20):
                line[13:27] = [140] * 14
            if 9 <= y <= 16:
                line[16:24] = [167] * 8
        if y == 4:
            line[17:23] = [140] * 6
        if 7 <= y <= 18:
            line[26:37] = [140] * 11
            if y in (8, 17):
                for x in (27, 30, 33):
                    line[x : x + 2] = [167] * 2
            if 10 <= y <= 15:
                line[26:35] = [167] * 9
        for c, g in groupby(line):
            data.extend([len(list(g)) - 1, c])
    u.mem_write(0x25000, bytes(data))
    put(u, 0x24F00, "4HII", 0x811, 50, 25, 0, 255, 0x25000)
    put(u, tab + 8, "3I", 0x24F00, 0x24F00, 0x24F00)

    def glyph(i):
        # Example icons for the first page of the menu.
        def ink(x, y):
            if i == 0:
                return (abs(x) <= 1 and -10 <= y <= 0) or (
                    60 <= x * x + y * y <= 110 and (abs(x) > 3 or y >= 0)
                )
            if i == 1:
                return (
                    abs(x) <= 12
                    and abs(y) <= 9
                    and (
                        abs(y) in (6, 9)
                        or abs(x) in (11, 12)
                        or (abs(y) > 6 and x % 5 < 2)
                        or (abs(y) < 6 and abs(x) < 2)
                    )
                )
            if i == 2:
                return (
                    -12 <= x <= 6
                    and -9 <= y <= 4
                    and (x in (-12, -11, 5, 6) or y in (-9, -8, 3, 4))
                ) or (
                    -7 <= x <= 11
                    and -4 <= y <= 9
                    and (x in (-7, -6, 10, 11) or y in (-4, -3, 8, 9))
                )
            if i == 3:
                return (
                    -11 <= x <= 11
                    and (x + 11) % 6 < 4
                    and -8 + 4 * (3 - (x + 11) // 6) <= y <= 8
                )
            return 15 <= x * x + y * y <= 35 or (
                59 < x * x + y * y < 125
                and (min(abs(x), abs(y), abs(abs(x) - abs(y))) <= 1)
            )

        data = bytearray()
        for y in range(-13, 13):
            for on, g in groupby(ink(x, y) for x in range(-18, 18)):
                data.extend([len(list(g)) - 1, 140 if on else 255])
        desc = 0x28000 + 512 * i
        assert len(data) <= 496
        u.mem_write(desc + 16, bytes(data))
        put(u, desc, "4HII", 0x811, 36, 26, 0, 255, desc + 16)
        return desc

    for i, label in enumerate(labels):
        text = 0x27000 + 64 * i
        u.mem_write(text, (label + chr(0)).encode("utf-16le"))
        row = 0x22000 + 64 * i
        icon = glyph(i) if i < 5 else 0
        assert (
            start(u, 0x26004C, row, icon, icon, icon, icon, 0, text, 0, 0, 0, 0) == row
        )
        put(u, ptrs + 4 * i, "I", row)

    def lookup(i, *_):
        assert i == 0x41
        return head

    def exercise():
        start(u, 0x22D9E0, DEV, WIN + 12)
        start(u, method(u, 0x14), DEV, WIN)
        call(u, method(u, 0x16C), DEV, 0, 357, 0, 16, 240)
        for i in (0, 1, 3):
            p = 0x815E264 + i * 0x50
            put(u, 0x20400, "7I", 0, i, p + 16, p + 32, p + 48, p, p + 64)
            call(u, 0x26217C, 0x20400, WIN, WIN + 12, 2, 0, 0, 0)
        call(u, 0x26217C, tab, WIN, WIN + 12, 2, 0, 0, 0)
        call(u, method(u, 0x24), DEV)

    simulate(u, {0x282F64: lookup, 0x41A8: ok, 0x423C: ok, 0x2F1C: ok}, exercise)
    import struct
    import zlib

    def rgb(index):
        y, cb, cr = words(u, 0x80592F4 + 3 * index, "3B")
        cb -= 128
        cr -= 128
        return bytes(
            max(0, min(255, round(v)))
            for v in (y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb)
        )

    palette = b"".join(rgb(i) for i in range(256))

    def chunk(name, payload):
        return (
            struct.pack(">I", len(payload))
            + name
            + payload
            + struct.pack(">I", zlib.crc32(name + payload))
        )

    pixels = b"".join(b"\0" + u.mem_read(UI + 358 * y, 358) for y in range(240))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", 358, 240, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", palette)
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    if (
        not __debug__
        or len(sys.argv) != 3
        or Path(sys.argv[2]).suffix.lower() != ".png"
    ):
        raise SystemExit(
            "Usage: python -B tests/preview_analog_menu.py image.fwi new-preview.png"
        )
    png = render(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open("xb") as out:
        out.write(png)

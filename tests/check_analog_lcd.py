"""Offline LCD layout study. HP renders the names, the host renders the digits."""

import re
import sys
from pathlib import Path

from check_analog_roll import Roll
from probe_analog_io import label_test, machine

W, H = 320, 240
TOP = 79
DIGIT_H = H // 2
DIGIT_W = 52
INK = 140
# Standard a..g seven-segment order, bit zero is the top bar.
MASK = (0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F)


def profiles():
    menu = (Path(__file__).resolve().parents[1] / "firmware/menu.c").read_text(
        encoding="utf-8"
    )
    rows = re.findall(r'X\(\w+,\s*"([^"]+)"\)', menu.split("#define FITS_EXIF")[0])
    assert len(rows) == 17 and rows[-1] == "Help..."
    return dict(enumerate(rows[3:16], 3))


def span(buf, x, y, width):
    assert 0 <= x < x + width <= W and 0 <= y < H
    buf[y * W + x : y * W + x + width] = bytes([INK]) * width


def digit(buf, x, value):
    mask = MASK[value]
    for bit, cy in ((0, 5), (6, 60), (3, 115)):
        if mask & (1 << bit):
            for i in range(10):
                if bit == 6:
                    inset = 12 - min(i, 9 - i)
                else:
                    inset = 4 + (i if bit == 0 else 9 - i)
                span(buf, x + inset, TOP + cy - 5 + i, DIGIT_W - 2 * inset)
    for bit, right, lower in (
        (5, False, False),
        (1, True, False),
        (4, False, True),
        (2, True, True),
    ):
        if mask & (1 << bit):
            for i in range(10):
                start = (
                    (62 + i // 2 if mask & 64 else 61)
                    if lower
                    else (3 + i if mask & 1 else 0)
                )
                end = (
                    (117 - i if mask & 8 else 120)
                    if lower
                    else (58 - i // 2 if mask & 64 else 59)
                )
                col = x + (DIGIT_W - 1 - i if right else i)
                assert 0 <= col < W
                for y in range(start, end):
                    buf[(TOP + y) * W + col] = INK


def frame(title, number, total):
    if total not in (12, 24) or not 1 <= number <= total:
        raise ValueError("invalid film frame")
    assert len(title) == W * H and set(title) == {0, INK}
    # Move the 26-line HP label box as-is to the upper band.
    buf = bytearray(W * H)
    buf[26 * W : 52 * W] = title[107 * W : 133 * W]
    assert buf.count(INK) == title.count(INK)
    for center, number_pair in ((79, number), (241, total)):
        left, right = divmod(number_pair, 10)
        # Keep each two-digit group optically centred when a 1 is narrow.
        narrow = DIGIT_W - 10
        x = center - DIGIT_W - 5 + (narrow // 2) * ((right == 1) - (left == 1))
        digit(buf, x, left)
        digit(buf, x + DIGIT_W + 10 - narrow * (right == 1), right)
    for i in range(104):
        span(buf, 170 - 28 * i // 103, TOP + 8 + i, 8)
    return bytes(buf)


def ready_screen(roll, names, labels):
    """Normal shooting view. Leave warnings, SAVING and END OF ROLL to the UI."""
    if not roll.valid() or not roll.active or roll.pending or roll.done >= roll.length:
        raise ValueError("roll is not ready")
    name = names[roll.recipe & 0xFF]
    return frame(labels[name], roll.done + 1, roll.length)


def check(fw):
    names = profiles()
    labels = label_test(machine(fw), tuple(names.values()))
    assert set(labels) == set(names.values())
    widths = {}
    counters = set()
    for profile, name in names.items():
        title = labels[name]
        xs = [j % W for j, v in enumerate(title) if v]
        assert min(xs) >= 8 and max(xs) < W - 8
        widths[name] = max(xs) - min(xs) + 1
        for total in (12, 24):
            for number in range(1, total + 1):
                roll = Roll(1, 1, profile | 0x010100, total, done=number - 1)
                pixels = ready_screen(roll, names, labels)
                assert pixels[26 * W : 52 * W] == title[107 * W : 133 * W]
                assert not any(pixels[52 * W : TOP * W] + pixels[(TOP + DIGIT_H) * W :])
                counter = pixels[TOP * W : (TOP + DIGIT_H) * W]
                assert INK in counter[:W] and INK in counter[-W:]
                counters.add(counter)
    assert len(counters) == 36 and len(set(labels.values())) == 13
    longest = max(widths, key=widths.get)
    print(f"13 profiles x 36 counters. Widest: {longest} ({widths[longest]} px)")
    return labels


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/check_analog_lcd.py path/to/image.fwi")
    check(Path(sys.argv[1]).read_bytes())

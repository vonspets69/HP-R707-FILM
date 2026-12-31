"""Report inbound A32 references to research candidates. Never certifies free space."""

import hashlib
import struct
import sys
from pathlib import Path

from probe_af_ae import IMAGES, E

RANGES = [
    ("DPOF writer", 0x292488, 0x29262C),
    ("DPOF reader", 0x293CF4, 0x293E84),
    ("Direct Print", 0x2A8600, 0x2A9290),
    ("Share intent writer", 0x29262C, 0x2929C4),
    ("Share intent reader", 0x293E84, 0x293F5C),
    ("Share parser", 0x294C74, 0x294FF8),
    ("Share import", 0x295454, 0x2955D0),
    ("Movie worker", 0x28F6D4, 0x2901D8),
    ("Movie file", 0x2901D8, 0x291224),
    ("Help text", 0x25D36C, 0x25E264),
]


def references(fw, ranges=RANGES):
    """Direct A32 and word-aligned pointer candidates, including data false positives."""
    if hashlib.sha256(fw).hexdigest() not in IMAGES:
        raise ValueError("Expected Film v7 or v8.1")
    hits = {lo: [] for name, lo, hi in ranges}
    lower = min(hits)
    upper = max(hi for _, _, hi in ranges)

    def add(src, dst, kind):
        if not lower <= dst < upper:
            return
        for _, lo, hi in ranges:
            if lo <= dst < hi and not lo <= src < hi:
                hits[lo].append((src, dst, kind))

    for begin, end, delta in [(0x2838, 0x560EC, 0x14C), (0x56238, 0x348A10, 0)]:
        for a in range(begin, end, 4):
            w = struct.unpack_from("<I", fw, a)[0]
            pc = a + 8 + delta
            add(a, (w & ~1) - E, "ptr")
            if w & 0xE000000 == 0xA000000:
                displacement = ((w & 0xFFFFFF) ^ 0x800000) - 0x800000
                add(a, pc + displacement * 4, "B")
            elif w & 0xF7F0000 in (0x51F0000, 0x55F0000):
                add(a, pc + (1 if w & 0x800000 else -1) * (w & 4095), "LDR")
            elif w & 0xF5F00F0 in (0x15F00B0, 0x15F00D0, 0x15F00F0):
                n = ((w >> 4) & 240) + (w & 15)
                add(a, pc + (1 if w & 0x800000 else -1) * n, "LDRH/S")
            elif w & 0xF3F0000 == 0xD1F0000:
                add(a, pc + (1 if w & 0x800000 else -1) * (w & 255) * 4, "LDC")
            elif w & 0xFFF0000 in (0x28F0000, 0x24F0000):
                n = ((w & 255) * 0x100000001 >> ((w >> 7) & 30)) & 0xFFFFFFFF
                add(a, pc + (1 if w & 0x800000 else -1) * n, "ADR")
    return hits


def check(fw):
    print(IMAGES[hashlib.sha256(fw).hexdigest()])
    hits = references(fw)
    for label, lo, hi in RANGES:
        print(
            label,
            hi - lo,
            len(hits[lo]),
            " ".join(f"{a:x}:{k}>{b:x}" for a, b, k in hits[lo]),
        )
    print("Gross bytes only", sum(hi - lo for _, lo, hi in RANGES))
    # Exercise addresses of known external literal dependencies.
    assert (0x292A38, 0x29288C, "LDR") in hits[0x29262C]
    assert (0x28F4F0, 0x28F7C0, "LDR") in hits[0x28F6D4]
    assert (0x25CC58, 0x25D36C, "B") in hits[0x25D36C]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_feature_space.py existing.fwi")
    check(Path(sys.argv[1]).read_bytes())

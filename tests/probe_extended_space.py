"""Gross areas in existing v8.1. No firmware output or free-space claims."""

import hashlib
import struct
import sys
from itertools import pairwise
from pathlib import Path

from probe_af_ae import IMAGES, E, get, machine, start
from probe_feature_space import references
from probe_single_click import RETIRED
from probe_storage_budget import SLOTS, get_size, trace

REGIONS = [
    ("ImageAdvisor", 0x32C594, 0x32D940),
    ("AudioRecord state", 0x19204C, 0x192E48),
    ("Panorama states", 0x18A700, 0x18DC38),
    ("Panorama preview", 0x268C70, 0x26965C),
    ("Stitch", 0x31B12C, 0x31EF20),
    ("Print icons", 0x91314, 0x95EB4),
    ("PrintScreen", 0x274B34, 0x27A5C8),
    ("ShareAll", 0x28A220, 0x28AD5C),
    ("APDK", 0x2BB0BC, 0x2C98A8),
    ("Print names", 0x1318D8, 0x133374),
    ("Print tables", 0x169704, 0x17019C),
    ("DP tables", 0x169090, 0x16918C),
    ("Direct", 0x2A80E8, 0x2AF298),
    ("DPS", 0x303930, 0x306D88),
    ("PrintUI", 0x19B9AC, 0x1A08C8),
    ("MovieUI", 0x188784, 0x18A700),
]


def icons(fw):
    # Decode row lengths without writing any output. Next icon bounds each stream.
    p = 0x91314
    for i in range(0x15FC48, 0x15FE88, 16):
        tag, width, height, _, _, ptr = struct.unpack_from("<4HII", fw, i)
        assert (tag, width, height, ptr) == (0x811, 37, 50, E + p)
        limit = get_size(fw, i + 28) - E
        for _ in range(height):
            x = 0
            while x < width:
                v = fw[p]
                n = (v & 127) + 1
                p += 1 + (n if v & 128 else 1)
                x += n
                assert p <= limit
            assert x == width
        p = (p + 3) & ~3
        assert p == limit
    assert p == 0x95EB4


def drivers(fw, refs):
    assert fw.startswith(b"PrintContext\0", 0x1318D8)
    assert fw.startswith(b"CaptureInfoBase\0", 0x133374)
    assert fw.startswith(b"MDL:DESKJET 990C", 0x2C50E4)
    u = machine(fw)
    for entry, table in [
        (0x2C8C94, 0x16DF70),
        (0x2C8D14, 0x16EAD4),
        (0x2C8DCC, 0x16F638),
        (0x2C2E58, 0x16C888),
        (0x2C2ED0, 0x16D3EC),
    ]:
        assert start(u, entry, 0x18000) == 0x18000
        assert get(u, 0x1806C, "I") == E + table
    # Limit the branch check to the main ARM region. A32-looking words in
    # earlier image and data segments are still included in the raw counts.
    callers = [a for a, b, k in refs if k == "B" and a >= 0x173000]
    assert len(callers) == 26 and all(0x2A80E8 <= a < 0x2AF298 for a in callers)
    assert sum(0x169704 <= a < 0x17019C and k == "ptr" for a, b, k in refs) == 290


def check(fw):
    assert IMAGES[hashlib.sha256(fw).hexdigest()] == "v8.1"
    desc = 0x15FC48
    hits = references(fw, REGIONS + [("Icon headers", desc, 0x15FE88)])
    icons(fw)
    assert len({b for a, b, k in hits[desc] if 0x274B34 <= a < 0x27A5C8}) == 33
    drivers(fw, hits[0x2BB0BC])
    for name, a, b in REGIONS:
        print(name, hex(a), hex(b), b - a, "raw inbound", len(hits[a]))
    for src, dst in [
        (0x188774, 0x188AF4),
        (0x19B94C, 0x19C900),
        (0x19B99C, 0x19C904),
        (0x1A08F0, 0x19F9EC),
    ]:
        assert any(
            (src, dst) == (a, b) for entries in hits.values() for a, b, k in entries
        )
    spans = [(a, b) for _, a, b in REGIONS]
    assert all(a < b for a, b in spans)
    assert sum(b - a for a, b in spans) == 250604
    assert {(a, b) for a, b, k in hits[0x32C594] if a >= 0x173000} == {
        (0x184248, 0x32C798),
        (0x1BEFEC, 0x32C6BC),
    }
    assert (0x192030, 0x192394, "ADR") in hits[0x19204C]
    assert (0x19203C, 0x1923A8, "ADR") in hits[0x19204C]
    assert (
        sum(
            b - a
            for name, a, b in REGIONS
            if name in ("APDK", "Print names", "Print tables")
        )
        == 93472
    )
    # The larger Direct block supersedes three small slots.
    assert all(0x2A80E8 <= a < b <= 0x2AF298 for a, b in SLOTS["Direct Print"])
    spans.extend(
        p for name, slots in SLOTS.items() if name != "Direct Print" for p in slots
    )
    spans.extend(RETIRED)
    spans.sort()
    assert all(b <= c for (_, b), (c, _) in pairwise(spans))
    print("New survey gross 250604 including 2800 already considered")
    trace(fw, spans, [], (0x5ADE0, 0x5B4AC))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -B tests/probe_extended_space.py existing-v8.1.fwi"
        )
    check(Path(sys.argv[1]).read_bytes())

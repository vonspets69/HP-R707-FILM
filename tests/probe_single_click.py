"""Read-only single-click research for the original Film v8.1. No image output."""

import hashlib
import sys
from pathlib import Path

from probe_af_ae import IMAGES, PC, UC_HOOK_CODE, E, R, get, machine, put, start
from probe_analog_display import words
from probe_analog_io import ok, simulate
from probe_analog_ui import CONFIG, ROOT, prepare
from unicorn import UC_HOOK_MEM_READ

OBJ, DEVICE, VT = 0x1C000, 0x1D000, 0x1E000
LENGTHS, HANDLES, POOL = 0x1F000, 0x20000, 0x21000
BANK, END, CLICK = 0x142518, 0x1448A8, 0x142B18
RETIRED = ((BANK, CLICK), (CLICK + 256, END))
STOCK = {
    0: (BANK, 1536),
    2: (CLICK, 256),
    5: (0x142C18, 1280),
    1: (0x143118, 256),
    4: (0x143218, 256),
    6: (0x143318, 704),
    7: (0x1435D8, 704),
    3: (0x143898, 3088),
    8: (0x1444A8, 256),
    9: (0x1445A8, 768),
}


def trial(fw, shared, external):
    u = machine(fw)
    prepare(u)
    put(u, ROOT + 0x1C4, "I", OBJ)
    put(u, DEVICE, "I", VT)
    # Fake device endpoints. Keep HP's sound manager, actual object allocation
    # requests, per-event descriptors, playback dispatch and reset logic.
    put(u, VT + 0x24, "I", E + 0x56100)
    put(u, VT + 0x1C, "I", E + 0x56104)
    blocks = iter([LENGTHS, HANDLES])
    allocated = []
    events = []
    volume = []
    dock = False

    def device(out, *_):
        put(u, out, "I", DEVICE)
        return 0

    def array(size, *_):
        assert size == 40
        return next(blocks)

    def alloc(size, *_):
        assert size == 48
        p = POOL + size * len(allocated)
        allocated.append(p)
        return p

    def level(dev, v, *_):
        assert dev == DEVICE
        volume.append(v)
        return 0

    def play(dev, desc, *_):
        assert dev == DEVICE and desc in allocated
        ptr, pos, n, cb = words(u, desc + 12, "4I")
        assert pos == 0 and cb == E + 0x1C5B94
        events.append((desc, ptr - E, n))
        # Pretend the driver consumed this instance. Next play must reset it.
        put(u, desc + 16, "II", n, 0)
        return 1

    def reject(*_):
        raise AssertionError(
            "Unexpected external SND lookup or access to retired sound data"
        )

    def click(cpu, pc, size, ctx):
        cpu.reg_write(R + 2, E + CLICK)
        cpu.reg_write(R + 3, 256)
        if pc == E + 0x195F8C:
            # Tail call: use the original caller's LR and skip file overrides.
            cpu.reg_write(PC, E + 0x1C5A3C)

    if shared:
        for i in (0x195F84, 0x195F8C):
            u.hook_add(UC_HOOK_CODE, click, begin=E + i, end=E + i)
        for a, b in RETIRED:
            u.hook_add(UC_HOOK_MEM_READ, reject, begin=E + a, end=E + b - 1)

    def exercise():
        nonlocal dock
        table = {i: STOCK[2] if shared else STOCK[i] for i in STOCK}
        start(u, 0x195F40, OBJ)
        assert len(allocated) == 1
        assert words(u, allocated[0] + 12, "3I") == (E + table[0][0], 0, table[0][1])
        start(u, 0x195F40, OBJ)
        assert len(allocated) == 1
        start(u, 0x196080, OBJ, int(external))
        assert len(allocated) == 10
        assert set(words(u, HANDLES, "10I")) == set(allocated)
        for i, (p, n) in table.items():
            obj = get(u, HANDLES + 4 * i, "I")
            assert words(u, obj + 12, "3I") == (E + p, 0, n)
            assert get(u, LENGTHS + 4 * i, "I") == n
        # Run the real volume dispatcher. Mock just the dock query, OS lock and audio hardware.
        for mode, expected in [(0, None), (1, 108), (2, 255)]:
            put(u, CONFIG + 0x328, "I", mode)
            for i in [*range(10), 5, 5, 2]:
                before = len(events)
                start(u, 0x1BE9D4, i)
                if expected is None:
                    assert len(events) == before == len(volume)
                else:
                    assert (
                        len(events) == len(volume) == before + 1
                        and volume[-1] == expected
                    )
                    assert events[-1] == (get(u, HANDLES + 4 * i, "I"), *table[i])
        dock = True
        before = len(events)
        for i in range(1, 10):
            start(u, 0x1BE9D4, i)
        assert len(events) == before
        start(u, 0x1BE9D4, 0)
        assert len(events) == before + 1 and volume[-1] == 0
        assert events[-1][1:] == table[0]
        # Service routines invoke slot zero directly, including at level 200.
        start(u, 0x1C5AD4, OBJ, 0, 200)
        assert events[-1][1:] == table[0] and volume[-1] == 200
        print(
            "Shared" if shared else "Stock",
            "external flag",
            external,
            "10 slots, mute, levels, repeated playback and dock OK",
        )

    def docked(key, *_):
        assert key == 0x17
        return int(dock)

    simulate(
        u,
        {
            0x1FCB14: device,
            0x2ED90: array,
            0x2EE50: alloc,
            0x15DCC: reject,
            0x1BE240: docked,
            0x41A8: ok,
            0x56100: level,
            0x56104: play,
        },
        exercise,
    )


def check(fw):
    assert IMAGES[hashlib.sha256(fw).hexdigest()] == "v8.1"
    assert fw[0x1961A4:0x1961B4].startswith(b"B:\\CLICK.SND\0")
    pos = BANK
    for p, n in STOCK.values():
        assert pos == p
        pos += n
    assert pos == END
    for shared, external in [(False, False), (True, False), (True, True)]:
        trial(fw, shared, external)
    saved = END - BANK - STOCK[2][1]
    print(
        "Sound bank",
        END - BANK,
        "kept",
        256,
        "conditional saving",
        saved,
        "increment over video-only",
        saved - 1408,
        "spans",
        CLICK - BANK,
        END - CLICK - 256,
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -B tests/probe_single_click.py original-v8.1.fwi"
        )
    check(Path(sys.argv[1]).read_bytes())

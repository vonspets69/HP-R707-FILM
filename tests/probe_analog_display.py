"""Trace Film's LCD counter through existing R707 ARM drawing code in Unicorn.

No compilation or device access. All addresses below refer to emulated memory.
"""

import struct
import sys
from pathlib import Path

from check_analog_lcd import INK, MASK, TOP, H, W, frame, profiles
from probe_af_ae import LR, PC, SP, STACK, STOP, E, R, get, machine, put, run, start
from probe_analog_io import label_test, ok, simulate
from unicorn import UC_HOOK_MEM_WRITE, UC_PROT_READ, UC_PROT_WRITE

BLACK = 16
# Synthetic heap and driver context in the guest.
ROOT, CONFIG, OSD, DEV, REGIONS, ROWS, WIN, CHILD, RECT, NAME, STRING, DRIVER = range(
    0x10000, 0x1C000, 0x1000
)
BASE = 0x8400000
PLANE = BASE + 0x20
PAL = BASE + 0x20000
ALPHA = BASE + 0x30020
UI = 0x834EBA4
RW = UC_PROT_READ | UC_PROT_WRITE


def words(u, addr, fmt):
    return struct.unpack("<" + fmt, u.mem_read(addr, struct.calcsize("<" + fmt)))


def call(u, off, *args):
    # Larger instruction budget for the full-screen copy.
    for i, arg in enumerate(args[4:]):
        put(u, STACK + i * 4, "I", arg)
    u.reg_write(SP, STACK)
    u.reg_write(LR, STOP)
    for i, arg in enumerate(args[:4]):
        u.reg_write(R + i, arg)
    u.emu_start(E + off, STOP, count=4000000)
    assert u.reg_read(PC) == STOP, hex(u.reg_read(PC) - E)


def initialize(u):
    u.mem_map(BASE, 0x50000, RW)
    u.mem_protect(0x834D000, 0x19000, RW)
    # HP increments a global adjacent to its graphics table in guest RAM.
    u.mem_protect(0x8149000, 0x1000, RW)
    put(u, 0x8349EEC, "I", DRIVER)
    palette = []

    def record(cpu, access, addr, size, value, data):
        assert size == 2 and addr == 0x306F6 + 2 * (len(palette) % 2)
        palette.append(value)

    watch = u.hook_add(UC_HOOK_MEM_WRITE, record, begin=0x306F6, end=0x306F9)
    try:
        # HP's default display configuration, then the parent content rectangle.
        assert start(u, 0x1CB8C, CONFIG) == CONFIG
        put(u, 0x834A78C, "I", CONFIG)
        u.reg_write(R + 4, WIN)
        run(u, E + 0x23D064, E + 0x23D0CC)
        assert words(u, CONFIG, "6I") == (358, 240, 358, 240, 0, 0)
        assert words(u, WIN + 12, "4h") == (0, 0, 357, 239)
        u.reg_write(R + 4, ROOT)
        u.reg_write(SP, STACK)
        run(u, E + 0x1BDD74, E + 0x1BDD8C)
        assert get(u, ROOT + 0x18C, "I") == OSD
        u.reg_write(R + 1, OSD)
        u.reg_write(SP, STACK)
        run(u, E + 0x228C88, E + 0x228CD0)
    finally:
        u.hook_del(watch)
    assert len(palette) == 512
    assert get(u, 0x8365B58, "I") == DEV
    assert get(u, DEV + 0x800, "I") == OSD
    assert words(u, DEV + 0x18, "2H") == words(u, OSD + 0x4C, "2H") == (358, 262)
    assert get(u, OSD + 0x74, "I") == 384
    assert get(u, OSD + 8, "I") == PLANE and get(u, OSD + 0x10, "I") == ALPHA
    assert words(u, ROWS, "262I") == tuple(UI + 358 * y for y in range(262))
    for index in range(256):
        y, cb, cr = words(u, 0x80592F4 + 3 * index, "3B")
        assert words(u, 0x8149968 + 3 * index, "3B") == (y, cb, cr)
        assert palette[index * 2 : index * 2 + 2] == [(y << 8) | cb, (cr << 8) | index]
        assert words(u, DEV + 0x100 + 4 * index, "4B") == (
            (y, cr, y, cb) if index else (0, 0, 0, 0)
        )
    assert words(u, DEV + 0x100 + 4 * BLACK, "4B") == (0, 128, 0, 128)
    assert words(u, DEV + 0x100 + 4 * INK, "4B") == (255, 128, 255, 128)
    assert words(u, 0x8149968 + 3 * 55, "3B") == (159, 74, 196)
    print("HP default viewport 358x240, UI 358x262, stride 384, 256 palette entries OK")


def method(u, slot):
    return get(u, get(u, DEV + 0xD4, "I") + slot, "I") - E


def title(u):
    # Synthetic parent clipping list for a fully visible, unobstructed window.
    put(u, WIN + 0x14, "4h", 0, 0, 357, 239)
    put(u, WIN + 0x22, "H", 0x8001)
    put(u, WIN + 0x38, "I", WIN + 0x14)
    put(u, RECT, "4h", 0, 26, 357, 51)
    u.mem_write(NAME, "01/24\0".encode("utf-16le"))
    assert start(u, 0x258608, CHILD, RECT, NAME, 0) == CHILD
    start(u, 0x254FAC, CHILD, 0x2081)
    start(u, 0x235B34, CHILD, 0, BLACK)
    assert get(u, CHILD + 2, "B") == INK
    put(u, CHILD + 0x28, "I", WIN)
    put(u, CHILD + 0x22, "H", 1)


def strokes(number, total):
    assert total in (12, 24) and 1 <= number <= total
    # Plan runs on the host. A run is (vertical, start, end, fixed coordinate).
    for center, pair in ((79, number), (241, total)):
        tens, units = divmod(pair, 10)
        left = center - 57 + 21 * ((units == 1) - (tens == 1))
        for x, value in ((left, tens), (left + 62 - 42 * (units == 1), units)):
            bits = MASK[value]
            for i in range(10):
                for flag, y, pad in (
                    (1, i, 4 + i),
                    (64, 55 + i, 12 - min(i, 9 - i)),
                    (8, 110 + i, 13 - i),
                ):
                    if bits & flag:
                        yield False, x + pad, x + 51 - pad, TOP + y
                for upper, lower, col in ((32, 16, x + i), (2, 4, x + 51 - i)):
                    if bits & upper:
                        yield (
                            True,
                            TOP + (3 + i if bits & 1 else 0),
                            TOP + (57 - i // 2 if bits & 64 else 58),
                            col,
                        )
                    if bits & lower:
                        yield (
                            True,
                            TOP + (62 + i // 2 if bits & 64 else 61),
                            TOP + (116 - i if bits & 8 else 119),
                            col,
                        )
    for i in range(104):
        x = 170 - 28 * i // 103
        yield False, x, x + 7, TOP + 8 + i


def paint(u, label, number, total):
    x0, y0, x1, y1 = words(u, WIN + 12, "4h")
    assert (x0, y0, x1, y1) == (0, 0, 357, 239)
    ox = (x1 + 1 - W) // 2
    raw = (label + "\0").encode("utf-16le")
    assert len(raw) <= 44
    u.mem_write(NAME, raw)
    start(u, 0x3458E4, CHILD, NAME)
    start(u, 0x22D9E0, DEV, WIN + 12)
    start(u, method(u, 0x14), DEV, WIN)
    assert get(u, DEV + 0x22, "H") == 1
    horizontal = method(u, 0x16C)
    vertical = method(u, 0x174)
    assert (horizontal, vertical) == (0x229800, 0x22987C)
    call(u, horizontal, DEV, x0, x1, y0, BLACK, y1 - y0 + 1)
    call(u, 0x3459C8, CHILD)
    assert get(u, DEV + 0x22, "H") == 1
    for vert, a, b, fixed in strokes(number, total):
        if vert:
            assert 0 <= a <= b < H and 0 <= fixed < W
            start(u, vertical, DEV, a, b, fixed + ox, INK, 1)
        else:
            assert 0 <= a <= b < W and 0 <= fixed < H
            start(u, horizontal, DEV, a + ox, b + ox, fixed, INK, 1)
    call(u, method(u, 0x24), DEV)
    assert get(u, DEV + 0x22, "H") == 0
    assert bytes(u.mem_read(PAL, 1024)) == bytes(u.mem_read(DEV + 0x100, 1024))
    # The driver passes a doubled horizontal value, not the UI width in bytes.
    assert words(u, 0x306B4, "4H") == (0, 0, 716, 262)
    assert get(u, 0x30690, "H") * 32 == 384
    offset = ((get(u, 0x3069A, "H") & 63) << 16) | get(u, 0x3069C, "H")
    assert 0x8000000 + 32 * offset == PLANE
    return bytes(u.mem_read(PLANE, 384 * 262))


def check(fw):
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
            (44, STRING),
        ]
    )

    def alloc(size, *_):
        expected, addr = next(pool)
        assert size == expected, (size, expected)
        return addr

    # Synthetic OS services only: lock creation, heaps, clock and driver locking.
    services = {
        0x400C: ok,
        0x2EE50: alloc,
        0xFF34: alloc,
        0x2ED90: alloc,
        0x2F1C: ok,
        0x405C + 0x14C: ok,
        0x40F0 + 0x14C: ok,
    }

    def exercise():
        initialize(u)
        title(u)
        names = tuple(profiles().values())
        labels = label_test(machine(fw), names)
        assert next(pool, None) is None
        # A nonzero sentinel detects unwanted writes outside the parent viewport.
        tail = b"\x3c" * (358 * 22)
        u.mem_write(UI + 358 * 240, tail)
        u.mem_write(PLANE - 32, b"\x77" * 32)
        u.mem_write(PLANE + 384 * 262, b"\x77" * 32)
        submissions = []

        def watch(cpu, access, addr, size, value, data):
            submissions.append(value)

        monitor = u.hook_add(UC_HOOK_MEM_WRITE, watch, begin=0x3069C, end=0x3069D)
        try:
            tests = [
                (names[(num + total) % len(names)], num, total)
                for total in (12, 24)
                for num in range(1, total + 1)
            ]
            tests.append(("Velvia 100", 1, 24))
            for i, (name, num, total) in enumerate(tests):
                # Toggle only for the test. Shipping code should inherit HP's mode.
                if i == 12:
                    start(u, 0x1C6E80, OSD, 1)
                result = paint(u, name, num, total)
                assert len(submissions) == i + 1
                expected = frame(labels[name], num, total).replace(
                    b"\0", bytes([BLACK])
                )
                padded = b"".join(
                    bytes([BLACK]) * 19
                    + expected[y * W : (y + 1) * W]
                    + bytes([BLACK]) * 19
                    + bytes(26)
                    for y in range(H)
                )
                assert result == padded + (b"\x3c" * 358 + bytes(26)) * 22
                assert bytes(u.mem_read(UI + 358 * 240, len(tail))) == tail
                assert (
                    bytes(u.mem_read(PLANE - 32, 32))
                    == bytes(u.mem_read(PLANE + 384 * 262, 32))
                    == b"\x77" * 32
                )
                if i >= 12:
                    assert (
                        bytes(u.mem_read(ALPHA, 384 * 262))
                        == (b"\x77" * 358 + b"\x55" * 26) * 262
                    )
            assert {name for name, _, _ in tests} == set(names)
            # Contrast index 0 and index 16 with the optional attribute path enabled.
            u.mem_write(UI + 358 + 1, bytes([0, BLACK, INK]))
            start(u, method(u, 0x14), DEV, WIN)
            call(u, method(u, 0x24), DEV)
            assert words(u, ALPHA + 384 + 1, "3B") == (0, 0x77, 0x77)
            print(
                "36 counters + return to 01/24, 13 names, HP driver, margins and attributes OK"
            )
        finally:
            u.hook_del(monitor)

    simulate(u, services, exercise)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -B tests/probe_analog_display.py path/to/image.fwi"
        )
    check(Path(sys.argv[1]).read_bytes())

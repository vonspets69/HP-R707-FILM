"""Offline ARM integration checks for the exact v9 image supplied by the builder."""

import hashlib
import struct
import sys
from pathlib import Path

from probe_af_ae import (
    IMAGES,
    LR,
    PC,
    SP,
    STACK,
    UC_HOOK_CODE,
    E,
    R,
    get,
    machine,
    put,
    run,
    start,
)
from unicorn import UC_HOOK_MEM_READ
from v9_trim import FREE_SOUNDS

RW = 3
ROOT, CONFIG, MODE, OSD, STATE, EVENT, WIN, VIEW, DEV, VT, AV, ALERT = range(
    0x10000, 0x1C000, 0x1000
)


def prepare(u):
    u.mem_protect(0x834A000, 0x1D000, RW)
    put(u, 0x834D274, "I", ROOT)
    put(u, 0x834D288, "I", MODE)
    put(u, ROOT + 0x188, "II", 1, OSD)
    put(u, ROOT + 0x1A4, "I", CONFIG)
    put(u, ROOT + 0x1AC, "I", AV)
    put(u, ROOT + 0x218, "I", 0x24000)
    put(u, MODE + 0x238, "I", 0x25000)
    put(u, 0x834EB28, "I", 0x26000)
    put(u, 0x8365B58, "I", DEV)
    put(u, DEV + 0xD4, "I", VT)
    put(u, WIN + 0x3C, "I", VT)
    put(u, WIN + 12, "4h", 0, 0, 357, 239)
    put(u, ALERT + 0x3C, "I", VT)


def words(u, p, fmt):
    return struct.unpack("<" + fmt, u.mem_read(p, struct.calcsize("<" + fmt)))


def ok(*_):
    return 0


def simulate(u, stubs, exercise):
    def intercept(cpu, pc, n, callback):
        args = [cpu.reg_read(R + i) for i in range(4)]
        cpu.reg_write(R, callback(*args))
        cpu.reg_write(PC, cpu.reg_read(LR))

    hooks = [
        u.hook_add(UC_HOOK_CODE, intercept, stub, E + p, E + p)
        for p, stub in stubs.items()
    ]
    try:
        exercise()
    except Exception:
        print("PC/LR", hex(u.reg_read(PC) - E), hex(u.reg_read(LR) - E))
        raise
    finally:
        for h in hooks:
            u.hook_del(h)


def menus(u):
    heap = 0x20000
    active = set()
    calls = []

    def allocate(n, *_):
        nonlocal heap
        assert n > 0
        addr = heap
        heap += (n + 3) & ~3
        assert heap < 0x26000
        active.add(addr)
        return addr

    def release(p, *_):
        active.remove(p)
        return 0

    def array(a, n, size, d):
        assert a == 0 and size == 12
        return allocate(n * size)

    def virt(obj, ptr, *_):
        if u.reg_read(LR) in (E + 0x264188, E + 0x264A6C):
            return 0
        if u.reg_read(LR) == E + 0x26491C:
            return 0x27000
        assert u.reg_read(LR) == E + 0x264944
        calls.append(("open", get(u, ptr, "H")))
        return 0

    def notify(a, msg, *_):
        calls.append(("event", msg))
        return 0

    def notify_change(a, msg, value, *_):
        if msg == 0x2D:
            calls.append(("mode", value))
        return 0

    def action(i):
        calls.clear()
        put(u, WIN + 0x100, "i", i)
        start(u, 0x2642DC, WIN, CONFIG)
        return tuple(calls)

    def key(code):
        put(u, EVENT, "HH", 0x20, code)
        put(u, EVENT + 16, "I", CONFIG)
        start(u, 0x263DA0, WIN, EVENT)
        return get(u, WIN + 0x100, "i")

    def exercise():
        put(u, 0x8365B5C, "I", 0x27000)
        put(u, 0x2703C, "I", 0x27400)
        for tab, count in [(1, 6), (3, 10)]:
            obj = start(u, 0x260BBC, 0, tab, CONFIG)
            put(u, WIN + 0x108 + 4 * tab, "I", obj)
            put(u, WIN + 0xFC, "I", tab)
            base = get(u, obj, "I")
            assert get(u, obj + 32, "I") == count
            rows = words(u, base, f"{count}I")
            labels = [get(u, p + 24, "H") for p in rows]
            if tab == 1:
                assert labels == [0xA5, 0, 0, 0xB5, 0xBB, 0x3D]
                expected = [
                    (("open", 0x4002),),
                    (("open", 0x4006),),
                    (("event", 20), ("open", 0x4007)),
                    (("open", 0x4008),),
                    (("event", 19),),
                    (("event", 59),),
                ]
            else:
                assert labels[5:] == [0xE6, 0, 0xF7, 0xF8, 0x3B]
                expected = [(("open", n),) for n in (0x4034, 0x4037, 0x4033, 0x4031)]
                expected += [
                    (("event", 44), ("open", 0x4017)),
                    (("open", 0x400F),),
                    (("open", 0x4010),),
                    (("event", 60),),
                    (("open", 0x4019),),
                    (("event", 59),),
                ]
            put(u, WIN + 0xFC, "3i", tab, -1, 0)
            for code, indices in [
                (0x25F, list(range(count))),
                (0x25E, list(reversed(range(count)))),
            ]:
                assert [key(code) for _ in rows] == indices
                if tab == 3 and code == 0x25F:
                    assert key(code)==0 and get(u,WIN+0x104,"i")==0
                    assert key(0x25E)==-1
                else:
                    assert key(code) == -1
                for index in indices:
                    actual = action(index)
                    assert actual == expected[index], (tab, index, actual)
                assert action(-1) == (("event", 59),)
            if tab == 1:
                for state in range(7):
                    put(u, CONFIG + 0x2EC, "I", state)
                    for enabled in (0, 1):
                        put(u, CONFIG + 0x27, "B", enabled)
                        put(u, CONFIG + 0x34, "I", 1)
                        for locked in (0, 1):
                            put(u, CONFIG + 0x2B, "BB", locked, locked)
                            start(u, 0x262C90, obj, CONFIG)
                            assert get(u, rows[0], "B") == locked
                            assert get(u, rows[3], "B") == int(state in (5, 6))
                            assert get(u, rows[4], "B") == int(
                                locked or not enabled or state != 0 and state != 1
                            )
                put(u, WIN + 0xFC, "3i", tab, -1, 0)
                assert [key(0x25F) for _ in range(5)] == [0, 3, 4, 5, -1]
                assert [key(0x25E) for _ in range(5)] == [5, 4, 3, 0, -1]
            else:
                for lang in range(9):
                    put(u, 0x8365D54, "B", lang)
                    put(u, CONFIG + 0x32C, "II", lang % 2, 1 - lang % 2)
                    start(u, 0x262C90, obj, CONFIG)
                    assert get(u, rows[5] + 32, "H") == lang % 2
                    assert get(u, rows[6] + 32, "H") == lang
                    assert get(u, CONFIG + 0x330, "I") == 1 - lang % 2
            start(u, 0x261EDC, obj, 3)
            assert not active
        print("Playback and Setup: constructors, Up/Down, OK, refresh and release OK")
        # My Mode menu. Exercise HP's inline selection including the hard
        # boundary between Aperture Priority and Document and both wraps.
        put(u, CONFIG + 0x33C, "I", 9)
        obj = start(u, 0x260BBC, 0, 0, CONFIG)
        put(u, WIN + 0xFC, "4I", 0, 0, 0, obj)
        row = get(u, get(u, obj, "I"), "I")
        assert get(u, row + 34, "H") == 8
        options = get(u, row + 36, "I")
        assert get(u, options + 7 * 12, "I") == 0x815C744
        for direction in (1, -1):
            before = [0, 1, 2, 3, 4, 5, 6, 8]
            for i, mode in enumerate(before):
                put(u, CONFIG + 0x344, "I", mode)
                start(u, 0x262C90, obj, CONFIG)
                assert get(u, row + 32, "H") == i
                calls.clear()
                start(u, 0x264948, WIN, CONFIG, direction)
                new_index = (i + direction) % 8
                assert get(u, CONFIG + 0x344, "I") == before[new_index]
                assert calls == [("mode", before[new_index])], calls
                assert get(u, row + 32, "H") == new_index
        start(u, 0x261EDC, obj, 3)
        assert not active
        print("My Mode Capture: inline arrows, wrap, mode IDs and callbacks OK")

    simulate(
        u,
        {
            0x2ED90: allocate,
            0x2EE50: allocate,
            0x303C4: array,
            0x30608: release,
            0x22BD84: ok,
            0x22C964: ok,
            0x2514A0: ok,
            0x251D14: ok,
            0x26C45C: ok,
            0x252090: ok,
            0x25197C: ok,
            0x1D2C4: ok,
            0x262A18: ok,
            0x228888: notify_change,
            0x24B420: ok,
            0x2ED40: release,
            0x2EDD8: release,
            0x228868: notify,
            0x56138: virt,
        },
        exercise,
    )


OBJ, DEVICE, AUDIO_VT = 0x1C000, 0x1D000, 0x1E000
LENGTHS, HANDLES, POOL = 0x1F000, 0x20000, 0x21000
BANK, END, CLICK = 0x142518, 0x1448A8, 0x142B18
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


def trial(fw, external, shutter=False):
    u = machine(fw)
    prepare(u)
    put(u, ROOT + 0x1C4, "I", OBJ)
    put(u, DEVICE, "I", AUDIO_VT)
    # Fake device endpoints. Keep HP's sound manager, actual object allocation
    # requests, per-event descriptors, playback dispatch and reset logic.
    put(u, AUDIO_VT + 0x24, "I", E + 0x56100)
    put(u, AUDIO_VT + 0x1C, "I", E + 0x56104)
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

    for a, b in FREE_SOUNDS:
        u.hook_add(UC_HOOK_MEM_READ, reject, begin=E + a, end=E + b - 1)

    def exercise():
        nonlocal dock
        table = {i: STOCK[2] for i in STOCK}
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
        if shutter:
            # Run the registered shutter callback with HP's actual sound
            # manager. Only the hardware endpoint and OS are mocked.
            for level_id in (0, 1, 2):
                put(u, CONFIG + 0x328, "I", level_id)
                for sequence in ((1, 2), (0,), (2,), (1, 2, 1, 2)):
                    for request in sequence:
                        before = len(events)
                        start(u, 0x175628, request)
                        audible = level_id != 0 and request != 2
                        assert len(events) == before + int(audible)
                        if audible:
                            slot = 8 if request == 1 else 5
                            assert events[-1] == (
                                get(u, HANDLES + 4 * slot, "I"),
                                CLICK,
                                256,
                            )
            print("Shutter start, silent end, short and consecutive shots, mute OK")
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
            "Actual single click",
            "external flag",
            external,
            "10 slots, mute, levels, repeated playback and dock OK",
        )

    simulate(
        u,
        {
            0x1FCB14: device,
            0x2ED90: array,
            0x2EE50: alloc,
            0x15DCC: reject,
            0x1BE240: lambda key, *_: int(dock),
            0x41A8: ok,
            0x56100: level,
            0x56104: play,
        },
        exercise,
    )


def modes(u):
    head, heap = 0x1C000, 0x1D000
    labels = []

    def allocate(n, *_):
        nonlocal heap
        assert n in (8, 12)
        p = heap
        heap += n
        return p

    def label(token, *_):
        labels.append(token)
        return 0x22000 + 4 * token

    def popup(widget, rows, *_):
        seq = words(u, rows, "9I")
        assert seq == tuple([0x22000 + 4 * t for t in labels] + [0])
        return 0

    def exercise():
        put(u, ROOT + 0x1B0, "I", head)
        put(u, head, "I", CONFIG)
        start(u, 0x1A22F8, ROOT)
        selected = get(u, head + 0x14, "I")
        assert get(u, selected, "I") == 0
        assert start(u, 0x1C576C, head, selected, 7) == 0
        assert start(u, 0x1C576C, head, selected, 8) != 0
        steps = [1, 2, 3, 4, 5, 6, 8, 9, 0]
        for pc, seq in ((0x1C4AD4, steps), (0x1C4BD4, steps[:-1][::-1] + [0])):
            for mode in seq:
                # HP reports the saved exposure program when in My Mode.
                value = start(u, pc, head)
                assert get(u, CONFIG + 0x33C, "I") == mode
                assert value == (0 if mode == 9 else mode)
            assert get(u, head + 0x14, "I") == selected
        start(u, 0x2852F8, WIN)
        assert labels == [0x47, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x50]
        for i, mode in enumerate((0, 1, 2, 3, 4, 5, 6, 8)):
            u.reg_write(R + 4, WIN)
            u.reg_write(R + 7, CONFIG)
            put(u, CONFIG + 0x344, "I", mode)
            run(u, E + 0x259DD0, E + 0x259EB4)
            assert u.reg_read(R + 5) == i and u.reg_read(R + 6) == 0x6F
            put(u, WIN + 0xA4, "H", i)
            run(u, E + 0x25B428, E + 0x25B584)
            assert u.reg_read(R + 2) == mode
            footer = [2, 10, 18, 20, 28, 36, 44, 54][i]
            run(u, E + 0x25BCF4, E + 0x25BD0C + 4 * footer)
        for old in range(10):
            u.reg_write(SP, STACK)
            put(u, STACK + 4, "I", old)
            run(u, E + 0x1A26D4, E + 0x1A26D8)
            assert u.reg_read(R) == get(u, STACK + 4, "I") == (0 if old == 7 else old)
            put(u, STACK + 0x38, "I", old)
            put(u, STACK + 0x88, "I", 9)
            u.reg_write(R + 4, CONFIG)
            run(u, E + 0x14C + 0x186A0, E + 0x14C + 0x186B0)
            assert get(u, CONFIG + 0x344, "I") == (0 if old == 7 else old)
            put(u, 0x22018, "I", old)
            u.reg_write(R, 0x22000)
            u.reg_write(R + 1, 1)
            u.reg_write(R + 2, CONFIG)
            run(u, E + 0x28B4C4, E + 0x28B4E4)
            assert get(u, CONFIG + 0x33C, "I") == (0 if old == 7 else old)
        print("Mode key forward/reverse, My Mode popup and old Panorama restore OK")

    simulate(
        u,
        {
            0x2EE50: allocate,
            0x28B16C: ok,
            0x180F4: ok,
            0x1C54EC: ok,
            0x2CC6B4: ok,
            0x2CCA54: ok,
            0x2CCA78: ok,
            0x1C5568: ok,
            0x1C5640: ok,
            0x2CC8D8: ok,
            0x1C55D4: ok,
            0x282F64: label,
            0x285644: popup,
        },
        exercise,
    )


def services(u):
    device, player, state, flags, rootptr = 0x20000, 0x22000, 0x23000, 0x24000, 0x25000
    log = []

    def message(dst, msg, timeout, _):
        assert dst == ROOT + 0x144 and timeout == 25
        log.append(words(u, msg, "4I"))
        return 0

    def output(obj, arg, *_):
        assert obj == player and arg == 0x27000
        log.append("play")
        return 0

    def exercise():
        put(u, rootptr, "I", ROOT)
        put(u, ROOT + 0x1F4, "I", 0x24800)
        u.reg_write(SP, STACK)
        u.reg_write(R + 5, rootptr)
        run(u, E + 0x1BEFD8, E + 0x1BEFFC)
        assert u.reg_read(R) == 0x24800 and u.reg_read(R + 1) == 0xFFFFFFFF
        assert get(u, 0x8368738, "I") == get(u, 0x8368764, "I") == 0
        for pc in (0x1841D0, 0x183BE4):
            u.reg_write(R + 4, state)
            u.reg_write(R + 6, EVENT)
            put(u, EVENT, "I", 0x5555)
            run(u, E + pc, E + 0x18435C)
            assert get(u, EVENT, "I") == 0 and get(u, state + 0x29, "B") == 0
        for sample in (0x1979C8, 0x197A08):
            log.clear()
            put(u, state + 0xF, "B", 1)
            put(u, flags, "I", 0x1234)
            u.reg_write(SP, STACK)
            for reg, value in [(4, state), (6, flags), (7, rootptr)]:
                u.reg_write(R + reg, value)
            run(u, E + sample, E + 0x197ADC)
            assert log == [(0x40006000, 0, 0, 0)]
            assert get(u, state + 0xF, "B") == 0 and get(u, flags, "I") == 0x1214
        log.clear()
        assert start(u, 0x1FCBA4, device) == device
        assert words(u, device + 4, "2I") == (player, 0)
        for arg in (0x26000, 0):
            assert start(u, 0x1FCD0C, device, arg) == 0
        start(u, 0x1FCCD4, device, 0x27000)
        assert log == ["play"]
        print(
            "Panorama stitch / advisor task bypass, stale requests, shutter and audio OK"
        )

    simulate(
        u, {0x1C5E00: message, 0x1FCDFC: lambda *_: player, 0x1FCF3C: output}, exercise
    )


def check(fw, shutter=False, nav_address=None):
    IMAGES[hashlib.sha256(fw).hexdigest()] = "v9 trim test"
    u = machine(fw)
    prepare(u)
    if nav_address is not None:
        u.mem_protect(nav_address & ~4095,4096,7)
    menus(u)
    modes(u)
    services(u)
    for external in (False, True):
        trial(fw, external, shutter)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/check_v9_trim.py v9-image.fwi")
    check(Path(sys.argv[1]).read_bytes())

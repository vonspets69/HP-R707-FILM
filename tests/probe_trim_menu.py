"""Exercise Setup and Playback with an emulated display view over native rows."""

import sys
import zlib
from pathlib import Path

from probe_af_ae import (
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
from probe_analog_display import RW, words
from probe_analog_io import ok, simulate
from probe_analog_ui import CONFIG, EVENT, ROOT, WIN, prepare

# HP indexes are kept for refresh, OK, editing and destruction.
PLAN = {1: (10, {3: 0xAF, 4: 0xB4, 6: 0xB6, 8: 0xBC}), 3: (11, {6: 0xEA})}


def restore_cursor(mapping, old):
    # Treat a hidden or corrupt saved HP index like an unselected tab.
    return mapping.index(old) if old in mapping else -1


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
        if u.reg_read(LR) == E + 0x264188:
            return 0
        if u.reg_read(LR) == E + 0x26491C:
            return 0x27000
        assert u.reg_read(LR) == E + 0x264944
        calls.append(("open", get(u, ptr, "H")))
        return 0

    def notify(a, msg, *_):
        calls.append(("event", msg))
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
        for tab, (count, hidden) in PLAN.items():
            obj = start(u, 0x260BBC, 0, tab, CONFIG)
            put(u, WIN + 0x108 + 4 * tab, "I", obj)
            put(u, WIN + 0xFC, "I", tab)
            base = get(u, obj, "I")
            assert get(u, obj + 32, "I") == count
            rows = words(u, base, f"{count}I")
            for idx, token in hidden.items():
                assert get(u, rows[idx] + 24, "H") == token
            if tab == 3:
                for index, tokens in [(5, (0xE8, 0xE9)), (6, (0xEB, 0xEC))]:
                    choices = get(u, rows[index] + 36, "I")
                    assert (
                        tuple(get(u, choices + 8 + n * 12, "H") for n in range(2))
                        == tokens
                    )
            mapping = [j for j in range(count) if j not in hidden]
            visible = [rows[i] for i in mapping]
            assert not set(hidden.values()).intersection(
                get(u, p + 24, "H") for p in visible
            )
            for old in [-2, -1, *range(count + 1), 0xFFFF]:
                view = restore_cursor(mapping, old)
                if old in hidden or old < 0 or old >= count:
                    assert view == -1
                else:
                    assert visible[view] == rows[old]
            put(u, CONFIG + 0x2EC, "I", 0)
            baseline = [action(j) for j in range(count)]
            if tab == 3:
                assert baseline[5:] == [
                    (("open", n),) for n in (0x400F, 0x4014, 0x4010)
                ] + [(("event", 60),), (("open", 0x4019),), (("event", 59),)]
            else:
                assert baseline[3:8] == [
                    (("event", 21),),
                    (("event", 25),),
                    (("open", 0x4008),),
                    (("event", 74), ("open", 0x404B)),
                    (("event", 19),),
                ]
                assert baseline[8:] == [(("event", 37),), (("event", 59),)]
                for state in (1, 4):
                    put(u, CONFIG + 0x2EC, "I", state)
                    assert action(6) == (("open", 0x400A),)
                put(u, CONFIG + 0x2EC, "I", 0)
            # Temporarily give the native navigation code the short view.
            put(u, base, f"{count}I", *visible, *([0] * len(hidden)))
            put(u, obj + 32, "I", len(visible))
            try:
                put(u, WIN + 0xFC, "3i", tab, -1, 0)
                down = [key(0x25F) for _ in visible]
                assert down == list(range(len(visible))), down
                assert key(0x25F) == -1
                up = [key(0x25E) for _ in visible]
                assert up == down[::-1], up
                assert key(0x25E) == -1
                assert get(u, visible[-1] + 24, "H") in (0x3B, 0x3D)
                if tab == 3:
                    assert get(u, visible[5] + 24, "H") == 0xE6
                    assert visible[6] == rows[7]  # Language
                else:
                    assert visible[3:] == [rows[5], rows[7], rows[9]]
            finally:
                put(u, base, f"{count}I", *rows)
                put(u, obj + 32, "I", count)
            for state in (0, 1, 4) if tab == 1 else (0,):
                put(u, CONFIG + 0x2EC, "I", state)
                blocked = {action(i) for i in hidden}
                for direction in (down, up):
                    for view in direction:
                        i = mapping[view]
                        assert action(i) == baseline[i] and baseline[i]
                        assert baseline[i] not in blocked
            assert action(-1) == baseline[-1]
            print(
                "Tab",
                tab,
                "hidden",
                list(hidden),
                "mapped HP rows",
                mapping,
                "Up/Down and OK passed",
            )
            start(u, 0x261EDC, obj, 3)
            assert not active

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
            0x262C90: ok,
            0x26C45C: ok,
            0x252090: ok,
            0x25197C: ok,
            0x2ED40: release,
            0x2EDD8: release,
            0x228868: notify,
            0x56138: virt,
        },
        exercise,
    )


def background(u):
    u.mem_protect(0x8367000, 0x2000, RW)
    tasks = []

    def spawn(*_):
        tasks.append(get(u, u.reg_read(SP) + 4, "I") - E)
        return 12

    def omit(cpu, pc, size, ctx):
        cpu.reg_write(PC, E + 0x1BEFF0)

    def exercise():
        put(u, 0x25000, "I", ROOT)
        put(u, ROOT + 0x1C8, "I", 0x24000)
        put(u, ROOT + 0x1F4, "I", 0x24800)
        for quiet in (True, False):
            u.reg_write(SP, STACK)
            u.reg_write(R + 5, 0x25000)
            if quiet:
                hook = u.hook_add(
                    UC_HOOK_CODE, omit, begin=E + 0x1BEFD8, end=E + 0x1BEFD8
                )
            try:
                run(u, E + 0x1BEFD8, E + 0x1BEFFC)
            finally:
                if quiet:
                    u.hook_del(hook)
            assert u.reg_read(R) == 0x24800 and u.reg_read(R + 1) == 0xFFFFFFFF
            assert tasks == ([] if quiet else [0x31B8B8, 0x32C7F4]), tasks
            assert get(u, 0x8368738, "I") == (0 if quiet else 0x26000)
            assert get(u, 0x8368764, "I") == (0 if quiet else 0x27000)
        print("Stitch and ImageAdvisor tasks skipped and native reference confirmed")

    simulate(
        u,
        {
            0x2EE50: lambda n, *_: 0x27000 if n == 1528 else 0x26000,
            0x4610: lambda *_: 1,
            0x36868: ok,
            0x36854: ok,
            0x33B4: ok,
            0x3154: spawn,
        },
        exercise,
    )


def capture(u):
    # Compare HP's button-up path against masking the two local button
    # samples. Do not mask input globally or change other shutter handlers.
    state, flags, rootptr = 0x20000, 0x21000, 0x22000
    log = []

    def button(number, out, *_):
        assert number == 2
        put(u, out, "I", pressed)
        return 0

    def message(dst, msg, timeout, _):
        assert dst == ROOT + 0x144 and timeout == 25
        log.append(words(u, msg, "4I"))
        return 0

    def mask(cpu, pc, size, ctx):
        cpu.reg_write(R, 0)

    def exercise():
        nonlocal pressed
        put(u, rootptr, "I", ROOT)
        for sample in (0x1979C8, 0x197A08):
            for pressed, quiet in [(0, False), (1, False), (1, True)]:
                log.clear()
                put(u, state + 0xF, "B", 1)
                put(u, flags, "I", 0x1234)
                u.reg_write(SP, STACK)
                for reg, value in [(4, state), (6, flags), (7, rootptr)]:
                    u.reg_write(R + reg, value)
                if quiet:
                    hook = u.hook_add(
                        UC_HOOK_CODE, mask, begin=E + sample + 8, end=E + sample + 8
                    )
                try:
                    if pressed and not quiet:
                        run(u, E + sample, E + 0x197A18)
                        assert not log
                    else:
                        run(u, E + sample, E + 0x197ADC)
                        assert log == [(0x40006000, 0, 0, 0)]
                        assert (
                            get(u, state + 0xF, "B") == 0
                            and get(u, flags, "I") == 0x1214
                        )
                        assert u.reg_read(R) == state
                finally:
                    if quiet:
                        u.hook_del(hook)
        print("Both post-capture button gates matched native no-record continuation")

    pressed = 0
    simulate(u, {0x110AC: button, 0x1C5E00: message}, exercise)


def audio_driver(u):
    """Isolate record construction and its virtual method from playback."""
    events = []
    device, player, recorder = 0x20000, 0x22000, 0x24000

    def spawn(*_):
        events.append(("task", get(u, u.reg_read(SP) + 4, "I") - E))
        return 12

    def output(obj, arg, *_):
        events.append(("output", obj, arg))
        return 0

    def record(obj, arg, *_):
        events.append(("input", obj, arg))
        return 0

    def disable(cpu, pc, size, ctx):
        # R0 is zero at the constructor call. Keep the store to device+8.
        if pc == E + 0x1FCBE0:
            assert cpu.reg_read(R) == 0
            cpu.reg_write(PC, pc + 4)
        else:
            # Test only that no driver method runs, not client completion.
            cpu.reg_write(R, 0)
            cpu.reg_write(PC, cpu.reg_read(LR))

    def exercise():
        for quiet in (False, True):
            events.clear()
            hooks = []
            if quiet:
                for off in (0x1FCBE0, 0x1FCD0C):
                    hooks.append(
                        u.hook_add(UC_HOOK_CODE, disable, begin=E + off, end=E + off)
                    )
            try:
                assert start(u, 0x1FCBA4, device) == device
                vt = get(u, device, "I")
                assert words(u, device + 4, "2I") == (player, 0 if quiet else recorder)
                assert get(u, vt + 0x14, "I") == E + 0x1FCD0C
                assert get(u, vt + 0x24, "I") == E + 0x1FCCD4
                for arg in (0x26000, 0):
                    start(u, 0x1FCD0C, device, arg)
                start(u, 0x1FCCD4, device, 0x27000)
                expected = (
                    []
                    if quiet
                    else [
                        ("task", 0x1FDA0C),
                        ("input", recorder, 0x26000),
                        ("input", recorder, 0),
                    ]
                )
                assert events == expected + [("output", player, 0x27000)], events
            finally:
                for hook in hooks:
                    u.hook_del(hook)
        print("Recorder task and input isolated, output dispatch preserved")

    simulate(
        u,
        {
            0x1FCDFC: lambda *_: player,
            0x2EE50: lambda *_: recorder,
            0x1C5C7C: ok,
            0x4610: ok,
            0x365AC: ok,
            0x3154: spawn,
            0x400C: ok,
            0x1FEE48: ok,
            0x33FDE8: ok,
            0x33D734: ok,
            0x1FDB8C: record,
            0x1FCF3C: output,
        },
        exercise,
    )


def check(fw):
    u = machine(fw)
    prepare(u)
    text = zlib.decompress(fw[0x348A50:0x34D717]).decode("utf-16le").split("\0")
    assert text[0xBC] == "Preview Panorama" and text[0xEA:0xED] == [
        "TV Configuration",
        "NTSC",
        "PAL",
    ]
    assert text[0xAF] == "Remove Red Eyes"
    assert text[0xB4:0xB7] == ["Image Advice", "Image Info", "Record Audio"]
    menus(u)
    u = machine(fw)
    prepare(u)
    background(u)
    capture(u)
    audio_driver(u)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_trim_menu.py existing.fwi")
    check(Path(sys.argv[1]).read_bytes())

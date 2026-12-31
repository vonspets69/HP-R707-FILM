"""Read-only experiments on R707 UI transitions using the existing firmware."""

import sys
from pathlib import Path

from probe_af_ae import LR, E, get, machine, put, start
from probe_analog_display import RW, words
from probe_analog_io import ok, simulate

ROOT, CONFIG, MODE, OSD, STATE, EVENT, WIN, VIEW, DEV, VT, AV, ALERT = range(
    0x10000, 0x1C000, 0x1000
)
OFF, STATUS, ERROR = 0x17F464, 0x196278, 0x17DF68
OFF_ID, LV_ID, STATUS_ID = 0x10000010, 0x10000020, 0x100000BF
PRESS, RELEASE = 0x28000000, 0x20000000
SHORT, IDLE, LATE = 0x40002001, 0x4FFFE000, 0x4FFFF000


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


def states(u):
    log = []

    def record(name, n=1, ret=0):
        def fn(*args):
            log.append((name, *args[:n]))
            return ret

        return fn

    def queue(name):
        def fn(a, b, c, d):
            log.append((name, *words(u, b, "4I")))
            return 0

        return fn

    def timer(a, b, c, d):
        log.append(("timer", get(u, b, "I"), c))
        return 0

    def cancel(a, b, c, d):
        log.append(("cancel", get(u, b, "I")))
        return 0

    def ui(a, b, c, d):
        log.append(("ui", get(u, b + 4, "H")))
        return 0

    services = {
        0x181858: ok,
        0x1817C8: ok,
        0x1A82E4: ok,
        0x1C2290: ok,
        0x1C2044: ok,
        0x2F1AF8: ok,
        0x1BE9D4: ok,
        0x2CCF98: lambda *_: 2,
        0x1760BC: lambda *_: 1,
        0x2CACC0: ok,
        0x2CCC40: ok,
        0x1CB1A8: ok,
        0x1C5EDC: queue("post"),
        0x1C607C: queue("again"),
        0x1BF7A4: timer,
        0x1BF920: cancel,
        0x47E0: ui,
        0x41A8: ok,
        0x1B86D0: ok,
        0x1B87B0: record("buffer", 2),
        0x1BCAA4: record("cleanup"),
        0x1C0FA0: record("video", 2),
        0x1C0DD4: lambda *_: 1,
        0x1C6BD8: record("show", 2),
        0x1C6C84: record("hide", 2),
        0x64B4: record("off"),
        0xC4AC: ok,
    }

    def event(entry, *data):
        log.clear()
        put(u, EVENT, "4I", *data, *([0] * (4 - len(data))))
        start(u, entry, STATE, EVENT)
        assert get(u, EVENT, "I") == (
            PRESS + 2 if entry == STATUS and data[0] == PRESS + 2 else 0
        )
        return log.copy()

    def exercise():
        put(u, ROOT + 0x1CC, "B", 1)
        put(u, ROOT + 0x204, "4I", 15000, 60000, 120000, 0xFFFFFFFF)
        start(u, 0x1B92A4)
        assert log == [("timer", IDLE, 15000), ("cancel", LATE)]

        def post(code):
            return ("post", code, 0, 0, 0)

        assert event(0x17FDAC, IDLE) == [post(OFF_ID), ("timer", LATE, 120000)]
        assert event(OFF, OFF_ID) == [
            ("hide", OSD, 0),
            ("off", 0),
            ("ui", 0x40B1),
            ("hide", OSD, 0),
        ]
        assert event(OFF, IDLE) == [("timer", LATE, 120000)]
        assert event(OFF, LATE) == [post(0x100000F2)]
        put(u, ROOT + 0x1B8, "B", 1)
        assert event(OFF, IDLE) == []
        log.clear()
        start(u, 0x1B92A4)
        assert log == [("timer", IDLE, 60000), ("cancel", LATE)]
        put(u, ROOT + 0x1B8, "B", 0)
        assert event(OFF, PRESS + 1) == [post(0x10000030)]
        assert event(OFF, PRESS + 2) == [post(0x10000042)]
        wake = event(OFF, PRESS + 0x11)
        assert wake == [("video", 1, 0), ("post", STATUS_ID, OFF_ID, PRESS + 0x11, 0)]
        opened = [("ui", 0x40C9), ("video", 1, 0), ("show", OSD, 1)]
        assert event(STATUS, *wake[-1][1:]) == opened
        assert event(STATUS, SHORT) == []  # held
        assert event(STATUS, RELEASE + 0x11) == [("timer", SHORT, 3000)]
        assert event(STATUS, SHORT) == [("ui", 0x40CA), post(OFF_ID)]
        # Synthetic post-shot request without a held button. No automatic timer.
        assert event(STATUS, STATUS_ID, OFF_ID, 0) == opened
        assert get(u, STATE + 12, "I") == 0
        assert event(STATUS, SHORT) == [("ui", 0x40CA), post(OFF_ID)]
        assert event(STATUS, STATUS_ID, OFF_ID, 0) == opened
        assert event(STATUS, PRESS + 1) == [
            ("cancel", SHORT),
            post(OFF_ID),
            ("again", PRESS + 1, 0, 0, 0),
        ]
        assert event(STATUS, PRESS + 2) == []  # unconsumed here
        assert event(STATUS, 0x40008000, 0) == [
            ("cancel", SHORT),
            ("post", 0x100000F3, 0x100000F2, 0x20, 0),
        ]
        assert event(STATUS, 0x40008000, 1) == [("ui", 0x405F)]
        assert event(ERROR, 0x100000F3, OFF_ID, 0x2F, 0) == [
            ("hide", OSD, 0),
            ("ui", 0x40B1),
            ("ui", 0x409A),
            ("video", 1, 0),
            ("show", OSD, 1),
            ("timer", 0x400010F3, 2000),
        ]
        assert get(u, CONFIG + 0x2D4, "I") == 0x2F
        assert event(ERROR, 0x400010F3) == [("ui", 0x409C), post(OFF_ID)]
        print(
            "Idle, later timer, S1/S2, status, release, timeout and error dispatch OK"
        )

        # Replay the same synthetic preview buffer through two different states.
        cap = 0x20000
        put(u, cap + 0x20, "I", 0x21000)
        put(u, 0x2100C, "II", 0x22000, 0x23000)
        u.mem_write(STATE, bytes(0x40))
        put(u, STATE + 8, "I", cap)
        review = [
            ("video", 1, 0x22000),
            ("show", OSD, 1),
            ("timer", 0x40004040, 1000),
            ("timer", 0x40003040, 4000),
        ]
        assert event(0x197128, 0x40002040, 0x22000) == review
        for live in (0, 1):
            u.mem_write(STATE, bytes(0x40))
            assert event(0x1981E8, 0x1000004F, live, cap, 0) == []
            assert event(0x1981E8, 0x40002040, 0x22000) == review
            assert event(0x1981E8, 0x4000C000) == []
            put(u, cap + 0x30, "I", 0x1F000)
            assert event(0x1981E8, 0x40003040) == [
                ("buffer", 0x1F000, 3),
                ("cleanup", cap),
                ("hide", OSD, 0),
                post(LV_ID if live else OFF_ID),
            ]
            assert get(u, cap + 0x30, "I") == 0
        print(
            "StillS2 and InstantReview preview paths, cleanup before Off / Live View OK"
        )

    simulate(u, services, exercise)


def windows(u):
    log = []

    def create(a, b, c, d):
        assert a == 0 and b == WIN + 12 and c == CONFIG
        log.append("new")
        return VIEW

    def drop(parent, child, *_):
        assert parent == WIN
        log.append(("drop", child))
        return 0

    def virtual(a, b, c, d):
        site = u.reg_read(LR) - E - 4
        if a == WIN:
            log.append(("attach", b) if c == 1 and site != 0x2407A4 else ("draw", site))
        elif a == ALERT:
            log.append(("warning", get(u, b, "H")))
        elif a != DEV:
            raise AssertionError((a, b, c, site))
        return 0

    def special(a, b, c, d):
        assert a == WIN and b == CONFIG
        put(u, WIN + 0x88, "I", ALERT)
        log.append("special")
        return 0

    services = {
        0x41A8: ok,
        0x423C: ok,
        0x56138: virtual,
        0x255158: create,
        0x234AEC: drop,
        0x22C964: ok,
        0x22D9E0: ok,
        0x228868: ok,
        0x2400D0: special,
    }

    def send(command, code=0):
        log.clear()
        put(u, CONFIG + 0x2D4, "I", code)
        put(u, EVENT, "H14xI", command, CONFIG)
        start(u, 0x23D13C, WIN, EVENT)
        return log.copy()

    def exercise():
        opened = ["new", ("attach", VIEW)]
        assert send(0x40C9) == opened
        assert get(u, WIN + 0x74, "I") == VIEW
        assert send(0x40C9) == [("drop", VIEW), *opened]
        assert send(0x40CA) == [("drop", VIEW)]
        assert get(u, WIN + 0x74, "I") == 0
        assert send(0x40C9) == opened
        assert send(0x40B1) == [("drop", VIEW), ("draw", 0x2407A4)]
        assert get(u, WIN + 0x74, "I") == 0
        put(u, WIN + 0xC0, "I", ALERT)
        assert send(0x409A, 0x2F) == [("warning", 0x409A), ("attach", ALERT)]
        for code in (1, 0x1B, 0x2D):
            assert send(0x409A, code) == ["special", ("warning", 0x409A)]
        print("Status child create, replace, close, clear and both warning routes OK")

    simulate(u, services, exercise)


def power(u):
    driver = 0x27000
    put(u, 0x8349EEC, "I", driver)
    put(u, ROOT + 0x1C4, "I", 0x28000)
    put(u, 0x2800C, "I", 0x28100)
    put(u, 0x28100, "I", VT)
    put(u, OSD + 0x5C, "I", 1)
    put(u, OSD + 0x3C, "I", 0x8400000)
    put(u, OSD + 0x44, "I", 384)
    put(u, OSD + 0x4C, "HH", 358, 262)
    calls = []

    def driver_on(a, *_):
        assert a == AV and words(u, AV + 0x14, "2H") == (320, 240)
        assert get(u, AV + 0x28, "I") == 4
        calls.append("on")
        put(u, driver + 0x34, "I", 1)
        return 0

    def driver_off(a, *_):
        assert a == 0
        calls.append("off")
        put(u, driver + 0x34, "I", 0)
        return 0

    def visible():
        return get(u, 0x30684, "H") & 1, get(u, OSD + 0x60, "B"), get(u, 0x834D27C, "B")

    services = {
        0x5474: lambda *_: 358,
        0x54EC: lambda *_: 240,
        0x5564: ok,
        0x55DC: ok,
        0x56138: ok,
        0x4E98: driver_on,
        0x64B4: driver_off,
        0x405C + 0x14C: ok,
        0x40F0 + 0x14C: ok,
        0xC4AC: ok,
        0x1BFC88: ok,
        0x1C2290: ok,
        0x1C2044: ok,
        0x2F1AF8: ok,
        0x1A82E4: ok,
    }

    def exercise():
        for _ in range(2):
            assert visible() == (0, 0, 0)
            put(u, EVENT, "4I", STATUS_ID, OFF_ID, 0, 0)
            start(u, STATUS, STATE, EVENT)
            assert visible() == (1, 1, 1)
            put(u, EVENT, "4I", OFF_ID, 0, 0, 0)
            start(u, OFF, STATE, EVENT)
            assert visible() == (0, 0, 0)
        assert calls == ["on", "off"] * 2
        print(
            "Two status/DisplayOff cycles, video driver stub and simulated OSD bit OK"
        )

    simulate(u, services, exercise)


def timers(u):
    """Use HP's actual timer manager with a simulated 100 Hz clock and OS queue."""
    table = 0x24000
    now = 1000
    sent = []

    def deliver(queue, msg, *_):
        assert queue == ROOT + 0x144
        sent.append(words(u, msg, "4I"))
        return 0

    def add(code, ms, tag=0):
        put(u, EVENT, "4I", code, tag, 0, 0)
        return start(u, 0x1BF7A4, table, EVENT, ms)

    def exercise():
        nonlocal now
        assert add(LATE, 120000)
        assert add(SHORT, 2000, 7)
        assert words(u, table + 0x80, "2I") == (1200, 13000)
        now = 1199
        assert start(u, 0x1BF9CC, table) == 0 and not sent
        now = 1200
        assert start(u, 0x1BF9CC, table) == 1 and sent == [(SHORT, 7, 0, 0)]
        assert get(u, table, "I") == LATE
        assert add(SHORT, 2000, 8)
        start(u, 0x1BF920, table, EVENT)
        now += 201
        assert start(u, 0x1BF9CC, table) == 0 and len(sent) == 1
        assert get(u, table, "I") == LATE
        # Simulated full table. An earlier insert can displace an existing timer.
        for n in range(7):
            assert add(0x700 + n, 3000 + 100 * n)
        assert add(SHORT, 2000)
        ids = [get(u, table + i * 16, "I") for i in range(8)]
        assert ids == [SHORT, *range(0x700, 0x707)]
        print("2000 ms timeout, cancellation, full-table displacement OK")

    simulate(
        u,
        {
            0x41A8: ok,
            0x423C: ok,
            0x2F1C: lambda *_: now,
            0x280B4 + 0x14C: lambda *_: 100,
            0x1C5E00: deliver,
        },
        exercise,
    )


def check(fw):
    for case in (states, windows, power, timers):
        u = machine(fw)
        prepare(u)
        case(u)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_analog_ui.py path/to/image.fwi")
    check(Path(sys.argv[1]).read_bytes())

"""Offline HP Share, tab and Help experiments on unmodified v7 and v8.1."""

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
from probe_analog_display import words
from probe_analog_fast import CAP, FLAGS, IR, REVIEW
from probe_analog_io import ok, simulate
from probe_analog_ui import (
    CONFIG,
    EVENT,
    LV_ID,
    OFF,
    OFF_ID,
    PRESS,
    RELEASE,
    ROOT,
    STATE,
    STATUS,
    STATUS_ID,
    WIN,
    prepare,
)

LABELS = (
    "Mode   On",
    "Film   Velvia 100",
    "Frames   24",
    "Strength   100%",
    "WB Shift   Zero",
    "Grain   Off",
    "Vignette   Off",
    "Date Stamp   HP",
    "Recipes   C1/C2",
    "Live Preview   Off",
    "Bracket   Off",
    "Rewind...",
    "EXIT",
)


def buttons(u):
    events = []

    def post(a, b, *_):
        events.append(words(u, b, "4I"))
        return 0

    services = dict.fromkeys(
        [
            0x1B92A4,
            0x181858,
            0x1817C8,
            0x1A82E4,
            0x1C2044,
            0x1C2290,
            0x1BFC88,
            0x1C0FA0,
            0x1C6BD8,
            0x1BF920,
            0x1BCAA4,
            0x2CCC40,
            0x2CACC0,
            0x1CB1A8,
            0x1BE9D4,
            0x2F1AF8,
            0x47E0,
            0x41A8,
        ],
        ok,
    )
    services[0x1C5E00] = services[0x1C5EDC] = post
    opened = []

    def open_tab(win, config, tab, _):
        opened.append((win, config, tab))
        return 0

    services.update({0x423C: ok, 0x56138: ok, 0x240574: ok, 0x23F640: open_tab})

    def fire(entry, *data):
        put(u, EVENT, "4I", *data, *([0] * (4 - len(data))))
        start(u, entry, STATE, EVENT)
        return get(u, EVENT, "I")

    def exercise():
        put(u, ROOT + 0x1FC, "B", 1)
        put(u, ROOT + 0x1B4, "I", 0x21000)
        for key in (6, 41, 43, 44, 5, 8, 7):
            events.clear()
            for e in (1, 0):
                start(u, 0x1B93EC, key, e)
            assert events == [(x + key, 0, 0, 0) for x in (PRESS, RELEASE)]
        for entry, ret in (
            (OFF, OFF_ID),
            (0x17FDAC, LV_ID),
            (REVIEW, OFF_ID),
            (STATUS, OFF_ID),
            (0x18EDD0, 0x10000050),
        ):
            u.mem_write(STATE, bytes(64))
            if entry == REVIEW:
                put(u, FLAGS, "I", 6)
                fire(REVIEW, IR, 0, CAP, 0)
            if entry == STATUS:
                fire(STATUS, STATUS_ID, OFF_ID, 0)
            events.clear()
            assert fire(entry, PRESS + 6) == 0
            assert events == [(0x10000060, 0xB3, ret, 0)]
        # Separate UI command injection, not a simulation of the whole RTOS.
        put(u, EVENT, "H", 0x40A4)
        put(u, EVENT + 16, "I", CONFIG)
        start(u, 0x23D13C, WIN, EVENT)
        assert opened == [(WIN, CONFIG, 2)]
        print("Five Share requests and main window command to tab 2 OK")

    simulate(u, services, exercise)


def tabs(u):
    area = 0x20000
    events = []
    freed = []
    drawn = []
    actions = []
    labels = LABELS

    def release(p, *_):
        freed.append(p)
        return 0

    def alloc(size, *_):
        nonlocal area
        p = area
        area += (size + 3) & ~3
        assert area < 0x23000
        return p

    def send(a, b, *_):
        events.append(b)
        return 0

    title = 0x23000
    u.mem_write(title, ("FUJIFILM Analog Mode" + chr(0)).encode("utf-16le"))

    def draw(win, xy, text, color):
        assert win == WIN and get(u, color, "B") == 140
        drawn.append(text)
        return 0

    def header(a, b, c, d):
        if u.reg_read(LR) == E + 0x262340:
            assert d == title and words(u, get(u, u.reg_read(SP), "I"), "2B") == (
                140,
                0xA7 + 6,
            )
            drawn.append(title)
        return 0

    def lookup(i, *_):
        assert i == 0x41 and u.reg_read(LR) == E + 0x262258
        return title

    services = {
        0x2EE50: alloc,
        0x2ED90: alloc,
        0x22BD84: ok,
        0x22C964: ok,
        0x228868: send,
        0x2514A0: ok,
        0x251D14: ok,
        0x262C90: ok,
        0x2EDD8: release,
        0x2ED40: release,
        0x26C45C: ok,
        0x282F64: lookup,
        0x26CBD4: draw,
        0x56138: header,
        0x252090: ok,
        0x25197C: ok,
    }

    def exercise():
        share = start(u, 0x260BBC, 0, 2, CONFIG)
        help_tab = start(u, 0x260BBC, 0, 4, CONFIG)
        assert get(u, share + 28, "I") == 0x41 and get(u, share + 40, "B") == 0xA7
        stock = words(u, get(u, share, "I"), "3I")
        assert [get(u, x + 24, "H") for x in stock] == [0xBD, 0xBF, 0x3D]
        assert words(u, help_tab + 28, "2I") == (0x43, 15)
        put(u, WIN + 0x108, "5I", 0x22000, 0x22040, share, 0x220C0, help_tab)

        def key(code, cmd=0x20):
            put(u, EVENT, "HH", cmd, code)
            put(u, EVENT + 16, "I", CONFIG)
            events.clear()
            start(u, 0x263DA0, WIN, EVENT)
            return words(u, WIN + 0xFC, "3i")

        for cmd in (0x4050, 0x40A4):
            put(u, WIN + 0xFC, "3i", 0, -1, 0)
            assert key(0, cmd) == (2, -1, 0) and events == [0x64, 0x6B]
        put(u, WIN + 0xFC, "3i", 0, -1, 0)
        assert key(0x260)[0] == 4
        # Independent tab, own table, own rows. No HP destination data.
        tab = alloc(0x34)
        ptrs = alloc(4 * len(labels))
        u.mem_write(tab, bytes(u.mem_read(share, 0x34)))
        put(u, tab, "I", ptrs)
        put(u, tab + 32, "I", len(labels))
        put(u, tab + 0x30, "I", 0)
        put(u, WIN + 0x110, "I", tab)
        rows = []
        for i, label in enumerate(labels):
            text = 0x27000 + 64 * i
            u.mem_write(text, (label + "\\0").encode("utf-16le"))
            p = start(
                u, 0x26004C, 0, *words(u, stock[2] + 8, "4I"), 0, text, 0, 0, 0, 0
            )
            assert p and get(u, p + 28, "I") == text
            rows.append(p)
            put(u, ptrs + 4 * i, "I", p)

        # Simulate the alternate dispatch and four-tab wrap only in Unicorn.
        def intercept(cpu, pc, size, data):
            loc = pc - E
            if loc == 0x264590:
                actions.append(get(u, WIN + 0x100, "i"))
                cpu.reg_write(PC, E + 0x264944)
            elif loc == 0x26422C and cpu.reg_read(R + 2) == 4:
                cpu.reg_write(R + 2, 3 if get(u, WIN + 0xFC, "I") == 0 else 0)

        hooks = [
            u.hook_add(UC_HOOK_CODE, intercept, begin=E + x, end=E + x)
            for x in (0x264590, 0x26422C)
        ]
        try:
            put(u, WIN + 0xFC, "3i", 0, -1, 0)
            for code, order in [(0x261, [1, 2, 3, 0]), (0x260, [3, 2, 1, 0])]:
                assert [key(code)[0] for _ in order] == order
            assert key(0, 0x4050) == (2, -1, 0)
            for i in range(len(rows)):
                t, row, top = key(0x25F)
                assert t == 2 and row == i and top <= row < top + 5
                drawn.clear()
                start(u, 0x26217C, tab, WIN, WIN + 12, 2, row, top, 0)
                assert drawn == [
                    title,
                    *[get(u, p + 28, "I") for p in rows[top : top + 5]],
                ], (i, top, drawn)
                key(13)
                assert actions == list(range(i + 1)) and not events
            assert key(0x25F) == (2, -1, 0)
            assert [key(0x25E)[1] for _ in rows] == list(reversed(range(len(rows))))
        finally:
            for h in hooks:
                u.hook_del(h)
        start(u, 0x261EDC, tab, 3)
        assert freed == [*rows, ptrs, tab]
        print(
            "HP tab 2, palette base A7, 13 simulated Analog rows, 5-row viewport, OK, wrap and release OK"
        )

    simulate(u, services, exercise)


def lists(u):
    token = 0x23000
    u.mem_write(token, "Help...\0".encode("utf-16le"))
    created = []

    def create(a, b, c, d):
        created.append(c)
        return 0x21000 + 64 * len(created)

    def exercise():
        with_help = {
            0x67: 7,
            0x68: 5,
            0x69: 4,
            0x6A: 8,
            0x6D: 4,
            0x6E: 17,
            0x6F: 10,
            0x72: 4,
            0x73: 4,
            0x74: 4,
            0x76: 5,
            0x77: 4,
        }
        without_help = {0x40: 9, 0x43: 2, 0x45: 2, 0x47: 3, 0x4B: 2, 0x75: 2, 0x78: 3}
        for list_id, count in (with_help | without_help).items():
            u.reg_write(SP, STACK)
            u.reg_write(R + 4, WIN)
            u.reg_write(R + 5, 1)
            u.reg_write(R + 6, 0)
            u.reg_write(R + 9, 0)
            put(u, STACK + 4, "I", list_id)
            u.ctl_remove_cache(E + 0x285644, E + 0x285648)
            run(u, E + 0x2844A0, E + 0x285644)
            arr = words(u, u.reg_read(R + 1), f"{count + 1}I")
            assert all(arr[:-1]) and arr[-1] == 0
            # Localized token for stock lists. Color has a private table.
            if list_id == 0x6E:
                assert bytes(u.mem_read(arr[-2], 16)) == "Help...\0".encode("utf-16le")
            elif list_id in without_help:
                assert token not in arr
                continue
            else:
                assert arr[-2] == token and token not in arr[:-2]
            if list_id in (0x6A, 0x6E):
                label = "5MP RAW + JPEG" if list_id == 0x6A else "PRO Neg. Std"
                assert (
                    bytes(u.mem_read(arr[-3], 2 * len(label))).decode("utf-16le")
                    == label
                )
            # Model a shorter list in private RAM, never change the shared table.
            for keep in (count, count - 1):
                put(u, 0x20000, f"{keep + 1}I", *arr[:keep], 0)
                created.clear()
                start(u, 0x285A7C, WIN, 0x20000, 0, 10, 64, 0)
                assert (
                    created == list(arr[:keep]) and get(u, WIN + 0x7E, "H") == keep - 1
                )
        print(
            "12 lists shortened, 7 unrelated lists identified, Color and RAW rows preserved"
        )

    simulate(
        u,
        {
            0x282F64: lambda i, *_: token if i == 0x45 else token + 64 + 4 * i,
            0x28615C: create,
            0x56138: ok,
        },
        exercise,
    )


def check(fw):
    strings = zlib.decompress(fw[0x348A50:0x34D717]).decode("utf-16le").split("\0")
    assert strings[0x3F:0x44] == [
        "Capture Menu",
        "Playback Menu",
        "HP Instant Share Menu",
        "Setup Menu",
        "Help Menu",
    ]
    assert strings[0x45] == "Help..."
    for case in (buttons, tabs, lists):
        u = machine(fw)
        prepare(u)
        case(u)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -B tests/probe_analog_menu.py path/to/image.fwi"
        )
    check(Path(sys.argv[1]).read_bytes())

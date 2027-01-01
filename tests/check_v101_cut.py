"""Exercise the actual removal patches in ARM emulation without file/device writes."""

import sys
from hashlib import sha256
from pathlib import Path

from probe_af_ae import IMAGES, SP, STACK, E, R, get, machine, put, run, start
from probe_analog_display import RW, words
from probe_analog_io import ok, simulate
from probe_analog_ui import CONFIG, EVENT, PRESS, RELEASE, ROOT, WIN, prepare
from v9_cut import EMPTY_ONE, EMPTY_PAIR, REDIRECT, apply, word
from v9_usb_test import background, direct_print, transport


def dispatch(u):
    for entry, register in ((0x1BCFAC, 5), (0x1BD12C, 10)):
        for state in range(256):
            event = (0x10000000 + state, 17, 18, 19)
            put(u, EVENT, "4I", *event)
            u.reg_write(R, event[0])
            u.reg_write(R + register, EVENT)
            u.reg_write(R + 12, 0x55AA)
            run(u, E + entry, E + entry + 4)
            assert u.reg_read(R + 1) == REDIRECT.get(state, state)
            assert u.reg_read(R + 12) == 0x55AA
            expected = (
                (0x10000000 + REDIRECT[state], 0, 0, 0) if state in REDIRECT else event
            )
            assert words(u, EVENT, "4I") == expected, (
                state,
                expected,
                words(u, EVENT, "4I"),
            )
    print("Both event routes, 256 states each OK")


def startup(u):
    tasks = []

    def register(*_):
        tasks.append(1)
        return 0

    def exercise():
        put(u, ROOT + 8, "I", 0xDEADBEEF)
        put(u, ROOT + 0x21D, "B", 0)
        start(u, 0x1BF0D0)
        assert not get(u, ROOT + 8, "I")
        assert get(u, ROOT + 0x21D, "B") == 1
        assert tasks == [1]
        for addr in (*EMPTY_ONE, *EMPTY_PAIR):
            put(u, EVENT, "3I", 17, 18, 19)
            assert not start(u, addr, EVENT, EVENT + 4, 0)
            assert words(u, EVENT, "3I") == (0, 0 if addr in EMPTY_PAIR else 18, 19)

    simulate(u, {0x20197C: register}, exercise)
    print("VideoWrite skipped, subsequent init and empty mark counts OK")


def keys(u):
    events = []

    seen = []

    def post(a, b, *_):
        if get(u, b, "I") >> 24 == 0x10:
            seen.append(words(u, b, "4I"))
        else:
            events.append(get(u, b, "I"))
        return 0

    def exercise():
        put(u, ROOT + 0x1FC, "B", 1)
        put(u, ROOT + 0x1B4, "I", 0x21000)
        for key in (5, 6, 7, 8, 21, 22, 26, 27, 41, 43, 44, 46):
            events.clear()
            for value in (1, 0):
                start(u, 0x1B93EC, key, value)
            assert events == (
                [] if key in (41, 43, 44, 46) else [PRESS + key, RELEASE + key]
            ), (
                key,
                events,
            )
            if key == 26:
                # The dock has one transfer/print button. Feed the original
                # press through the real Docked handler for all cable states.
                for flags in range(8):
                    seen.clear()
                    put(u, 0x21008, "I", flags)
                    put(u, EVENT, "4I", events[0], 0, 0, 0)
                    simulate(
                        u,
                        {0x1A83CC: ok, 0x1E290: ok},
                        lambda: start(u, 0x17CD24, 0x21000, EVENT),
                    )
                    expected = (
                        [(0x100000D0, 0x100000E0, 0, 0)] if flags & 3 == 3 else []
                    )
                    assert seen == expected, (flags, seen)

    simulate(
        u, {0x1C5EDC: post, 0x1C607C: post, 0x1C5E00: post, 0x1B92A4: ok}, exercise
    )
    print("Dock button 26 reaches PCConnect with USB, no print job in 8 cable states")


def menus(u, fw, analog_first=False):
    def exercise():
        # Provide empty tabs to check header navigation only.
        u.mem_write(0x22000, bytes(0x100))
        put(u, WIN + 0x108, "5I", 0x22000, 0x22040, 0x22080, 0x220C0, 0)
        put(u, WIN + 0xFC, "3i", 0, -1, 0)
        orders = ((0x261,(1,3,2,0)),(0x260,(2,3,1,0))) if analog_first else ((0x261,(1,2,3,0)),(0x260,(3,2,1,0)))
        for key, order in orders:
            for expected in order:
                put(u, EVENT, "HH", 0x20, key)
                put(u, EVENT + 16, "I", CONFIG)
                start(u, 0x263DA0, WIN, EVENT)
                assert get(u, WIN + 0xFC, "I") == expected
        start(u, 0x263A30, WIN, CONFIG, 4, 14, 0)
        assert words(u, WIN + 0xFC, "2i") == (0, -1)
        counts = {
            0x67: 6,
            0x68: 4,
            0x69: 3,
            0x6A: 7,
            0x6D: 3,
            0x6E: 3,
            0x6F: 8 if word(fw, 0x285424) != 0xEBFFF6CE else 9,
            0x72: 3,
            0x73: 3,
            0x74: 3,
            0x76: 4,
            0x77: 3,
            0x40: 9,
            0x43: 2,
            0x45: 2,
            0x47: 3,
            0x4B: 2,
            0x75: 2,
            0x78: 3,
        }
        for list_id, count in counts.items():
            u.reg_write(SP, STACK)
            u.reg_write(R + 4, WIN)
            u.reg_write(R + 5, 1)
            u.reg_write(R + 6, 0)
            u.reg_write(R + 9, 0)
            put(u, STACK + 4, "I", list_id)
            u.ctl_remove_cache(E + 0x285644, E + 0x285648)
            run(u, E + 0x2844A0, E + 0x285644)
            arr = words(u, u.reg_read(R + 1), f"{count + 1}I")
            assert all(arr[:-1]) and not arr[-1] and 0x23000 not in arr, (
                hex(list_id),
                arr,
            )
            if list_id in (0x6A, 0x6E):
                label = "5MP RAW + JPEG" if list_id == 0x6A else "Sepia"
                assert (
                    bytes(u.mem_read(arr[-2], len(label) * 2)).decode("utf-16le")
                    == label
                )
            put(u, 0x20000, f"{count + 1}I", *arr)
            created.clear()
            start(u, 0x285A7C, WIN, 0x20000, 0, 10, 64, 0)
            assert created == list(arr[:-1]) and get(u, WIN + 0x7E, "H") == count - 1

    created = []

    def create(a, b, label, d):
        created.append(label)
        return 0x21000 + 64 * len(created)

    services = dict.fromkeys(
        [
            0x22BD84,
            0x22C964,
            0x228868,
            0x2514A0,
            0x251D14,
            0x262C90,
            0x26C45C,
            0x56138,
            0x252090,
            0x25197C,
        ],
        ok,
    )
    services.update(
        {
            0x282F64: lambda i, *_: 0x23000 if i == 0x45 else 0x23040 + 4 * i,
            0x28615C: create,
        }
    )
    simulate(u, services, exercise)
    print(
        "Four tabs both directions, saved Help recovery, 12 shortened lists, 7 retained lists OK"
    )


def check(fw, analog_first=False):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    digest = sha256(fw).hexdigest()
    IMAGES[digest] = "v9 removal test"
    try:
        u = machine(bytes(fw))
        prepare(u)
        u.mem_protect(0x8367000, 0x2000, RW)
        direct_print(u, True, patched=True)
        background(u, True, patched=True)
        transport(u, True, patched=True)
        dispatch(u)
        keys(u)
        startup(u)
        menus(u, fw, analog_first)
    finally:
        IMAGES.pop(digest, None)


if __name__ == "__main__":
    from build_v9 import load_base
    from v9_trim import apply as trim

    fw = bytearray(load_base(Path(sys.argv[1])))
    trim(fw)
    print(apply(fw))
    check(fw)

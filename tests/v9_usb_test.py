"""Read-only experiments on USB, print and Share paths of existing HP firmware."""

import struct
import sys
from pathlib import Path

from probe_af_ae import PC, SP, STACK, UC_HOOK_CODE, E, R, get, machine, put, run, start
from probe_analog_display import RW, words
from probe_analog_io import ok, simulate
from probe_analog_ui import (
    CONFIG,
    EVENT,
    LV_ID,
    OFF,
    PRESS,
    RELEASE,
    ROOT,
    STATE,
    STATUS,
    prepare,
)

USB, DEV, MSG, DATA, ACK, FM = 0x8367F3C, 0x20000, 0x21000, 0x22000, 0x23000, 0x24000


def direct_print(u, quiet, *, patched=False):
    tasks = []
    job = 0x27000

    def task(*_):
        entry, obj = words(u, u.reg_read(SP) + 4, "II")
        tasks.append((entry - E, obj))
        return 12

    def skip(cpu, pc, size, data):
        cpu.reg_write(PC, E + 0x1BEFB8)

    def exercise():
        put(u, MSG, "I", CONFIG)
        put(u, CONFIG + 0x1C8, "I", FM)
        put(u, CONFIG + 0x1E8, "I", 0)
        u.reg_write(SP, STACK)
        u.reg_write(R + 5, MSG)
        site = E + 0x1BEF94
        hook = (
            u.hook_add(UC_HOOK_CODE, skip, begin=site, end=site)
            if quiet and not patched
            else None
        )
        try:
            run(u, site, E + 0x1BEFC0)
        finally:
            if hook is not None:
                u.hook_del(hook)
        assert u.reg_read(R) == FM
        assert tasks == ([] if quiet else [(0x2A8694, job)])
        assert get(u, CONFIG + 0x1E8, "I") == (0 if quiet else job)
        assert get(u, 0x83676DC, "I") == (0 if quiet else E + 0x1BBE48)
        assert get(u, 0x83676E4, "B") == int(not quiet)
        print("Direct Print DPJob and callback", "skipped" if quiet else "registered")

    simulate(
        u,
        {
            0x400C: lambda *_: 10,
            0x427C: lambda *_: 1,
            0x2EE50: lambda *_: job,
            0x4610: lambda *_: 11,
            0x4910: lambda *_: 1,
            0x367DC: ok,
            0x3154: task,
            0x3494: lambda *_: 1,
            0x33B4: ok,
        },
        exercise,
    )


def ptp(u, quiet, *, patched=False):
    sent = []
    closed = []
    errors = []
    pos = 0
    data = b""
    tasks = []
    counts = []

    def task(*_):
        tasks.append(get(u, u.reg_read(SP) + 4, "I") - E)
        return 12

    def count(fm, parent, out, drive):
        assert (fm, parent, drive) == (FM, 0, 65)
        put(u, out, "I", 2)
        return 0

    def handles(fm, parent, size, out):
        assert (fm, parent, size) == (FM, 0, 2)
        put(u, out, "II", 55, 57)
        put(u, get(u, u.reg_read(SP), "I"), "I", 2)
        return 0

    def path(fm, record, buf, out):
        assert (fm, record) == (FM, 0x1234)
        u.mem_write(buf, b"A:\\DCIM\\100HP707\\TEST.JPG\0")
        put(u, get(u, u.reg_read(SP), "I"), "I", len(data))
        return 0

    def read(fd, addr, n, _):
        nonlocal pos
        assert fd == 7
        part = data[pos : pos + n]
        u.mem_write(addr, part)
        pos += len(part)
        return len(part)

    def send(a, dev, seq, n):
        assert dev == DEV
        buf = get(u, u.reg_read(SP), "I")
        assert buf == DATA
        sent.append(bytes(u.mem_read(buf, n)))
        return 1

    def exercise():
        nonlocal data, pos
        # Compare HP's two existing USBStill classes including task setup.
        if patched:
            for entry in (0x1C0D84, 0x2FED90):
                u.reg_write(SP, STACK)
                u.reg_write(R, DEV)
                run(u, E + entry, E + entry + 4)
                assert u.reg_read(R) == DEV
                assert get(u, DEV + 8, "I") == E + 0x17140C
        else:
            assert start(u, 0x306DA4 if quiet else 0x303930, DEV) == DEV
        table = get(u, DEV + 8, "I")
        assert table == E + (0x17140C if quiet else 0x171260)

        def method(slot):
            return get(u, table + slot, "I") - E

        put(u, USB + 0x110, "I", 1)
        put(u, USB + 0x1CC, "I", 0x2003)
        assert not start(u, method(0x1C), DEV, 0x26000, FM)
        assert tasks == [0x311D44 if quiet else 0x303AE0]
        assert words(u, DEV + 0x14, "HH") == (0x6B02, 0x03F0)
        assert get(u, USB, "I") == FM
        assert get(u, USB + 0x110, "I") == int(not quiet)
        start(u, method(0xAC), DEV)
        assert get(u, USB + 0x110, "I") == int(not quiet)
        assert get(u, USB + 0x1CC, "I") == (0 if quiet else 0x2003)
        put(u, USB + 0x5C, "II", 512, DATA)
        put(u, MSG, "IHHIIII", 24, 1, 0x1006, 23, 0x410001, 0, 0xFFFFFFFF)
        start(u, 0x309E98, DEV, MSG)
        ids = [55, 57] if quiet else [55, 57, 0x2003]
        assert counts == [(len(ids), 0x2001)], counts
        put(u, MSG + 6, "H", 0x1007)
        start(u, 0x30A54C, DEV, 0, 65, MSG)
        assert sent == [
            struct.pack("<IHHII", 16 + 4 * len(ids), 2, 0x1007, 23, len(ids))
            + struct.pack(f"<{len(ids)}I", *ids)
        ], sent
        u.mem_write(0x83684DC, b"HDISCVRY.DPS\0")
        put(u, 0x8367F48, "H", 0x3002)
        assert start(u, method(0xBC), DEV) == int(not quiet)
        assert get(u, 0x8367E30, "I") == int(not quiet)
        print("USBStill task, reset, object count, handles and host discovery OK")
        if quiet:
            for slot, old, new in [
                (0x94, 0x306920, 0x312014),
                (0x9C, 0x306AC0, 0x31202C),
                (0xA4, 0x306464, 0x312044),
                (0xB4, 0x3051A4, 0x31205C),
                (0xBC, 0x304BA0, 0x31176C),
            ]:
                assert get(u, E + 0x171260 + slot, "I") == E + old
                assert method(slot) == new
                if slot != 0xBC:
                    for handle in (0x2003, 0x2005, 0x2008):
                        assert not start(u, new, DEV, handle, 23, 0)
        put(u, USB + 0xE0, "I", 1)
        for size in (117, 500, 501, 2049):
            sent.clear()
            closed.clear()
            pos = 0
            data = b"\xff\xd8" + bytes(i & 255 for i in range(size - 4)) + b"\xff\xd9"
            put(u, MSG, "IHHII", 16, 1, 0x1009, 23, 55)
            start(u, 0x30CEDC, DEV, MSG)
            while get(u, USB + 0x16C, "I"):
                assert len(sent) < 9
                put(u, ACK + 16, "I", get(u, DEV + 16, "I"))
                start(u, 0x30FC00, DEV, ACK)

            assert (
                b"".join(sent) == struct.pack("<IHHI", size + 12, 2, 0x1009, 23) + data
            )
            assert closed == [7] and not errors
            assert len(sent) == (size + 12 + 511) // 512
        sent.clear()
        closed.clear()
        put(u, MSG + 12, "I", 56)
        start(u, 0x30CEDC, DEV, MSG)
        assert errors == [0x2009] and not sent and not closed
        if quiet:
            for handle in (0x2003, 0x2005, 0x2008):
                put(u, MSG + 12, "I", handle)
                start(u, 0x30CEDC, DEV, MSG)
            assert errors == [0x2009] * 4 and not sent and not closed
        print("PTP GetObject data, chunking and invalid handle OK")

    simulate(
        u,
        {
            0x3070D0: ok,
            0x2FF208: ok,
            0x3279C: ok,
            0x4610: lambda *_: 11,
            0x4910: lambda *_: 1,
            0x366EC: ok,
            0x366D8: ok,
            0x3154: task,
            0x3494: lambda *_: 1,
            0x33B4: ok,
            0x1D2730: count,
            0x1D2C14: handles,
            0x3108D0: lambda dev, n, status, _: counts.append((n, status)) or 0,
            0x310A04: ok,
            0x305020: ok,
            0x1D29FC: lambda a, b, *_: 0x1234 if b == 55 else 0,
            0x1D2B2C: path,
            0x15DCC: lambda *_: 7,
            0x15E64: read,
            0x16008: lambda a, *_: closed.append(a) or 0,
            0x2FF2FC: send,
            0x3107B0: lambda a, b, *_: errors.append(b) or 0,
        },
        exercise,
    )


def mass_storage(u):
    sent = []

    def blocks(obj, lba, count, buf):
        assert obj == FM and lba == 0x1234 and buf == DATA
        u.mem_write(buf, source[: count * 512])
        return 0

    def send(a, dev, seq, n):
        assert dev == DEV
        buf = get(u, u.reg_read(SP), "I")
        sent.append(bytes(u.mem_read(buf, n)))
        return 1

    source = bytes((i * 3 + i // 512) & 255 for i in range(4096))

    def exercise():
        for n in (1, 3, 8):
            sent.clear()
            put(u, DEV + 0x139, "B", 1)
            put(u, DEV + 0x324, "I", FM)
            put(u, FM + 0x810, "I", 0x25000)
            put(u, DEV + 0xC0, "I", 512 * n)
            u.mem_write(DEV + 0xC7, struct.pack(">BBIBHB", 0x28, 0, 0x1234, 0, n, 0))
            start(u, 0x300FE4, DEV)
            assert sent == [source[: 512 * n]]
        print("Disk Drive READ(10) 1/3/8 sectors OK")

    simulate(
        u,
        {
            0x2F1C: ok,
            0x300BA4: ok,
            0xFEE8: lambda *_: DATA,
            0x56138: blocks,
            0x2FF2FC: send,
        },
        exercise,
    )


def background(u, quiet, *, patched=False):
    log = []

    def record(name, value=0):
        def fn(*_):
            log.append(name)
            return value

        return fn

    def drive(out, *_):
        put(u, out, "B", 65)
        return 0

    def volume(obj, out, *_):
        drive(out)
        return 1

    def lookup(obj, name, index, out):
        log.append(bytes(u.mem_read(name, 20)).split(b"\0")[0].decode("ascii"))
        return 0

    def slot(letter, out, *_):
        put(u, out, "I", 0)
        return 0

    def parser():
        def read(name, letter, *_):
            assert letter == 65
            log.append(bytes(u.mem_read(name, 32)).split(b"\0")[0].decode("ascii"))
            return 1

        return read

    def power(on, *_):
        log.append(("guard", on))
        return 0

    services = dict.fromkeys([0x22328, 0x41A8, 0x423C, 0x43F8, 0x4430, 0x1CFE54], ok)
    services.update(
        {
            0x2955D0: lambda *_: 0x25000,
            0x295614: record("ShareFlash"),
            0x400C: lambda *_: 12,
            0x427C: lambda *_: 1,
            0x2EE50: lambda *_: 0x26000,
            0x4290: lambda *_: 13,
            0x4464: lambda *_: 1,
            0x294C74: record("loader"),
            0x1D1B68: drive,
            0x1D24E8: volume,
            0x1D26E4: lambda *_: 1,
            0x1D396C: slot,
            0x1DE57C: lookup,
            0x292488: record("print output"),
            0x29262C: record("intent output"),
            0x293CF4: parser(),
            0x293E84: parser(),
            0x1AACE8: power,
            0x295454: record("import"),
            0x291398: record("export"),
            0x29538C: ok,
            0x1DC7FC: record("device"),
            0x1DCCD8: record("CNFSHARE request"),
            0x1C8E8: ok,
            0x1BE370: lambda *_: 2,
        }
    )
    if patched:
        # Test the actual ARM routines. No quiet-mode substitutions.
        for point in (
            0x295614,
            0x294C74,
            0x292488,
            0x29262C,
            0x293CF4,
            0x293E84,
            0x295454,
            0x291398,
        ):
            services.pop(point)
    elif quiet:
        # Keep the loader mutex, empty table, map lock and device identity.
        for point in (
            0x295614,
            0x294C74,
            0x1DE0B8,
            0x1DE398,
            0x292E30,
            0x295454,
            0x291398,
        ):
            services[point] = ok
        services[0x295270] = services[0x295294] = ok

        def absent(fm, out, *_):
            put(u, out, "B", 0)
            return 0x16

        services[0x1DE8B8] = absent
        services[0x292094] = services[0x2920E4] = lambda *_: 1

    def expect(*entries):
        assert log == list(entries), log
        log.clear()

    def exercise():
        put(u, 0x8367280, "B", 0)
        put(u, 0x8367284, "2I", 0, 0)
        assert not start(u, 0x294FF8, FM, 0x21000)
        assert words(u, 0x8367390, "2I") == (FM, 13)
        assert not start(u, 0x291974, MSG) and get(u, MSG, "I") == 0x8367290
        assert not start(u, 0x291FD4)
        cfg = [] if quiet else ["CNFSHARE.XML", "SHAREOLD.XML"]
        files = [*cfg, "DEVICEID.XML"]
        expect(*files, *([] if quiet else ["ShareFlash", "loader"]), ("guard", 1))
        assert not start(u, 0x2951E8, 65)
        inputs = [] if quiet else ["A:\\MISC\\INTENT.XML", "A:\\MISC\\AUTPRINT.MRK"]
        expect(*inputs)
        # Re-read HP's table and count at the app's refresh point.
        u.reg_write(SP, STACK)
        u.reg_write(R + 4, CONFIG)
        u.reg_write(R + 6, 1)
        u.reg_write(R + 2, 0)
        run(u, E + 0x1BFE38, E + 0x1C016C)
        assert (
            get(u, CONFIG + 0x3B8, "I") == 0x8367290 and get(u, CONFIG + 0xF4, "I") == 0
        )
        for mode in (0, 1):
            start(u, 0x1C1EB4, mode)
            output = [] if quiet else ["AUTPRINT.MRK", "print output"]
            if not quiet:
                output += ["INTENT.XML", "intent output"]
                if mode:
                    output += ["SHAREOLD.XML", "export"]
            if mode:
                output.append("device")
            expect(("guard", 0), *output, ("guard", 1))
            assert not start(u, 0x295154, mode)
            expect(*files, *inputs, *(["import"] if mode and not quiet else []))
        put(u, MSG, "B", 88)
        assert start(u, 0x1DE8B8, FM, MSG, 0) == 0x16 and not get(u, MSG, "B")
        expect(*([] if quiet else ["SHARENEW.XML"]))
        assert not start(u, 0x295270)
        assert not start(u, 0x295294)
        expect(*([] if quiet else ["CNFSHARE request", "CNFSHARE.XML"]))
        # Fault injection must reach the writer only on the control path.
        services[0x292488] = record("print error", 5)
        assert start(u, 0x2950D0, 0) == (0 if quiet else 2)
        fault = [] if quiet else ["AUTPRINT.MRK", "print error", *files]
        expect(("guard", 0), *fault, ("guard", 1))
        print(
            "Share + DPOF isolation" if quiet else "Control",
            "startup, refresh, map, prepare, return, print error OK",
        )

    simulate(u, services, exercise)


def buttons(u):
    events = []

    def post(a, b, *_):
        events.append(get(u, b, "I"))
        return 0

    services = dict.fromkeys(
        [
            0x2CACC0,
            0x1C0FA0,
            0x181858,
            0x1817C8,
            0x1A82E4,
            0x1C2290,
            0x1C2044,
            0x1BF920,
            0x1BFC88,
            0x2CCC40,
            0x1BE9D4,
            0x1CB1A8,
            0x2F1AF8,
            0x1B92A4,
        ],
        ok,
    )
    services.update(
        {0x1C5EDC: post, 0x1C607C: post, 0x1C5E00: post, 0x2CCF98: lambda *_: 2}
    )

    def filter_key(cpu, pc, size, data):
        if cpu.reg_read(R + 5) in (26, 41, 43, 44, 46):
            cpu.reg_write(PC, E + 0x1B96A8)

    def exercise():
        put(u, ROOT + 0x1FC, "B", 1)
        put(u, ROOT + 0x1B4, "I", 0x21000)
        for entry, want in [
            (OFF, [0x10000031]),
            (0x17FDAC, [0x10000033]),
            (0x18EDD0, [LV_ID, PRESS + 46]),
            (STATUS, [LV_ID, PRESS + 46]),
        ]:
            u.mem_write(STATE, bytes(64))
            events.clear()
            put(u, EVENT, "4I", PRESS + 46, 0, 0, 0)
            start(u, entry, STATE, EVENT)
            assert events == want
        for quiet in (False, True):
            hook = (
                u.hook_add(
                    UC_HOOK_CODE, filter_key, begin=E + 0x1B9424, end=E + 0x1B9424
                )
                if quiet
                else None
            )
            try:
                for key in (5, 6, 7, 8, 21, 22, 26, 27, 41, 43, 44, 46):
                    events.clear()
                    for value in (1, 0):
                        start(u, 0x1B93EC, key, value)
                    assert events == (
                        []
                        if quiet and key in (26, 41, 43, 44, 46)
                        else [PRESS + key, RELEASE + key]
                    )
            finally:
                if hook is not None:
                    u.hook_del(hook)
        print(
            "Movie, Remote Share, Dock Help and both Print keys filtered, local Share retained for Analog OK"
        )

    simulate(u, services, exercise)


def transport(u, quiet, *, patched=False):
    def forbidden(cpu, pc, size, data):
        raise AssertionError(f"Unexpected dependency at {pc - E:#x}")

    hooks = [
        u.hook_add(UC_HOOK_CODE, forbidden, begin=E + a, end=E + b - 1)
        for a, b in [
            (0x188784, 0x18A448),
            (0x19B9AC, 0x1A08C8),
            (0x2A80E8, 0x2A9F7C),
            (0x1DC7FC, 0x1DF054),
            (0x28F418, 0x297800),
            (0x25CBB0, 0x25E264),
            (0x2E22A4, 0x2E36B4),
        ]
        + ([(0x303930, 0x306DA4)] if quiet else [])
    ]
    try:
        ptp(u, quiet, patched=patched)
        mass_storage(u)
    finally:
        for hook in hooks:
            u.hook_del(hook)


def check(fw):
    for quiet in (False, True):
        u = machine(fw)
        prepare(u)
        u.mem_protect(0x8367000, 0x2000, RW)
        direct_print(u, quiet)
        background(u, quiet)
        transport(u, quiet)
        if quiet:
            buttons(u)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_share_usb.py existing.fwi")
    check(Path(sys.argv[1]).read_bytes())

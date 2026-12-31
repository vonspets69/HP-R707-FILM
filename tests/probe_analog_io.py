"""Read-only experiments with the R707 file manager and status label in Unicorn."""

import struct
import sys
from pathlib import Path
from zlib import crc32

from probe_af_ae import (
    LR,
    PC,
    SP,
    STACK,
    STOP,
    UC_HOOK_CODE,
    E,
    R,
    get,
    machine,
    put,
    start,
)
from unicorn import UC_PROT_READ, UC_PROT_WRITE


def cstr(u, p):
    return bytes(u.mem_read(p, 64)).split(b"\0", 1)[0]


def simulate(u, services, call):
    def intercept(cpu, pc, size, data):
        args = [cpu.reg_read(R + i) for i in range(4)]
        value = services[pc - E](*args)
        cpu.reg_write(R, value & 0xFFFFFFFF)
        cpu.reg_write(PC, cpu.reg_read(LR))

    hooks = [
        u.hook_add(UC_HOOK_CODE, intercept, begin=E + p, end=E + p) for p in services
    ]
    try:
        call()
    except Exception:
        print(
            "PC/return relative to E", hex(u.reg_read(PC) - E), hex(u.reg_read(LR) - E)
        )
        raise
    finally:
        for h in hooks:
            u.hook_del(h)


def ok(*args):
    return 0


def manager_test(
    u, rename, close_error=False, rename_error=False, missing=False, short=False
):
    manager, token, detail, number, out, when, length = range(0x10000, 0x17000, 0x1000)
    old = rb"B:\DCIM\100HP707\HPIM1234.JPG"
    new = rb"B:\DCIM\100HP707\H1231234.JPG" if rename else old
    # Functions in the low mapping use E-relative service addresses here.
    slot, count = 0x834D6E0, 0x834D57C
    u.mem_write(manager, bytes(0x7000))
    put(u, slot, "4I", 1, 0, 9, token)
    put(u, count, "I", 1)
    put(u, token, "4I", 0x48506870, 0, detail, 1)
    u.mem_write(token + 0x14, old + b"\0")
    put(u, detail + 4, "I", 1234)
    if rename:
        put(u, detail + 0x28, "I", number)
        put(u, number, "H", 123)
    events = []

    def write(fd, p, n, _):
        assert (fd, p, n) == (9, out, 512)
        return 511 if short else 512

    def close(fd, *_):
        events.append(("close", fd))
        return -1 if fd == 9 and close_error else 0

    def move(src, dst, *_):
        events.append(("rename", cstr(u, src), cstr(u, dst)))
        return -1 if rename_error else 0

    def drive(name, *_):
        assert cstr(u, name) == b"B:"
        return 7

    def query(fd, op, buf, _):
        assert (fd, op) == (7, 0xF11E2004)
        assert cstr(u, get(u, buf, "I")) == new[2:]
        events.append(("lookup", fd))
        put(u, buf + 4, "8I", 0x20, 987654, 2026, 1, 2, 3, 4, 5)
        return -1 if missing else 0

    def timeconv(p, *_):
        assert struct.unpack("<6I", u.mem_read(p, 24)) == (5, 4, 3, 2, 1, 126)
        return 12345678

    services = {
        0x15ECC: write,
        0x15924: lambda *_: number + 4,
        0x43F8: ok,
        0x4430: ok,
        0x1D396C: ok,
        0x1AACD0: ok,
        0x16008: close,
        0x160A8: move,
        0x15C80 + 0x14C: drive,
        0x15E54 + 0x14C: query,
        0x32990 + 0x14C: timeconv,
    }

    def exercise():
        put(u, number + 4, "I", 7)
        assert start(u, 0x1D53A4, manager, token, out, 512) == (6 if short else 0)
        if short:
            assert events == [("close", 9)] and get(u, slot, "I") == 0
            return
        assert start(u, 0x1D01B4, manager, token, 0, 0, 0) == 0
        assert get(u, slot, "I") == get(u, count, "I") == 0
        assert events == [("close", 9)] + ([("rename", old, new)] if rename else [])
        assert start(u, 0x1D2B2C, manager, token, out, when, length) == int(missing)
        assert cstr(u, out) == new
        assert events[-2:] == [("lookup", 7), ("close", 7)]
        assert get(u, length, "I") == (0 if missing else 987654)
        assert get(u, when, "I") == (0 if missing else 12345678)
        put(u, token + 12, "B", 0)
        assert start(u, 0x1D2B2C, manager, token, out, when, length) == 1

    simulate(u, services, exercise)
    if short:
        print("short write 511/512 -> 6")
        return
    print(
        f"close_error={close_error} rename_error={rename_error} missing={missing} path={new!r} field={get(u, length, 'I')}"
    )


def readback_test(u):
    """Supply synthetic device bytes. Let HP's fread and refill distinguish EOF from errors."""
    stream, buffer, dest = 0x8346394, 0x22000, 0x23000
    u.mem_protect(0x8346000, 0x1000, UC_PROT_READ | UC_PROT_WRITE)
    # Simulated stream table limit.
    put(u, 0x804FA50, "H", 16)
    # JPEG boundary markers around synthetic data, not a decodability test.
    payload = b"\xff\xd8" + bytes(range(240)) * 5 + b"\xff\xd9"
    checksum = crc32(payload)

    def verify(blob, io_error=False):
        put(u, stream, "4I", buffer, buffer, 0, 0x20000007)
        cursor = 0

        def read(fd, p, n, _):
            nonlocal cursor
            assert fd == 7
            part = blob[cursor : cursor + n]
            if not part:
                return -1 if io_error else 0
            u.mem_write(p, part)
            cursor += len(part)
            return len(part)

        verified = False

        def exercise():
            nonlocal verified
            remaining, crc = len(payload), 0
            while remaining:
                n = min(512, remaining)
                if start(u, 0x1B70D8, dest, 1, n, stream) != n:
                    return
                chunk = bytes(u.mem_read(dest, n))
                crc = crc32(chunk, crc)
                remaining -= n
            extra = start(u, 0x1B70D8, dest, 1, 1, stream)
            flags = get(u, stream + 12, "I")
            verified = (
                extra == 0 and flags & 0x0C000000 == 0x04000000 and crc == checksum
            )

        simulate(u, {0x33648: ok, 0x33688: ok, 0x15E64: read}, exercise)
        return verified

    assert verify(payload)
    assert not verify(payload, True)
    assert not verify(payload[:-1])
    assert not verify(payload + b"x")
    assert not verify(payload[:600] + b"\xff" + payload[601:])
    print(
        "HP fread: exact match, terminal error, truncation, surplus and changed byte checked"
    )


def label_test(u, extra_labels=()):
    """Render into private indexed RAM with a simulated parent, scale and device."""
    screen, child, device, devvt, svt, text, rect, heap = range(
        0x18000, 0x20000, 0x1000
    )
    u.mem_write(screen, bytes(0x8000))
    put(u, 0x8365B58, "I", device)
    put(u, device + 0xD4, "I", devvt)
    put(u, screen + 0x3C, "I", svt)
    put(u, screen + 0x178, "I", child)
    put(u, screen + 0xC, "4h", 0, 0, 319, 239)
    put(u, rect, "4h", 0, 0, 319, 239)
    put(u, screen + 0x14, "4h", 0, 0, 319, 239)
    font = 0x814B840
    put(u, device + 0x28, "I", 1)
    put(u, device + 0x10, "4h", 0, 0, 319, 239)
    # Copy the native graphics dispatch table, replacing only begin/end drawing.
    u.mem_write(devvt, bytes(u.mem_read(0x8149448, 0x200)))
    allocations = []

    def alloc(n, *_):
        allocations.append(n)
        assert allocations == [44]
        return heap

    services = {0x2ED90: alloc, 0x24AD14: lambda a, *_: a, 0x255620: ok}
    for vt, slot, fn in [
        (devvt, 0x14, ok),
        (devvt, 0x24, ok),
        (svt, 0x3C, ok),
        (svt, 0x24, ok),
    ]:
        off = 0x310000 + 4 * len(services)
        put(u, vt + slot, "I", E + off)
        services[off] = fn
    u.mem_map(0x40000, 0x13000)
    put(u, device + 0xC0, "I", 0x21000)
    put(u, device + 0x18, "hh", 320, 240)
    for i in range(240):
        put(u, 0x21000 + i * 4, "I", 0x40000 + 320 * i)
    boxes = []

    def hook(cpu, pc, size, data):
        f, n, clip, last = struct.unpack("<IiII", cpu.mem_read(cpu.reg_read(SP), 16))
        assert (f, n, last) == (font, -1, 1)
        assert cpu.reg_read(R + 2) == heap
        boxes.append(struct.unpack("<4h", cpu.mem_read(clip, 8)))

    trace = u.hook_add(UC_HOOK_CODE, hook, begin=E + 0x22A0A8, end=E + 0x22A0A8)

    def paint():
        # Rasterization needs more instructions than the shared start() limit.
        u.reg_write(SP, STACK)
        u.reg_write(LR, STOP)
        u.reg_write(R, child)
        u.emu_start(E + 0x3459C8, STOP, count=3000000)
        assert u.reg_read(PC) == STOP
        pixels = bytes(u.mem_read(0x40000, 320 * 240))
        assert set(pixels) == {0, 140}
        return pixels

    rendered = {}

    def exercise():
        u.mem_write(text, "01/24\0".encode("utf-16le"))
        assert start(u, 0x258608, child, rect, text, 0) == child
        assert get(u, child + 0x3C, "I") == E + 0x161EE0
        assert start(u, 0x25680C, screen, text) == 0
        put(u, child + 0x28, "I", screen)
        put(u, child + 0x14, "4h", 0, 0, 319, 239)
        title = paint()
        assert boxes == [(130, 43, 188, 68)] and title.count(140) == 300
        # Model a detached label, resize using HP's method, then attach.
        put(u, child + 0x28, "I", 0)
        start(u, 0x23584C, child, 0, 319 + (239 << 16))
        put(u, child + 0x28, "I", screen)
        assert get(u, child + 0x1E, "H") == 0x6081
        transparent = paint()
        assert transparent.count(140) == 600
        # Change only the emulated label style. Check actual repaint on stale pixels.
        start(u, 0x254FAC, child, 0x2081)
        put(u, child + 0x22, "H", 1)
        seen = set()
        samples = [
            "01/24",
            "12/12",
            "24/24",
            "SAVING",
            "END OF ROLL",
            "CHECK ROLL",
            "01/24",
        ]
        for label in [*samples, *extra_labels]:
            raw = (label + "\0").encode("utf-16le")
            assert len(raw) <= allocations[0]
            u.mem_write(text, raw)
            put(u, device + 0x24, "H", 0)
            start(u, 0x3458E4, child, text)
            assert get(u, device + 0x24, "H") == 1
            assert bytes(u.mem_read(heap, len(raw))) == raw
            # Poison every pixel including the previous text to test clearing.
            u.mem_write(0x40000, b"\x77" * (320 * 240))
            pixels = paint()
            x, y, right, bottom = boxes[-1]
            assert x + right in (318, 319) and (y, bottom) == (107, 132)
            if label == "01/24":
                assert (x, right) == (130, 188) and pixels.count(140) == 300
                assert not any(a & b for a, b in zip(title, pixels))
            if label in samples:
                seen.add(pixels)
                print(label, boxes[-1], pixels.count(140), "ink pixels")
            else:
                assert 0 <= x <= right < 320
                rendered[label] = pixels
        assert len(seen) == len(set(samples))
        assert len(boxes) == len(samples) + len(extra_labels) + 2

    try:
        simulate(u, services, exercise)
    finally:
        u.hook_del(trace)
    return rendered


def check(u):
    u.mem_protect(0x834D000, 0x1000, UC_PROT_READ | UC_PROT_WRITE)
    manager_test(u, False, short=True)
    manager_test(u, False)
    manager_test(u, False, close_error=True)
    manager_test(u, True)
    manager_test(u, True, rename_error=True, missing=True)
    label_test(u)
    readback_test(u)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_analog_io.py path/to/image.fwi")
    check(machine(Path(sys.argv[1]).read_bytes()))

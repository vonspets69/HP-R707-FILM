"""Run the final R707 JPEG chunk through the existing writer in Unicorn only."""

import struct
import sys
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


def last_chunk(u, write_status=0, closing_status=0, cancelled=False):
    """Model the final queue item. FileManager, allocation and OS calls are stubs."""
    generator, writer, block, handle = 0x10000, 0x12000, 0x1B000, 0x1C000
    token = 0x1D000  # synthetic object reference, not a persistent filename
    u.mem_write(generator, bytes(0x10000))
    u.mem_write(STACK, bytes(0x80))
    put(u, 0x834D274, "I", 0x1E000)
    put(u, generator + 0xA98, "B", int(cancelled))
    put(u, generator + 0xA9C, "I", token)
    put(u, writer + 8, "I", 0xFFFFFFFF)
    put(u, writer + 0x8010, "II", handle, token)
    put(u, STACK + 0x20, "IIB", 512, block, 1)
    for i, v in enumerate([generator, writer, 0, 0, 0, 0, STACK + 0x20], start=4):
        u.reg_write(R + i, v)
    u.reg_write(SP, STACK)
    events = []
    calls = []

    def service(cpu, pc, size, data):
        offset = pc - E
        a, b, c, d = (cpu.reg_read(R + i) for i in range(4))
        calls.append(offset)
        status = 0
        if offset == 0x1D53A4:
            assert (a, b, c, d) == (handle, token, block, 512)
            status = write_status
        elif offset == 0x1D01B4:
            assert (a, b) == (handle, token)
            status = closing_status
        elif offset == 0x1C5E00:
            assert a == 0x1E144
            events.append(struct.unpack("<4I", cpu.mem_read(b, 16)))
        elif offset == 0x1BCAFC:
            assert a == generator
        elif offset == 0x1D0CB8:
            assert (a, b) == (handle, token)
        else:
            assert offset in (0x2EDD8, 0x1BCA3C)
        cpu.reg_write(R, status)
        cpu.reg_write(PC, cpu.reg_read(LR))

    mocks = [0x1D53A4, 0x1D01B4, 0x1C5E00, 0x1BCAFC, 0x1D0CB8, 0x2EDD8, 0x1BCA3C]
    hooks = [u.hook_add(UC_HOOK_CODE, service, begin=E + p, end=E + p) for p in mocks]
    try:
        # Use the actual StillS2 callback registration code before entering the writer.
        put(u, 0x1F000 + 8, "I", 0x1F100)
        put(u, 0x1F100 + 0x28, "I", generator)
        u.reg_write(R + 4, 0x1F000)
        run(u, E + 0x198084, E + 0x198094)
        assert get(u, generator + 0xAC4, "I") == E + 0x1C3674
        u.reg_write(R + 4, generator)
        run(u, E + 0x218CC4, E + 0x218D64)
    finally:
        for hook in hooks:
            u.hook_del(hook)
    assert len(events) == 1 and events[0][1:] == (token, 0, 0)
    assert calls.index(0x1D53A4) < calls.index(0x1D01B4) < calls.index(0x1C5E00)
    return events[0][0]


def shutter(u, button, pressed):
    """HP input callback with OS services stubbed and button events enabled."""
    put(u, 0x834D274, "I", 0x1E000)
    put(u, 0x834D288, "I", 0x1F000)
    put(u, 0x1E1FC, "B", 1)
    events = []
    markers = []

    def service(cpu, pc, size, data):
        b = cpu.reg_read(R + 1)
        if pc == E + 0x1C5E00:
            events.append(get(cpu, b, "I"))
        elif pc == E + 0x2CB008:
            markers.append(b)
        cpu.reg_write(R, 1)
        cpu.reg_write(PC, cpu.reg_read(LR))

    mocks = [0x1B92A4, 0x2CB008, 0x1BF5A0, 0x1C5E00]
    hooks = [u.hook_add(UC_HOOK_CODE, service, begin=E + p, end=E + p) for p in mocks]
    try:
        start(u, 0x1C3720, button, int(pressed))
    finally:
        for hook in hooks:
            u.hook_del(hook)
    assert markers == ([0 if button == 1 else 3] if pressed else [])
    assert events == [(0x28000000 if pressed else 0x20000000) | button]
    return events[0]


def check_dispatch(u, press):
    """Trace to the first S2 branch, stopping before hardware access."""
    for entry, preprocessor, destination in (
        (0x17FDAC, 0x17FDF8, 0x1804C0),  # StillLVOn
        (0x17F464, 0x17F484, 0x17F80C),  # DisplayOff
        (0x199E4C, 0x199E68, 0x19A460),  # StillS1
    ):
        put(u, 0x834D274, "I", 0x1E000)
        put(u, 0x1E1CE, "B", 0)
        put(u, 0x11000, "4I", press, 0, 0, 0)
        u.reg_write(R, 0x10000)
        u.reg_write(R + 1, 0x11000)
        u.reg_write(SP, STACK)
        run(u, E + entry, E + preprocessor)
        # Assume the common preprocessor leaves this particular message intact.
        run(u, E + preprocessor + 4, E + destination)
        print(f"S2 dispatch {entry:#x} -> {destination:#x}")


def check(u):
    for button in (1, 2):
        for pressed in (True, False):
            print(
                f"button={button} pressed={pressed} -> {shutter(u, button, pressed):#x}"
            )
    check_dispatch(u, shutter(u, 2, True))
    for write, close, cancel, expected in [
        (0, 0, False, 0x4000C000),
        (0, 0x18, False, 0x4000C000),
        (6, 0, False, 0x4000D000),
        (0x18, 0, False, 0x4000D000),
        (0x1D, 0, False, 0x4000B000),
        (5, 0, False, 0x4000B000),
        (0, 0, True, 0x4000D000),
    ]:
        event = last_chunk(u, write, close, cancel)
        print(f"write={write:#x} close={close:#x} cancel={cancel} -> {event:#x}")
        assert event == expected


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_analog.py path/to/image.fwi")
    check(machine(Path(sys.argv[1]).read_bytes()))

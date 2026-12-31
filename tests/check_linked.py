"""Exercise HP control flow in the locally linked, emulator-only camera application."""

import struct
import sys
from pathlib import Path

from check_arm import BASE, MENU, OUT, PLAN, RAMP, STACK, STOP, cpu
from check_color import ORIGIN, run
from check_stock import BANK, MARKER, TABLE, TINT, UNITY
from elftools.elf.elffile import ELFFile
from unicorn.arm_const import (
    UC_ARM_REG_FP,
    UC_ARM_REG_PC,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

RAW_FLAG = 0x834D7C4


def load(path):
    u = cpu()
    u.mem_map(0x108000, 4096)
    u.mem_map(0x7000000, 4096)
    u.mem_write(0x7000000, bytes([0xA5]) * 4096)
    u.mem_map(0x8000000, 0x450000)
    with Path(path).open("rb") as f:
        elf = ELFFile(f)
        assert elf["e_machine"] == "EM_ARM" and elf["e_entry"] == 0x0802692C
        for segment in elf.iter_segments():
            if segment["p_type"] == "PT_LOAD":
                assert segment["p_filesz"] == segment["p_memsz"]
                u.mem_write(segment["p_vaddr"], segment.data())
    return u


def words(u, address, *values):
    u.mem_write(address, struct.pack(f"<{len(values)}I", *values))


V7_NAMES = (
    "ASTIA/SOFT",
    "CLASSIC Neg.",
    "REALA ACE",
    "ETERNA BLEACH BYPASS",
    "PRO Neg. Hi",
    "PRO Neg. Std",
)


def read_label(u, ptr):
    # The EXIF writer shares the display name and has 24 bytes including NUL.
    raw = bytes(u.mem_read(ptr, 48))
    end = next(i for i in range(0, 48, 2) if raw[i : i + 2] == b"\0\0")
    name = raw[:end].decode("utf-16le")
    assert name.isascii()
    return name


def menu(u, list_id=0x6E):
    # Start in the original HP list dispatch. Stop at its layout routine.
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, BASE)
    u.reg_write(UC_ARM_REG_R5, 1)
    u.reg_write(UC_ARM_REG_R6, 0)
    words(u, STACK + 4, list_id)
    # The preceding layout test may have translated the stop address.
    u.ctl_remove_cache(ORIGIN + 0x285644, ORIGIN + 0x285648)
    run(u, 0x2844A0, 0x285644)
    addresses = []
    for i in range(29):
        addresses.append(
            int.from_bytes(u.mem_read(u.reg_read(UC_ARM_REG_R1) + 4 * i, 4), "little")
        )
        if not addresses[-1]:
            break
    assert addresses[-1] == 0
    return [read_label(u, p) for p in addresses[:-1]]


def layout(u, native, expected, labels, packed, *, list_id=0x6E, title=None):
    """Run HP measurement and row creation with simulated font and UI services."""
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R9

    font, methods, children = 0x48000, 0x49000, 0x4A000
    words(u, 0x8365B58, font)
    words(u, font + 0xD4, methods)
    words(u, BASE + 0x3C, methods)
    words(u, BASE + 0x70, 0)
    words(u, BASE + 0x7C, 0)
    initial = native
    if packed:
        words(u, BASE + 0x20, 0x56)
        if title is not None:
            words(u, BASE + 0x74, title)
        words(u, OUT + 0x350, native)
        u.reg_write(UC_ARM_REG_R0, BASE)
        u.reg_write(UC_ARM_REG_R1, OUT)
        u.reg_write(UC_ARM_REG_SP, STACK)
        run(u, 0x259CB8, 0x2843A4)
        assert u.reg_read(UC_ARM_REG_R1) == list_id
        initial = u.reg_read(UC_ARM_REG_R3)
        assert initial == u.reg_read(UC_ARM_REG_R5) == expected
    u.reg_write(UC_ARM_REG_R9, initial)
    menu(u, list_id)
    requests = []
    attached = []

    def service(uc, pc, size, context):
        off = pc - ORIGIN
        sp = uc.reg_read(UC_ARM_REG_SP)
        result = 0
        if off in (0x285880, 0x2858B8):
            # Synthetic font dimensions for measuring the labels.
            result = 10 if off == 0x285880 else 64
        elif off == 0x24AD14:
            result = 2
        elif off == 0x28615C:
            row, selected = struct.unpack("<II", uc.mem_read(sp + 8, 8))
            ptr = uc.reg_read(UC_ARM_REG_R2)
            text = read_label(uc, ptr)
            requests.append((row, text, selected))
            result = children + row * 256
            words(uc, result + 0x40, ptr)
            words(uc, result + 0x3C, methods)
            words(uc, result + 0x30, result + 256 if row < len(labels) - 1 else 0)
        elif off == 0x285B6C:
            attached.append(uc.reg_read(UC_ARM_REG_R1))
        else:
            raise ValueError("Unknown UI service")
        uc.reg_write(UC_ARM_REG_R0, result)
        resume = (
            pc + 4
            if off in (0x285880, 0x2858B8, 0x285B6C)
            else uc.reg_read(UC_ARM_REG_LR)
        )
        uc.reg_write(UC_ARM_REG_PC, resume)

    hooks = [
        u.hook_add(UC_HOOK_CODE, service, begin=ORIGIN + p, end=ORIGIN + p)
        for p in (0x285880, 0x2858B8, 0x24AD14, 0x28615C, 0x285B6C)
    ]
    try:
        u.emu_start(ORIGIN + 0x285644, ORIGIN + 0x284644, count=10000)
        assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x284644
    finally:
        for hook in hooks:
            u.hook_del(hook)
    assert requests == [
        (row, name, int(row == expected)) for row, name in enumerate(labels)
    ], requests
    assert attached == [children + row * 256 for row in range(len(labels))]
    assert struct.unpack("<HH", u.mem_read(BASE + 0x7C, 4)) == (
        expected,
        len(labels) - 1,
    )
    assert int.from_bytes(u.mem_read(BASE + 0x70, 2), "little") == 1


def confirm(u, row, key=13, *, film_title=None):
    """Enter the stock confirmation handler with synthetic child objects."""
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_R0

    parent, event, children = 0x44000, 0x45000, 0x4A000
    words(u, parent + 0x20, 0x56)
    words(u, parent + 0x84, BASE)
    old = int.from_bytes(u.mem_read(BASE + 0x7C, 2), "little")
    help_row = int.from_bytes(u.mem_read(BASE + 0x7E, 2), "little")
    if film_title is not None:
        words(u, parent + 0x74, film_title)
        help_row = -1
    else:
        words(u, parent + 0x74, 0)
        assert old != row
    words(u, parent + 0xA4, old)
    words(u, parent + 0xB0, 0)
    words(u, event, key << 16)
    u.reg_write(UC_ARM_REG_R4, parent)
    u.reg_write(UC_ARM_REG_R5, event)
    u.reg_write(UC_ARM_REG_SP, STACK)
    words(u, BASE + 0x2C, children)
    words(u, 0x8365B5C, 0x48000)
    words(u, 0x48000 + 0x3C, 0x49000)

    # Model the focus getter and drawing services. HP code walks the old
    # list, compares Help text, records the new row and issues the setting.
    def service(uc, pc, size, context):
        off = pc - ORIGIN
        value = 0
        if off in (0x25B198, 0x25B248, 0x25B260, 0x286130):
            value = row
        elif off in (0x25B204, 0x286114):
            value = children + 256 * row
        elif off == 0x25B220 and film_title is not None:
            value = 0x47000
            uc.mem_write(value, "Help...\0".encode("utf-16le"))
        elif off == 0x25B220:
            assert uc.reg_read(UC_ARM_REG_R0) == 0x45
            value = int.from_bytes(
                uc.mem_read(children + 256 * help_row + 0x40, 4), "little"
            )
        uc.reg_write(UC_ARM_REG_R0, value)
        uc.reg_write(UC_ARM_REG_PC, pc + 4)

    hooks = [
        u.hook_add(UC_HOOK_CODE, service, begin=ORIGIN + p, end=ORIGIN + p)
        for p in (
            0x25B198,
            0x25B1E8,
            0x25B204,
            0x25B220,
            0x25B248,
            0x25B260,
            0x25B270,
            0x2860F4,
            0x286104,
            0x286114,
            0x286130,
            0x286140,
            0x286150,
        )
    ]
    end = 0x25AB94 if key != 13 else 0x25B5B0 if row == help_row else 0x228888
    try:
        run(u, 0x25AA60, end)
    finally:
        for h in hooks:
            u.hook_del(h)
    selected = int.from_bytes(u.mem_read(parent + 0xA4, 2), "little")
    if row == help_row or key != 13:
        assert selected == old
        return None
    assert selected == row and u.reg_read(UC_ARM_REG_R1) == 0x38
    assert int.from_bytes(u.mem_read(BASE + 0x7C, 2), "little") == row
    return u.reg_read(UC_ARM_REG_R2), int.from_bytes(u.mem_read(RAW_FLAG, 4), "little")


def choose(u, row, *, title=None):
    # Enter the submenu's selection branch with a synthetic UI object.
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, BASE)
    u.reg_write(UC_ARM_REG_R6, PLAN)
    u.reg_write(UC_ARM_REG_R7, OUT)
    words(u, BASE + 0x20, 0x56)
    words(u, BASE + 0xA4, row)
    if title is not None:
        words(u, BASE + 0x74, title)
    run(u, 0x25B288, 0x228888)
    assert u.reg_read(UC_ARM_REG_R1) == 0x38
    native = u.reg_read(UC_ARM_REG_R2)
    raw = int.from_bytes(u.mem_read(RAW_FLAG, 4), "little")
    # Use HP's storage estimate with a fixed base size and resolution.
    u.reg_write(UC_ARM_REG_R6, RAW_FLAG)
    u.reg_write(UC_ARM_REG_R7, 0)
    from unicorn.arm_const import UC_ARM_REG_R0

    u.reg_write(UC_ARM_REG_R0, 0)
    run(u, 0x202CAC, 0x202CC8)
    reserve = u.reg_read(UC_ARM_REG_R0)
    assert reserve == 153600 + raw * (10 << 20)
    run(u, 0x218B20, 0x218B30 if raw else 0x218C1C)
    return native, raw


def setup(u, native, matrix):
    # Model configuration objects, then run HP setup through its linked return.
    original_config = bytes(u.mem_read(0x8147B44, 4))
    words(u, 0x8147B44, MENU)
    words(u, MENU, 0x8148F88)
    words(u, PLAN, BASE, OUT)
    u.mem_write(BASE + 0x5B6, struct.pack("<9h", *matrix))
    u.mem_write(BASE + 0x7F8, struct.pack("<130H", *RAMP[:129], 123))
    u.mem_write(BASE + 0xA58, struct.pack("<3H", *(TINT if native == 2 else UNITY)))
    words(u, OUT + 0x94C, native)
    u.mem_write(TABLE, MARKER * 3)
    fp = STACK + 0x200
    words(u, fp - 48, *([0] * 10), STACK, STOP)
    for reg, value in [
        (UC_ARM_REG_R3, BASE),
        (UC_ARM_REG_R4, PLAN),
        (UC_ARM_REG_R7, BANK),
        (UC_ARM_REG_FP, fp),
        (UC_ARM_REG_SP, STACK),
    ]:
        u.reg_write(reg, value)
    u.emu_start(ORIGIN + 0x2197C0, STOP, count=500000)
    assert u.reg_read(UC_ARM_REG_PC) == STOP
    mix = struct.unpack("<9h", u.mem_read(BANK + 0x5E, 18))
    shared = int.from_bytes(u.mem_read(BANK + 0xAA, 2), "little")
    curves = [
        struct.unpack("<129H", u.mem_read(TABLE + 260 * i, 258)) for i in range(3)
    ]
    if not shared:
        assert all(max(c) <= 4095 for c in curves)
    assert bytes(u.mem_read(0x8147B44, 4)) == struct.pack("<I", MENU)
    u.mem_write(0x8147B44, original_config)
    return mix, shared, curves


def quality(u, row):
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, BASE)
    u.reg_write(UC_ARM_REG_R6, PLAN)
    u.reg_write(UC_ARM_REG_R7, OUT)
    words(u, BASE + 0x20, 0x58)
    words(u, BASE + 0xA4, row)
    run(u, 0x25B288, 0x228888)
    assert u.reg_read(UC_ARM_REG_R1) == 0x36
    assert u.reg_read(UC_ARM_REG_R2) == (0 if row == 6 else row)
    assert int.from_bytes(u.mem_read(RAW_FLAG, 4), "little") == int(row == 6)


def check_rows(u, path, packed):
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_LR

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from extract_hp_raw import read_mosaic

    _, source, width, height, _ = read_mosaic(Path(path))
    assert (width, height) == (2608, 1968)
    address = 0x1000000
    u.mem_map(address, 0xA00000)
    u.mem_write(address, source)
    result = bytearray()

    def collect(machine, pc, size, context):
        assert machine.reg_read(UC_ARM_REG_R1) == 7
        assert machine.reg_read(UC_ARM_REG_R2) == width * 2
        pos = machine.reg_read(UC_ARM_REG_R3)
        assert pos == address + len(result)
        result.extend(machine.mem_read(pos, width * 2))
        machine.reg_write(UC_ARM_REG_PC, machine.reg_read(UC_ARM_REG_LR))

    # Capture row requests only. No SD writes or simulated metadata creation.
    writer = ORIGIN + 0x1FA44C
    handle = u.hook_add(UC_HOOK_CODE, collect, begin=writer, end=writer)
    from check_arm import call

    if packed:
        quality(u, 6)
    else:
        call(u, ORIGIN + 0x202C1C, 1)
    assert choose(u, 7) == (0, 1)
    words(u, STACK + 0x6F4, address)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R6, width)
    u.reg_write(UC_ARM_REG_R7, height)
    u.emu_start(ORIGIN + 0x201BDC, ORIGIN + 0x201C1C, count=100000)
    assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x201C1C
    assert result == source
    u.hook_del(handle)
    u.mem_unmap(address, 0xA00000)
    if packed:
        quality(u, 1)
    else:
        call(u, ORIGIN + 0x202C1C, 0)
    assert choose(u, 0) == (0, 0)
    print(
        f"HP APP7 writer requested {height} rows, {len(result)} byte-for-byte identical bytes"
    )


def check(path, *photos):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check_loaded(load(path), *photos)


def check_loaded(u, *photos, packed=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    labels = menu(u)
    assert labels == [
        "Full Color",
        "Black & White",
        "Sepia",
        "Nostalgic Neg.",
        "Eterna Cinema",
        "Acros",
        "Velvia 100",
        "Classic Chrome",
        "Provia 100F",
        "X-TRA 400",
        *(V7_NAMES if len(labels) == 17 else ()),
        "Help...",
    ]
    print("HP Color list:", ", ".join(labels))
    matrix = (1024, 0, 0, 0, 1024, 0, 0, 0, 1024)
    # No ELF-specific constructor is called. Full Color must be the default.
    mix, shared, curves = setup(u, 0, matrix)
    assert mix == matrix and shared and curves[0] == tuple(RAMP[:129])
    seen = set()
    help_row = len(labels) - 1
    for row in [*range(help_row), 0]:
        native, raw = choose(u, row)
        assert (native, raw) == (row if row < 3 else 0, 0)
        layout(u, native, row, labels, packed)
        mix, shared, curves = setup(u, native, matrix)
        if row == 0:
            assert mix == matrix and shared and curves[0] == tuple(RAMP[:129])
        elif row in (1, 2):
            assert mix[:3] == mix[3:6] == mix[6:] and shared == (row == 1)
        else:
            assert not shared and mix != matrix
            assert len(set(curves)) == (1 if row == 5 else 3)
            seen.add(mix)
        print(labels[row], "stock", native, "raw", raw, "curves", 1 if shared else 3)
    assert len(seen) == help_row - 3
    print("HP row creation, selection highlight and Color flag passed")
    if packed:
        for row in (*range(3, help_row), 1, 2, 0):
            assert confirm(u, row, key=12) is None
            assert confirm(u, help_row) is None
            native, raw = confirm(u, row)
            assert (native, raw) == (row if row < 3 else 0, 0)
            layout(u, native, row, labels, packed)
        print("HP confirmation dispatch, non-confirm key and English Help guard passed")
    for photo in photos:
        check_rows(u, photo, packed)
    print(
        "Linked menu, HP RAW flag, space estimate, RAW branch and color settings passed"
    )


if __name__ == "__main__":
    check(*sys.argv[1:])

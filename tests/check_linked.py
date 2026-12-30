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


def menu(u):
    # Start in the original HP list dispatch. Stop at its layout routine.
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, BASE)
    u.reg_write(UC_ARM_REG_R5, 1)
    u.reg_write(UC_ARM_REG_R6, 0)
    words(u, STACK + 4, 0x6E)
    run(u, 0x2844A0, 0x285644)
    addresses = struct.unpack("<11I", u.mem_read(u.reg_read(UC_ARM_REG_R1), 44))
    assert addresses[-1] == 0
    return [
        bytes(u.mem_read(p, 32)).decode("utf-16le").split(chr(0))[0]
        for p in addresses[:-1]
    ]


def choose(u, row):
    # Enter the submenu's selection branch with a synthetic UI object.
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, BASE)
    u.reg_write(UC_ARM_REG_R6, PLAN)
    u.reg_write(UC_ARM_REG_R7, OUT)
    words(u, BASE + 0x20, 0x56)
    words(u, BASE + 0xA4, row)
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
    return mix, shared, curves


def check_rows(u, path):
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
    assert choose(u, 8) == (0, 1)
    words(u, STACK + 0x6F4, address)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R6, width)
    u.reg_write(UC_ARM_REG_R7, height)
    u.emu_start(ORIGIN + 0x201BDC, ORIGIN + 0x201C1C, count=100000)
    assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x201C1C
    assert result == source
    u.hook_del(handle)
    u.mem_unmap(address, 0xA00000)
    assert choose(u, 0) == (0, 0)
    print(
        f"HP APP7 writer requested {height} rows, {len(result)} byte-for-byte identical bytes"
    )


def check(path, *photos):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    u = load(path)
    labels = menu(u)
    assert labels == [
        "Full Color",
        "Black & White",
        "Sepia",
        "Evening",
        "Harbor",
        "Silver",
        "Slide",
        "Street",
        "RAW + JPEG",
        "Help...",
    ]
    print("HP Color list:", ", ".join(labels))
    matrix = (1024, 0, 0, 0, 1024, 0, 0, 0, 1024)
    # No ELF-specific constructor is called. Full Color must be the default.
    mix, shared, curves = setup(u, 0, matrix)
    assert mix == matrix and shared and curves[0] == tuple(RAMP[:129])
    seen = set()
    for row in [0, 1, 2, 8, 3, 4, 5, 6, 7, 8, 0]:
        native, raw = choose(u, row)
        assert (native, raw) == (row if row < 3 else 0, int(row == 8))
        mix, shared, curves = setup(u, native, matrix)
        if row in (0, 8):
            assert mix == matrix and shared and curves[0] == tuple(RAMP[:129])
        elif row in (1, 2):
            assert mix[:3] == mix[3:6] == mix[6:] and shared == (row == 1)
        else:
            assert not shared and mix != matrix
            assert len(set(curves)) == (1 if row == 5 else 3)
            seen.add(mix)
        print(labels[row], "stock", native, "raw", raw, "curves", 1 if shared else 3)
    assert len(seen) == 5
    for photo in photos:
        check_rows(u, photo)
    print(
        "Linked menu, HP RAW flag, space estimate, RAW branch and color settings passed"
    )


if __name__ == "__main__":
    check(*sys.argv[1:])

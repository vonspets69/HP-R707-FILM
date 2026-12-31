"""Run our freestanding ARM build and optionally compare isolated HP matrix math."""

import hashlib
import random
import struct
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_EXEC, UC_PROT_READ, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
    UC_CPU_ARM_TI925T,
)

FW_HASH = "a54d94ea13f129cb8e90cbe138e3b0208e6fd3286d03c4a8e186afbb613363b0"
REGS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
MENU, PLAN, BASE, OUT, MIX = 0x40100, 0x40200, 0x41000, 0x42000, 0x43000
STOP, STACK = 0x50000, 0x5F000
IDENTITY = [1024, 0, 0, 0, 1024, 0, 0, 0, 1024]
RAMP = [(i * 4095 + 64) // 128 for i in range(129)] * 3


def cpu():
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    u.ctl_set_cpu_model(UC_CPU_ARM_TI925T)
    u.mem_map(0x40000, 0x20000)
    return u


def load_build(u, path):
    with open(path, "rb") as stream:
        elf = ELFFile(stream)
        if elf["e_machine"] != "EM_ARM" or not elf.little_endian:
            raise ValueError("Expected little-endian ARM ELF")
        u.mem_map(0x10000, 0x30000, UC_PROT_READ | UC_PROT_EXEC)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                u.mem_write(seg["p_vaddr"], seg.data())
        return {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }


def load_reference(path):
    fw = Path(path).read_bytes()
    if hashlib.sha256(fw).hexdigest() != FW_HASH:
        raise ValueError("Requires the exact R707 2.00.24 image")
    # Only the standalone 3x3 product, relocated to a synthetic address.
    u = cpu()
    u.mem_map(0x10000, 4096, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(0x10000, fw[0x220130:0x2201E4])
    return u


def call(u, pc, *args, limit=500000):
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_LR, STOP)
    for reg, value in zip(REGS, args):
        u.reg_write(reg, value)
    if len(args) > len(REGS):
        extra = args[len(REGS) :]
        u.mem_write(STACK, struct.pack(f"<{len(extra)}I", *extra))
    u.emu_start(pc, STOP, count=limit)
    if u.reg_read(UC_ARM_REG_PC) != STOP:
        raise RuntimeError(f"ARM instruction budget exhausted at {pc:x}")
    return u.reg_read(UC_ARM_REG_R0)


def product(a, b):
    return [
        sum(a[3 * i + k] * b[3 * k + j] for k in range(3)) // 1024
        for i in range(3)
        for j in range(3)
    ]


# UI IDs map to HP effects or recipes. RAW is controlled by Image Quality.
COLOR_IDS = (0, 1, 15, *range(2, 15))
LABELS = (
    "Full Color",
    "Black & White",
    "Nostalgic Neg.",
    "Eterna Cinema",
    "Acros",
    "Velvia 100",
    "Classic Chrome",
    "Provia 100F",
    "X-TRA 400",
    "ASTIA/SOFT",
    "CLASSIC Neg.",
    "REALA ACE",
    "ETERNA BLEACH BYPASS",
    "PRO Neg. Hi",
    "PRO Neg. Std",
    "Sepia",
)


def select(u, sym, choice):
    call(u, sym["menu_init"], MENU)
    assert call(u, sym["menu_key"], MENU, 0) == 1
    for _ in range(COLOR_IDS.index(choice)):
        assert call(u, sym["menu_key"], MENU, 2) == 1
    assert call(u, sym["menu_key"], MENU, 3) == 2
    assert call(u, sym["menu_color"], MENU, 1, PLAN) == 0
    assert struct.unpack("<3I", u.mem_read(PLAN, 12)) == (
        choice if 2 <= choice < 15 else 0,
        0,
        {1: 1, 15: 2}.get(choice, 0),
    )


def check(elf, firmware=None):
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    u = cpu()
    sym = load_build(u, elf)
    hp = load_reference(firmware) if firmware else None
    rng = random.Random(707)
    for row, choice in enumerate(COLOR_IDS):
        assert call(u, sym["menu_id"], row) == choice
        label = call(u, sym["menu_label"], choice)
        expected = LABELS[choice].encode() + b"\0"
        assert bytes(u.mem_read(label, len(expected))) == expected
        select(u, sym, choice)
    count = 0
    for mode in range(15):
        if mode == 1:
            u.mem_write(PLAN, struct.pack("<II", 1, 1))
        else:
            select(u, sym, mode)
            assert call(u, sym["menu_plan"], MENU, 1, PLAN) == 0
        u.mem_write(BASE, struct.pack("<9h387H", *IDENTITY, *RAMP))
        assert call(u, sym["film_prepare"], PLAN, BASE, OUT) == 0
        mix = bytes(u.mem_read(OUT, 18))
        coeffs = struct.unpack("<9h", mix)
        if hp:
            hp.mem_write(MIX, mix)
        for _ in range(64):
            base = [rng.randint(-2048, 2048) for _ in range(9)]
            raw = struct.pack("<9h", *base)
            u.mem_write(BASE, raw)
            assert call(u, sym["film_prepare"], PLAN, BASE, OUT) == 0
            actual = bytes(u.mem_read(OUT, 18))
            assert struct.unpack("<9h", actual) == tuple(product(coeffs, base))
            if hp:
                hp.mem_write(BASE, raw)
                call(hp, 0x10000, BASE, MIX, BASE, 10)
                assert actual == hp.mem_read(BASE, 18)
            count += 1
        pixels = bytes(rng.randrange(256) for _ in range(3 * 64))
        u.mem_write(BASE, pixels)
        assert call(u, sym["film_row"], PLAN, BASE, 64) == 0
        result = u.mem_read(BASE, len(pixels))
        assert (pixels == result) == (mode < 2)
        if mode == 4:
            assert result[::3] == result[1::3] == result[2::3]
    print(
        f"TI925T menu, RGB rows and {count} matrix products passed. HP comparison {bool(hp)}"
    )


if __name__ == "__main__":
    check(*sys.argv[1:])

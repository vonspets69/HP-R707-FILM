"""Check the Color selector and list using isolated stock ARM menu routines."""

import struct
import sys
import zlib
from pathlib import Path

from check_arm import BASE, MENU, OUT, PLAN, STACK, call, cpu, load_build
from check_stock import reference
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_SP,
)

ORIGIN = 0x8000000 - 0x2984


def run(hp, start, end):
    hp.emu_start(ORIGIN + start, ORIGIN + end, count=2000)
    assert hp.reg_read(UC_ARM_REG_PC) == ORIGIN + end


def check(elf, firmware):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    hp = reference(firmware)
    data = Path(firmware).read_bytes()
    text = zlib.decompress(data[0x348A50:0x34D717]).decode("utf-16le").split(chr(0))
    app = cpu()
    sym = load_build(app, elf)
    selector = 0x56
    hp.mem_write(BASE + 0x20, struct.pack("<H", selector))
    hp.reg_write(UC_ARM_REG_R0, BASE)
    hp.reg_write(UC_ARM_REG_R1, 0)
    hp.reg_write(UC_ARM_REG_SP, STACK)
    run(hp, 0x259674, 0x282F64)
    assert text[hp.reg_read(UC_ARM_REG_R0)] == "Color"
    for stock in range(3):
        hp.reg_write(UC_ARM_REG_SP, STACK)
        hp.reg_write(UC_ARM_REG_R0, BASE)
        hp.reg_write(UC_ARM_REG_R1, OUT)
        hp.mem_write(OUT + 0x350, struct.pack("<H", stock))
        run(hp, 0x259CB8, 0x2843A4)
        assert hp.reg_read(UC_ARM_REG_R3) == stock
        list_id = hp.reg_read(UC_ARM_REG_R1)
        assert list_id == 0x6E
        call(app, sym["menu_init"], MENU)
        assert call(app, sym["menu_open_color"], MENU, selector, stock) == 1
        assert call(app, sym["menu_color"], MENU, 1, PLAN) == 0
        assert struct.unpack("<III", app.mem_read(PLAN, 12)) == (0, 0, stock)
        assert call(app, sym["menu_key"], MENU, 4) == 3

    # Use a zeroed list object to isolate the dispatch from UI allocation.
    hp.reg_write(UC_ARM_REG_R4, BASE)
    hp.reg_write(UC_ARM_REG_R5, 1)
    hp.reg_write(UC_ARM_REG_R6, 0)
    hp.reg_write(UC_ARM_REG_SP, STACK)
    hp.mem_write(STACK + 4, struct.pack("<H", list_id))
    run(hp, 0x2844A0, 0x284ED0)
    # Model localization by returning numeric IDs in place of string pointers.
    pc = 0x284ED0
    for _ in range(4):
        run(hp, pc, 0x282F64)
        pc = hp.reg_read(UC_ARM_REG_LR) - ORIGIN
    run(hp, pc, 0x285644)
    ids = struct.unpack("<5I", hp.mem_read(hp.reg_read(UC_ARM_REG_R1), 20))
    assert ids[-1] == 0
    original = [text[i] for i in ids[:4]]
    assert original == ["Full Color", "Black & White", "Sepia", "Help..."]
    labels = []
    for row in range(17):
        value = call(app, sym["menu_id"], row)
        ptr = call(app, sym["menu_label"], value)
        labels.append(bytes(app.mem_read(ptr, 24)).split(b"\0")[0].decode())
    assert labels[:3] + labels[-1:] == original
    assert labels[3:-1] == [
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
    ]
    print(
        f"Color {selector:#x}, list {list_id:#x}, three selections, original rows and Help verified"
    )
    print(" / ".join(labels))


if __name__ == "__main__":
    check(*sys.argv[1:])

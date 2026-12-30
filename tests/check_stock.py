"""Feed a simulated R707 color setup into the ARM film module, offline only."""

import hashlib
import struct
import sys
from pathlib import Path

from check_arm import (
    BASE,
    FW_HASH,
    IDENTITY,
    MENU,
    OUT,
    PLAN,
    RAMP,
    STACK,
    call,
    cpu,
    load_build,
)
from unicorn import UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

# A private Unicorn instance. All peripheral writes land in ordinary scratch RAM.
BANK = 0x1087C0
TABLE = BANK + 0xAC
MARKER = b"\xed" * 260
UNITY = (4096,) * 3
TINT = (4464, 3686, 2826)


def reference(path):
    fw = Path(path).read_bytes()
    if hashlib.sha256(fw).hexdigest() != FW_HASH:
        raise ValueError("Requires the exact R707 2.00.24 image")
    u = cpu()
    u.mem_map(0x8000000, 0x450000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(0x8000000, fw[0x2838:0x560EC])
    u.mem_write(0x80538B4, fw[0x56238:])
    u.mem_map(0x108000, 0x1000)
    # Model a previously constructed configuration object and two input blocks.
    u.mem_write(0x8147B44, struct.pack("<I", MENU))
    u.mem_write(MENU, struct.pack("<I", 0x8148F88))
    u.mem_write(PLAN, struct.pack("<II", BASE, OUT))
    return u


def stock(u, mode, gamma, matrix):
    u.mem_write(BASE + 0x5B6, struct.pack("<9h", *matrix))
    u.mem_write(BASE + 0x7F8, struct.pack("<130H", *RAMP[:129], 123))
    u.mem_write(BASE + 0xA58, struct.pack("<3H", *gamma))
    u.mem_write(OUT + 0x94C, struct.pack("<I", mode))
    u.mem_write(TABLE, MARKER * 3)
    for reg, value in [
        (UC_ARM_REG_R3, BASE),
        (UC_ARM_REG_R4, PLAN),
        (UC_ARM_REG_R7, BANK),
        (UC_ARM_REG_SP, STACK),
    ]:
        u.reg_write(reg, value)
    # Stop at the epilogue, before the enclosing frame would be restored.
    origin = 0x8000000 - 0x2984
    end = origin + 0x219978
    u.emu_start(origin + 0x2197C0, end, count=500000)
    assert u.reg_read(UC_ARM_REG_PC) == end
    mix = bytes(u.mem_read(BANK + 0x5E, 18))
    shared = struct.unpack("<H", u.mem_read(BANK + 0xAA, 2))[0]
    tables = [bytes(u.mem_read(TABLE + i * 260, 260)) for i in range(3)]
    if gamma == UNITY:
        assert shared == 1 and tables[1:] == [MARKER, MARKER]
        assert tables[0] == struct.pack("<130H", *RAMP[:129], 123)
    else:
        assert shared == 0
        assert all(t[-2:] == MARKER[-2:] for t in tables)
        assert len(set(tables)) == 3
        assert all(max(struct.unpack("<129H", t[:258])) <= 4095 for t in tables)
    # Ignore the extra shared word. Never reinterpret it as a node.
    return (1 if shared else 3), mix + b"".join(t[:258] for t in tables)


def check(elf, firmware):
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    hp, app = reference(firmware), cpu()
    sym = load_build(app, elf)
    cases = 0
    for matrix in (IDENTITY, [1200, -130, -46, -140, 1320, -156, 18, -128, 1134]):
        for color, gamma in [(0, UNITY), (0, TINT), (1, UNITY), (2, TINT)]:
            tables, data = stock(hp, color, gamma, matrix)
            rows = struct.unpack("<9h", data[:18])
            if color:
                assert rows[:3] == rows[3:6] == rows[6:]
            else:
                assert rows == tuple(matrix)
            app.mem_write(BASE, data)
            call(app, sym["menu_init"], MENU)
            for mode in range(7):
                call(app, sym["menu_key"], MENU, 0)
                if mode:
                    call(app, sym["menu_key"], MENU, 2)
                call(app, sym["menu_key"], MENU, 3)
                assert call(app, sym["menu_plan"], MENU, 1, PLAN) == 0
                app.mem_write(OUT, bytes([0xA5]) * 792)
                result = call(app, sym["film_capture"], PLAN, color, tables, BASE, OUT)
                assert app.mem_read(BASE, 792) == data
                if color or mode < 2:
                    assert result == 0 and app.mem_read(OUT, 792) == bytes([0xA5]) * 792
                else:
                    assert result == 1
                    # Compare with explicit expansion of the shared table.
                    expanded = data if tables == 3 else data[:18] + data[18:276] * 3
                    app.mem_write(0x43000, expanded)
                    assert call(app, sym["film_prepare"], PLAN, 0x43000, 0x44000) == 0
                    assert app.mem_read(OUT, 792) == app.mem_read(0x44000, 792)
                cases += 1
    print(f"{cases} isolated stock setup / ARM film selections passed")


if __name__ == "__main__":
    check(*sys.argv[1:])

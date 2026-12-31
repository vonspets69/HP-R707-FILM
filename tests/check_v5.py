"""Replay actual HP setup paths on the serialized Film build, no peripherals."""

import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

from check_arm import BASE, IDENTITY, OUT, PLAN, RAMP, STACK, STOP, call
from check_color import ORIGIN
from check_color_ok import check as ok
from check_linked import choose, layout, menu, setup, words
from check_live_color import check as live
from check_stock import BANK, TABLE
from check_v3 import boot
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UcError
from unicorn.arm_const import (
    UC_ARM_REG_FP,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

V4 = Path("build/film-v4/R707-FILM-OFFLINE-UNVERIFIED.fwi")
FW = Path("build/R707-FILM-OFFLINE-UNVERIFIED.fwi")
CAST = (1136, -96, -16, -92, 1208, -92, 48, -170, 1146)


def draw(u, path, matrix, sp, native=0, config=OUT):
    # Start where each HP routine loads the matrix for its output.
    # Preserve the actual offsets between the local stack and saved frame.
    start, end, frame, base, mix, table = {
        "main": (0x2197C0, None, 216, BANK, BANK + 0x5E, TABLE),
        "app4": (0x21A6CC, 0x21A878, 164, 0x1082E8, 0x10830C, 0x108324),
        "exif": (0x21AAB0, 0x21AC74, 184, BANK, BANK + 0x5E, TABLE),
    }[path]
    u.mem_write(0x108000, b"\xed" * 4096)
    u.mem_write(sp - 512, b"\x75" * 1024)
    words(u, PLAN, BASE, config)
    words(u, config + 0x94C, native)
    u.mem_write(BASE + 0x5B6, struct.pack("<9h", *matrix))
    u.mem_write(BASE + 0x7F8, struct.pack("<130H", *RAMP[:129], 123))
    u.mem_write(BASE + 0xA58, struct.pack("<3H", 4096, 4096, 4096))
    u.reg_write(UC_ARM_REG_FP, sp + frame)
    u.reg_write(UC_ARM_REG_SP, sp)
    if path == "main":
        words(u, sp + 168, *([0] * 10), sp + 220, STOP)
        u.reg_write(UC_ARM_REG_R3, BASE)
        u.reg_write(UC_ARM_REG_R4, PLAN)
        u.reg_write(UC_ARM_REG_R7, base)
    elif path == "app4":
        u.reg_write(UC_ARM_REG_R4, base)
        u.reg_write(UC_ARM_REG_R5, BASE)
        u.reg_write(UC_ARM_REG_R6, 1234)
        words(u, sp + 0xB0, config)
        words(u, sp + 0x1C, base)
    else:
        u.reg_write(UC_ARM_REG_R5, base)
        u.reg_write(UC_ARM_REG_R6, BASE)
        words(u, sp + 0xC4, config)
        # 0x21aab4 and 0x21aac4 complete two unrelated parameter stores.
        u.reg_write(UC_ARM_REG_R0, 0)
    saved_frame = bytes(u.mem_read(sp + frame - 48, 64))
    live_size = {"main": 0, "app4": 32, "exif": 36}[path]
    live_locals = bytes(u.mem_read(sp, live_size)) if live_size else b""
    accesses = set()

    def trace(uc, access, addr, size, value, ctx):
        if 0x9EE88 <= uc.reg_read(UC_ARM_REG_PC) - ORIGIN < 0x9F6CC:
            accesses.update(range(addr, addr + size))

    h = u.hook_add(UC_HOOK_MEM_WRITE, trace)
    try:
        until = ORIGIN + end if end else STOP
        u.emu_start(ORIGIN + start, until, count=500000)
        assert u.reg_read(UC_ARM_REG_PC) == until
    finally:
        u.hook_del(h)
    assert bytes(u.mem_read(sp + frame - 48, 64)) == saved_frame
    if live_size:
        assert bytes(u.mem_read(sp, live_size)) == live_locals
    assert u.reg_read(UC_ARM_REG_SP) == (sp if end else sp + 220)
    if path == "app4":
        assert (u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R0 + 1)) == (
            1234,
            base,
        )
    if path == "exif":
        assert u.reg_read(UC_ARM_REG_R0) == 0
        assert bytes(u.mem_read(sp + 0x14, 16)) == b"\x75" * 16
    allowed = set(range(mix, mix + 18)) | {table - 2, table - 1}
    for c in range(3):
        allowed.update(range(table + c * 260, table + c * 260 + 258))
    outside_stack = {a for a in accesses if not sp - 512 <= a < sp + frame - 48}
    assert outside_stack <= allowed, (path, sorted(outside_stack - allowed)[:4])
    depth = sp - min([sp] + [a for a in accesses if a < sp])
    return (
        struct.unpack("<9h", u.mem_read(mix, 18)),
        int.from_bytes(u.mem_read(table - 2, 2), "little"),
        [struct.unpack("<129H", u.mem_read(table + 260 * c, 258)) for c in range(3)],
    ), depth


def test_output(data, path):
    ref = boot(V4.read_bytes())
    u = boot(data)
    depths = []
    for row in [5, 3, 4, 6, 7, 8, 9, 0]:
        assert choose(ref, row) == choose(u, row) == (0, 0)
        for matrix in (IDENTITY, CAST):
            baseline = setup(ref, 0, matrix)
            for sp in (STACK, STACK - 4):
                result, depth = draw(u, path, matrix, sp)
                assert result == baseline, (
                    path,
                    row,
                    "v4 main JPEG settings mismatch",
                    result[0],
                )
                depths.append(depth)
    return max(depths)


def test_native_priority(data):
    # A My Mode restore can change HP Color independently of the Film byte.
    u = boot(data)
    choose(u, 6)
    for mode in [1, 2]:
        stock = setup(
            boot(Path("../HP-R707/unpacked/tahiPP1t.fwi").read_bytes()), mode, IDENTITY
        )
        assert setup(u, mode, IDENTITY) == stock, "Film overrides current HP effect"


def no_focus_list(data):
    u = boot(data)
    names = menu(u)
    layout(u, 0, 0, names, True)
    p = 0x44000
    words(u, p + 0x20, 0x56)
    words(u, p + 0x84, BASE)
    words(u, p + 0xC0, 0)

    # Use HP's own focus setter, list vtable and both getters. The only
    # assumed condition is a pending event when the focus has been cleared.
    words(u, BASE + 0x3C, ORIGIN + 0x168588)
    words(u, BASE + 0x6C, 0x4A000)
    call(u, ORIGIN + 0x344FAC, BASE, 0)
    assert call(u, ORIGIN + 0x283E3C, BASE) == 0
    assert call(u, ORIGIN + 0x344A18, BASE) == 0xFFFFFFFF
    return u, p


def test_browse(data):
    u, p = no_focus_list(data)
    for restore in [0, 1]:
        assert call(u, ORIGIN + 0x25C65C, p, restore, limit=400) == 1
        assert not any(u.mem_read(p + 0xC0, 4))
    # Other selectors must still reach HP's normal lookup.
    words(u, p + 0x20, 0x53)
    u.reg_write(UC_ARM_REG_R0, p)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_LR, STOP)
    u.emu_start(ORIGIN + 0x25C65C, ORIGIN + 0x25C688, count=40)
    assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x25C688


def test_empty_ok(data):
    u, p = no_focus_list(data)

    # Enter just before HP reads the list and calls the item getter.
    # Return HP's own "no action" code before looking up Help or dispatching.
    def resource(uc, pc, size, ctx):
        uc.reg_write(UC_ARM_REG_R0, BASE)
        uc.reg_write(UC_ARM_REG_PC, pc + 4)

    site = ORIGIN + 0x25B220
    u.hook_add(UC_HOOK_CODE, resource, begin=site, end=site)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R0, 0)
    u.reg_write(UC_ARM_REG_R4, p)
    u.emu_start(ORIGIN + 0x25B1F0, ORIGIN + 0x25B5B0, count=60)
    assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x25B5B0
    assert u.reg_read(UC_ARM_REG_R0) == 0xFFFFFFFF
    assert u.reg_read(UC_ARM_REG_SP) == STACK


def test_domain(data):
    """Use archived v4 as the oracle, including integer rounding and rollback."""
    import random

    from unicorn.arm_const import UC_ARM_REG_R8

    rng = random.Random(707)
    old, new = boot(V4.read_bytes()), boot(data)

    def finish(u, block):
        u.mem_write(BANK, bytes(block))
        u.reg_write(UC_ARM_REG_R7, BANK)
        u.reg_write(UC_ARM_REG_R8, 0)
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.reg_write(UC_ARM_REG_FP, STACK + 216)
        words(u, STACK + 168, *([0] * 10), STACK + 220, STOP)
        u.emu_start(ORIGIN + 0x219978, STOP, count=100000)
        assert u.reg_read(UC_ARM_REG_PC) == STOP
        return bytes(u.mem_read(BANK, len(block)))

    count = 0
    for row in range(3, 10):
        for u in (old, new):
            choose(u, row)
        for shared in (0, 1):
            for start in range(0, 4096, 129):
                block = bytearray(b"\xd2" * 0x3BC)
                struct.pack_into(
                    "<9h", block, 0x5E, *(rng.randint(-2000, 2000) for _ in range(9))
                )
                struct.pack_into("<H", block, 0xAA, shared)
                for c in range(3):
                    struct.pack_into(
                        "<129H",
                        block,
                        0xAC + 260 * c,
                        *[(start + i + c * 251) % 4096 for i in range(129)],
                    )
                assert finish(old, block) == finish(new, block), (row, shared, start)
                count += 1
            invalid = block.copy()
            struct.pack_into("<H", invalid, 0xAC + 256, 4096)
            assert finish(new, invalid) == invalid
            invalid = block.copy()
            struct.pack_into("<H", invalid, 0xAA, 2)
            assert finish(new, invalid) == invalid
    for u in (old, new):
        choose(u, 6)
    struct.pack_into("<9h", block, 0x5E, 32767, 0, 0, -32768, 0, 0, -32768, 0, 0)
    assert finish(old, block) == finish(new, block) == block
    return count


def check(data):
    assert __debug__
    assert (
        sha256(V4.read_bytes()).hexdigest()
        == "c524e39c0fff9bc2a8c2096420b034b2e5bdd513c3c28440db59085ecbff67b1"
    )
    result = {}
    failures = []
    for path in ["main", "app4", "exif", "browse", "native", "empty_ok"]:
        try:
            if path == "empty_ok":
                test_empty_ok(data)
            elif path == "native":
                test_native_priority(data)
            elif path == "browse":
                test_browse(data)
            else:
                result[path] = test_output(data, path)
                assert result[path] == 0, ("extra stack outside HP frame", result[path])
        except (UcError, AssertionError) as e:
            failures.append((path, str(e)))
    if failures:
        raise AssertionError(failures)
    return {
        "sha256": sha256(data).hexdigest(),
        "extra_stack_bytes": result,
        "table_cases": test_domain(data),
        "output_comparisons": 96,
        "ok": ok(data),
        "hover": live(data, commit_only=True),
        "hardware": False,
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    print(
        json.dumps(
            check((Path(sys.argv[1]) if len(sys.argv) > 1 else FW).read_bytes()),
            indent=2,
        )
    )

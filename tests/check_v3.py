"""Exercise serialized R707 Film Image Quality, Color and EXIF on TI925T."""

import hashlib
import struct
from pathlib import Path

from check_arm import BASE, IDENTITY, OUT, STACK, cpu
from check_color import ORIGIN, run
from check_fwi import read_record
from check_linked import RAW_FLAG, choose, menu, quality, setup, words
from PIL import Image
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R9,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)


def boot(data):
    u = cpu()
    u.mem_map(0x108000, 4096)
    u.mem_map(0x8000000, 0x370000)
    for start, kind in [(0x2810, "B"), (0x56210, "E")]:
        rec = read_record(data, start, kind)
        u.mem_write(rec.fields[4], rec.payload)
    return u


def labels(u):
    # Return numeric resource IDs for HP's localized pointers.
    for reg, value in [
        (UC_ARM_REG_SP, STACK),
        (UC_ARM_REG_R4, BASE),
        (UC_ARM_REG_R5, 1),
        (UC_ARM_REG_R6, 0),
        (UC_ARM_REG_R9, 0),
        (UC_ARM_REG_R10, OUT),
    ]:
        u.reg_write(reg, value)
    words(u, STACK + 4, 0x6A)
    at = 0x2844A0
    for _ in range(7):
        run(u, at, 0x282F64)
        at = u.reg_read(UC_ARM_REG_LR) - ORIGIN
    run(u, at, 0x285644)
    assert u.reg_read(UC_ARM_REG_R2) == OUT
    start = u.reg_read(UC_ARM_REG_R1)
    ids = struct.unpack("<9I", u.mem_read(start, 36))
    assert ids[:6] == (0x273F, 0x273F, 0x2740, 0x2741, 0x2742, 0x88)
    assert ids[7:] == (0x45, 0)
    assert bytes(u.mem_read(ids[6], 30)).decode("utf-16le") == "5MP RAW + JPEG\0"
    assert start == u.reg_read(UC_ARM_REG_SP)
    run(u, 0x2852E8, 0x284598)
    assert u.reg_read(UC_ARM_REG_SP) == STACK


def focus(u, stored, expected):
    words(u, BASE + 0x20, 0x58)
    words(u, OUT + 0x364, stored)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R0, BASE)
    u.reg_write(UC_ARM_REG_R1, OUT)
    run(u, 0x259CB8, 0x2843A4)
    assert u.reg_read(UC_ARM_REG_R1) == 0x6A
    assert u.reg_read(UC_ARM_REG_R3) == u.reg_read(UC_ARM_REG_R5) == expected


def exif(u):
    # Synthetic output descriptor, no shutter or SD operations. Execute HP
    # from its EXIF prologue through the final IFD0 directory count store.
    dst, info = 0x46000, 0x4F000
    u.mem_write(dst, bytes(0x8800))
    u.mem_write(info, bytes(0x800))
    u.mem_write(info + 0x30, b"hp photosmart R707\0")
    words(u, info + 0x2C, info + 0x300)
    u.mem_write(info + 0x300, b"Hewlett-Packard\0")
    for i, v in enumerate([dst, info, 0, 0]):
        u.reg_write(UC_ARM_REG_R0 + i, v)
    u.reg_write(UC_ARM_REG_SP, STACK)

    def notify(uc, pc, size, context):
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, pc + 4)

    site = ORIGIN + 0x1F3B64
    hook = u.hook_add(UC_HOOK_CODE, notify, begin=site, end=site)
    try:
        u.emu_start(ORIGIN + 0x1F347C, ORIGIN + 0x1F42E0, count=50000)
        assert u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x1F42E0
    finally:
        u.hook_del(hook)
    return bytes(u.mem_read(dst + 16, 1024))


def check(data, expected=10):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    u = boot(data)
    original = Path("../HP-R707/unpacked/tahiPP1t.fwi").read_bytes()
    base = exif(boot(original))
    labels(u)
    colors = menu(u)[:-1]
    assert len(colors) == expected
    for i in range(6):
        quality(u, 6)
        focus(u, 0, 6)
        quality(u, i)
        focus(u, i, i)
    reference = {}
    for raw in (0, 1):
        for row, name in enumerate(colors):
            native = row if row < 3 else 0
            assert choose(u, row) == (native, raw)
            state = setup(u, native, IDENTITY)
            assert reference.setdefault(row, state) == state
            quality(u, 6 if raw else 0)
            assert setup(u, native, IDENTITY) == state
            assert int.from_bytes(u.mem_read(RAW_FLAG, 4), "little") == raw
            header = exif(u)
            assert (
                header[:14] == base[:14]
                and int.from_bytes(header[14:16], "little") == 10
            )
            assert header[28:140] == base[16:128] and header[380:] == base[380:]
            assert struct.unpack_from("<HHII", header, 16) == (
                270,
                2,
                len(name) + 1,
                350,
            )
            assert 4 < len(name) + 1 <= 24 and name.isascii()
            meta = Image.Exif()
            meta.load(header)
            assert (
                meta[270] == name
                and meta[271] == "Hewlett-Packard"
                and meta[272] == "hp photosmart R707"
            )
        quality(u, 6 if not raw else 0)
    print(hashlib.sha256(data).hexdigest())
    print(
        f"Quality list, 12 preset changes, {2 * expected} independent JPEG/RAW settings and IFD0 names verified"
    )


if __name__ == "__main__":
    check(Path("build/R707-FILM-OFFLINE-UNVERIFIED.fwi").read_bytes())

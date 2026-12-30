"""Offline page-order and readback test for the R707 stock updater loops.

Only the loop instructions and RAM data are mapped. Device calls terminate
in a Python dictionary. No bootloader, storage driver or device access.
"""

import struct

from check_arm import STACK, cpu
from check_startup import BASE, HEADER, require
from unicorn import UC_HOOK_CODE, UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R8,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

ORIGIN = BASE - HEADER.size
PAGE = 512
IO = ORIGIN + 0x388


def pages(image, corrupt=False, *, events=None):
    bundle, ptr = struct.unpack_from("<II", image, 0x3FDFF8)
    length = struct.unpack_from("<I", image, ptr - ORIGIN)[0]
    start = bundle - ORIGIN
    require((start, length) == (0x2810, 0x3F7000), "Unexpected bundle")
    u = cpu()
    u.mem_map(BASE, 0x420000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(bundle, image[start : start + length])
    for begin, end in ((0x41EC34, 0x41EDC8), (0x41F00C, 0x41F208)):
        u.mem_write(ORIGIN + begin, image[begin:end])

    def word(address, value):
        u.mem_write(address, struct.pack("<I", value))

    # Synthetic stack frame with no progress callback. Synthetic block map
    # starts at block 1 and has no bad blocks.
    u.reg_write(UC_ARM_REG_R4, 0x41000)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R10, length)
    word(STACK + 0xC, 0x42000)
    word(0x42000, 0x42100)
    word(STACK + 0x10, 1)
    word(STACK + 0xA38, bundle)
    u.mem_write(STACK + 0x238, b"\xff" * 2048)
    store = {}
    reads = []
    blocks = []

    def io_boundary(uc, pc, size, context):
        resume = uc.reg_read(UC_ARM_REG_LR)
        caller = resume - ORIGIN - 4
        addr = uc.reg_read(UC_ARM_REG_R1)
        page = uc.reg_read(UC_ARM_REG_R2)
        if caller == 0x41EC98:
            require(addr == 1 + len(blocks), "Unexpected block order")
            blocks.append(addr)
            if events is not None:
                events.append(("block", addr, None))
        elif caller == 0x41ED10:
            require(
                page == 32 + len(store) and addr == bundle + PAGE * len(store),
                "Write order",
            )
            require(
                addr + PAGE <= bundle + length and page // 32 == blocks[-1],
                "Write bound",
            )
            store[page] = bytes(uc.mem_read(addr, PAGE))
            if events is not None:
                events.append(("page", page, store[page]))
        elif caller == 0x41F08C:
            require(page == 32 + len(reads) and addr == STACK + 0x38, "Read order")
            uc.mem_write(addr, store[page])
            reads.append(page)
        else:
            raise ValueError(f"Unmodeled driver call from {caller:#x}")
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, resume)

    u.hook_add(UC_HOOK_CODE, io_boundary, begin=IO, end=IO)
    u.emu_start(ORIGIN + 0x41EC34, ORIGIN + 0x41EDC8, count=1000000)
    require(u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x41EDC8, "Write loop budget")
    require(b"".join(store.values()) == image[start : start + length], "Page mismatch")
    if corrupt:
        # Disturb one bit of a copy in virtual storage. No file is edited.
        index = 0x9EE88 - start
        page = 32 + index // PAGE
        temp = bytearray(store[page])
        temp[index % PAGE] ^= 1
        store[page] = bytes(temp)
    # Enter the isolated byte comparison with fresh counters.
    u.reg_write(UC_ARM_REG_R8, 0)
    word(STACK + 0x1C, 0)

    def mismatch(uc, *unused):
        uc.emu_stop()

    u.hook_add(UC_HOOK_CODE, mismatch, begin=ORIGIN + 0x41F10C, end=ORIGIN + 0x41F10C)
    u.emu_start(ORIGIN + 0x41F00C, ORIGIN + 0x41F208, count=100000000)
    if corrupt:
        require(
            u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x41F10C
            and u.reg_read(UC_ARM_REG_R0) == index,
            "Missed readback error",
        )
        return {"error_detected_at_bundle_byte": index}
    require(
        u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x41F208
        and len(reads) == len(store) == length // PAGE,
        "Incomplete readback",
    )
    return {
        "pages_written": len(store),
        "pages_compared": len(reads),
        "blocks": len(blocks),
        "page_size": PAGE,
    }

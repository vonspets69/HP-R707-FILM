"""Check the two stock ARM startup paths offline. No devices or storage mapped."""

import hashlib
import struct
import sys
from pathlib import Path

from check_arm import FW_HASH, cpu
from unicorn import UC_HOOK_MEM_READ_UNMAPPED, UC_PROT_EXEC, UC_PROT_READ, UcError
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

HEADER = struct.Struct(">16sI4sIIII")
BASE = 0x08000000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def image(data, start):
    label, span, kind, size, base, sp, entry = HEADER.unpack_from(data, start)
    require(label == b"HPDCFW31Platform" and kind[:1] == b"B", "Wrong platform")
    require(base == BASE and size + HEADER.size <= span <= len(data) - start, "Extent")
    require(base <= entry < base + size, "Entry outside payload")
    at = start + HEADER.size
    return data[at : at + size], sp, entry


def trace(payload, sp, entry):
    # The first peripheral read is deliberately unmapped. No boot ROM or
    # device behavior is assumed. The first jump must match the header.
    u = cpu()
    u.mem_map(BASE, (len(payload) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(BASE, payload)
    u.reg_write(UC_ARM_REG_SP, sp)
    u.emu_start(BASE, entry, count=1)
    require(u.reg_read(UC_ARM_REG_PC) == entry, "Unexpected reset jump")
    reads = []

    def boundary(uc, access, addr, size, value, context):
        reads.append((uc.reg_read(UC_ARM_REG_PC) - entry, addr, size))
        return False

    u.hook_add(UC_HOOK_MEM_READ_UNMAPPED, boundary)
    try:
        u.emu_start(entry, BASE + len(payload), count=64)
    except UcError:
        if not reads:
            raise
    require(reads == [(0x8C, 0x30B06, 2)], "Unexpected first hardware dependency")
    return reads[0]


def check(data):
    require(
        hashlib.sha256(data).hexdigest() == FW_HASH,
        "Unknown image. Expected stock R707 2.00.24",
    )
    outer, sp, entry = image(data, 0)
    require(len(outer) + HEADER.size == len(data), "Outer size")
    # Two linked literals used by the package's updater point to the inner
    # record and a separate length word in the outer payload.
    record, length_ptr = struct.unpack_from("<II", data, 0x3FDFF8)
    length = struct.unpack_from("<I", outer, length_ptr - BASE)[0]
    offset = record - BASE + HEADER.size
    require((offset, length) == (0x2810, 0x3F7000), "Embedded bundle")
    inner, inner_sp, inner_entry = image(data, offset)
    require(b"@(#)FWRevTag: 2.00.24 " in inner, "Camera revision")
    require(
        b"@(#)FWRevTag: untagged" in outer[record - BASE + length :], "Updater revision"
    )
    require(b"FirmwareBurner" in outer[record - BASE + length :], "Updater")
    for title, payload, stack, pc in [
        ("Stock updater", outer, sp, entry),
        ("Camera 2.00.24", inner, inner_sp, inner_entry),
    ]:
        require(
            b"@(#)FWImageType: RAM" in payload[pc - BASE : pc - BASE + 160],
            "Image type",
        )
        delta, addr, size = trace(payload, stack, pc)
        print(
            f"{title} / RAM / entry {pc:#x} / stopped at +{delta:#x} before {size}-byte read {addr:#x}"
        )
    print("Both payloads share the same base. Card boot and recovery are untested.")


if __name__ == "__main__":
    check(Path(sys.argv[1]).read_bytes())

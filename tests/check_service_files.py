"""Run R707 service file tests against RAM only. No SD, NOR or USB I/O."""

import argparse
import json
import struct
from pathlib import Path

from check_arm import STACK, STOP, cpu
from check_boot_info import B, E, evidence
from check_fwi import roundtrip
from check_startup import BASE, require
from unicorn import UC_HOOK_CODE, UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

NAND = r"C:\HP_112A"
CARD = r"B:\HP_1127"
EXPECTED = struct.pack("<65535H", *range(65535))
START, END = 0x1A2860, 0x1A8500
PATHS = {NAND: (0x5B89C, 0x1A51E8, 0x144EA4), CARD: (0x5B8A8, 0x1A6A5C, 0x14555C)}
CREATE, WRITE, CLOSE, OPEN, READ, CLEAN, ERROR = (
    0x3734C,
    0x15D80,
    0x15EBC,
    0x15C80,
    0x15D18,
    0x37140,
    0x336C0,
)
PRINT, CLEAR = 0x33698, 0x37E48


def crosscheck(raw, rea):
    paths = evidence(rea, "service-paths", "inspect_file_strings")
    scan = evidence(rea, "service-io-arm", "inspect_firmware_mmio")
    require(
        scan["scan_range"] == {"start": START, "end": END}
        and int(scan["base_address"], 16) == E
        and scan["architecture"] == "arm-a32",
        "Wrong scan",
    )
    for path, (offset, _, _) in PATHS.items():
        require(
            any(s["value"] == path and s["offset"] == offset for s in paths["strings"]),
            "Path evidence",
        )
        items = [x for x in scan["accesses"] if int(x["address"], 16) == E + offset]
        require(len(items) == 4, "Unexpected path loads")
        for item in items:
            slot = item["source"]["pool_offset"]
            require(
                struct.unpack_from("<I", raw, slot)[0] == E + offset, "Pool mismatch"
            )
    names = evidence(rea, "stock-strings-all", "inspect_file_strings")
    labels = {(s["offset"], s["value"].strip()) for s in names["strings"]}
    for pair in (
        (0x144EA4, "Test 1: NAND FLASH MEMORY"),
        (0x14555C, "Test 8: MEMORY CARD"),
        (0x144C94, "Test 12: FLASH MEMORY"),
        (0x2268C, r"B:\HP_CALS.DAT"),
        (0x2310C, '<?xml version="1.0"?>'),
        (0x2321C, "</calibrations>"),
    ):
        require(pair in labels, "Missing REA service label")
    # Only direct A32 BL calls to this particular write function.
    found = []
    for i in range(START, END, 4):
        w = struct.unpack_from("<I", raw, i)[0]
        if (w >> 24) & 15 == 11:
            displacement = ((w & 0xFFFFFF) ^ 0x800000) - 0x800000
            if E + i + 8 + 4 * displacement == B + WRITE:
                found.append(i)
    require(found == [0x1A5278, 0x1A6AEC], "Review changed service writers")
    return [hex(k) for k in found]


def flash_test_bounds(raw):
    """Decode just the two address additions statically. Never run Test 12."""

    def delta(at, dest):
        w = struct.unpack_from("<I", raw, at)[0]
        require(w >> 12 == 0xE2800 + dest, "Expected ARM ADD Rd, R0, immediate")
        amount = w & 255
        rotate = ((w >> 8) & 15) * 2
        return ((amount >> rotate) | (amount << (32 - rotate))) & 0xFFFFFFFF

    low, high = delta(0x1A4D28, 5), delta(0x1A4D3C, 0)
    require(low == 0x4000 and high == 0x10000, "Flash test range")
    return {"start_offset": low, "end_offset_exclusive": high, "executed": False}


def run(records, path, quiet=False, corrupt=False):
    offset, entry, title = PATHS[path]
    u = cpu()
    u.mem_map(BASE, 0x370000, UC_PROT_EXEC | UC_PROT_READ)
    u.mem_write(BASE, records[1].payload + records[2].payload)
    view = 0x44000
    # Deliberately invalid driver pointer. No NOR mapping is provided.
    u.mem_write(view + 0x10, struct.pack("<I", 0x02000000))
    buf = bytearray()
    position = 0
    events = []
    labels = []

    def boundary(uc, pc, size, context):
        nonlocal position
        op = pc - B
        a, b, c = (
            uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
        )
        result = 0
        if op in (CREATE, OPEN, CLEAN, ERROR):
            require(a == E + offset, "Unexpected file path")
        if op == CREATE:
            require(b == 1 and not events, "Create")
            uc.mem_write(c, struct.pack("<I", 31))
            events.append("create")
        elif op == WRITE:
            require(
                a == 31
                and events == ["create"]
                and STACK - 128 <= b < STACK
                and c == 2,
                "Write source",
            )
            buf.extend(uc.mem_read(b, c))
            result = c
        elif op == CLOSE:
            require(a in (31, 32), "Close")
            events.append("close")
        elif op == OPEN:
            require(b == c == 0 and events == ["create", "close"], "Reopen")
            require(buf == EXPECTED, "Unexpected payload")
            events.append("open")
            result = 32
        elif op == READ:
            require(
                a == 32
                and events[-1] == "open"
                and STACK - 128 <= b < STACK
                and c == 2
                and position + c <= len(buf),
                "Read",
            )
            data = buf[position : position + c]
            if corrupt and position == 14:
                data[0] ^= 1
            uc.mem_write(b, bytes(data))
            position += c
            result = c
        elif op == PRINT:
            labels.append(a)
        elif op == CLEAN:
            events.append("cleanup_request")
        elif op == ERROR:
            events.append("error")
        else:
            require(op == CLEAR, "Unexpected boundary")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for op in (CREATE, WRITE, CLOSE, OPEN, READ, CLEAN, ERROR, PRINT, CLEAR):
        u.hook_add(UC_HOOK_CODE, boundary, begin=B + op, end=B + op)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_LR, STOP)
    u.reg_write(UC_ARM_REG_R0, view)
    u.reg_write(UC_ARM_REG_R1, int(quiet))
    u.emu_start(E + entry, STOP, count=3500000)
    require(
        u.reg_read(UC_ARM_REG_PC) == STOP and u.reg_read(UC_ARM_REG_R0) == int(corrupt),
        "Service result",
    )
    require((not labels) if quiet else (E + title in labels), "Wrong title")
    require(
        events
        == [
            "create",
            "close",
            "open",
            "close",
            "error" if corrupt else "cleanup_request",
        ],
        "File order",
    )
    require(position == (16 if corrupt else len(EXPECTED)), "Readback length")
    return {
        "path": path,
        "quiet": quiet,
        "bytes_written": len(buf),
        "matches_counter_0_to_65534": buf == EXPECTED,
        "bytes_read": position,
        "result": events[-1],
    }


def check(folder):
    raw = (folder / "unpacked/tahiPP1t.fwi").read_bytes()
    _, records = roundtrip(raw)
    return {
        "direct_write_sites": crosscheck(raw, folder / "rea"),
        "test_12_static": flash_test_bounds(raw),
        "normal": [run(records, NAND), run(records, CARD), run(records, CARD, True)],
        "corrupt_eighth_word": run(records, CARD, True, True),
        "nor_mapped": False,
        "physical_io": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(check(p.parse_args().folder), indent=2))

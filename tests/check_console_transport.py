"""Stock R707 console and stream routing with inert emulated peripherals.

Runs only character I/O, port registration fragments and stream selectors.
No monitor session, command decoding, USB calls, NOR mapping or device access.
"""

import argparse
import json
import struct
from pathlib import Path

from check_arm import STACK, call, cpu
from check_boot_info import B, E
from check_fwi import roundtrip
from check_startup import BASE, require
from check_usb_diagnostics import scan
from unicorn import (
    UC_HOOK_CODE,
    UC_HOOK_MEM_READ,
    UC_HOOK_MEM_WRITE,
    UC_PROT_EXEC,
    UC_PROT_READ,
)
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)


def machine(records):
    u = cpu()
    u.mem_map(BASE, 0x370000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(BASE, records[1].payload + records[2].payload)
    return u


def ports(records, literals):
    result = {}
    for i in [0, 1]:
        u = machine(records)
        obj = 0x42000
        site = 0x2874C if not i else 0x287A8
        end = 0x28764 if not i else 0x287BC
        require(literals[site + 8] == B + 0x28884, "Unexpected UART callback")
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.reg_write(UC_ARM_REG_R0, obj)
        u.reg_write(UC_ARM_REG_R1, i)
        u.emu_start(B + 0x286EC, B + site, count=50)
        require(u.reg_read(UC_ARM_REG_PC) == B + site, "Port registration")
        name = bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0), 5)).decode("ascii")
        require(name == f"tty{i}:", "Port name")
        # Skip OS registration and stop before interrupt setup.
        u.emu_start(B + site + 4, B + end, count=10)
        require(u.reg_read(UC_ARM_REG_PC) == B + end, "Port assignment")
        result[name] = struct.unpack("<I", u.mem_read(obj + 0x198, 4))[0]
    require(len(set(result.values())) == 2, "Distinct port bases")
    return result


def console(records, devices):
    u = machine(records)
    reg = devices["tty1:"]
    u.mem_map(reg & ~4095, 4096)
    reads = []
    writes = []

    def read(uc, access, addr, size, value, ctx):
        require(
            size == 2 and addr in (reg, reg + 6, reg + 8), "Unexpected register read"
        )
        reads.append(addr - reg)

    def write(uc, access, addr, size, value, ctx):
        require(size == 2 and addr == reg, "Unexpected register write")
        writes.append(value)

    for event, cb in [(UC_HOOK_MEM_READ, read), (UC_HOOK_MEM_WRITE, write)]:
        u.hook_add(event, cb, begin=reg & ~4095, end=reg | 4095)
    # One synthetic character never passed to a command interpreter.
    u.mem_write(reg, struct.pack("<H", 0x1000 | ord("X")))
    u.mem_write(reg + 6, struct.pack("<H", 1))
    require(call(u, B + 0x25BE0) == ord("X") and reads == [6, 0], "Character input")
    u.mem_write(0x43000, b"OK\n\0")
    call(u, B + 0x25CE4, 0x43000)
    require(bytes(writes) == b"OK\r\n" and set(reads[2:]) == {8}, "Character output")
    return "tty1:"


def stream(records, literals, channel):
    u = machine(records)
    obj, buf, route = 0x42000, 0x43000, 0x42008
    u.mem_write(obj, struct.pack("<IBB", 7, 1, 1))
    shared = literals[0x33FAEC]
    require(shared == literals[0x33FBB4] == literals[0x33FC60], "USB stream object")
    u.mem_write(shared, struct.pack("<I", 0x44000))
    # Stub every transport. The firmware only sees a mock byte count.
    ends = {
        E + 0x31235C: ("USB debug", "read"),
        E + 0x3124F8: ("USB debug", "write"),
        B + 0x15D18: ("tty1:", "read"),
        B + 0x15D80: ("tty1:", "write"),
        E + 0x3118AC: ("USB still", "read"),
        E + 0x311C48: ("USB still", "write"),
    }
    log = []

    def mock(uc, pc, size, ctx):
        ret = 0
        if pc in ends:
            name, action = ends[pc]
            log.append((name, action))
            if name == channel:
                ret = 1
        uc.reg_write(UC_ARM_REG_R0, ret)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for pc in (*ends, B + 0x15E54):
        u.hook_add(UC_HOOK_CODE, mock, begin=pc, end=pc)
    if channel == "USB still":
        # Separate already-selected route.
        u.mem_write(route, struct.pack("<I", 3))
    require(call(u, E + 0x33FB28, obj, buf, 1, route, 2) == 1, "Input selector")
    require(call(u, E + 0x33FA94, obj, buf, 1, route) == 1, "Output selector")
    require(
        log[-2:] == [(channel, "read"), (channel, "write")]
        and sum(action == "write" for _, action in log) == 1,
        "Stream mismatch",
    )
    return {"source": channel, "response": log[-1][0]}


def check(folder):
    raw = (folder / "unpacked/tahiPP1t.fwi").read_bytes()
    _, records = roundtrip(raw)
    uart = scan(folder / "rea", "uart-ports", B, 0x28000, 0x29000)
    io = scan(folder / "rea", "stream-io", E, 0x33FA94, 0x33FE00)
    devices = ports(records, uart)

    def target(at, base):
        w = struct.unpack_from("<I", raw, at)[0]
        if (w >> 24) & 15 in (10, 11) and w >> 28 != 15:
            return base + at + 8 + (((w & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4

    require(
        target(0x27114, B) == B + 0x25CE4 and target(0x27118, B) == B + 0x25BE0,
        "Prompt I/O",
    )
    require(
        target(0x2FCCE4, E) == E + 0x33FB28 and target(0x2FCEE4, E) == E + 0x33FA94,
        "Stream calls",
    )
    require(
        raw[0x33FDE0:0x33FDE6] == b"tty1:\0"
        and struct.unpack_from("<I", raw, 0x33FD08)[0] == 0xE28F00D0,
        "Stream port name",
    )
    app = records[2]
    first = app.fields[4] - E
    require(raw[first : first + len(app.payload)] == app.payload, "Application mapping")
    selected = {B + loc for loc in (0x27068, 0x25BE0, 0x25CE4)}
    hits = sum(
        target(i, E) in selected for i in range(first, first + len(app.payload) - 3, 4)
    )
    pointers = sum(w in selected for (w,) in struct.iter_unpack("<I", app.payload))
    require(hits == pointers == 0, "Review console references")
    return {
        "console_rx_tx": console(records, devices),
        "mock_pairs": [
            stream(records, io, c) for c in ("USB debug", "tty1:", "USB still")
        ],
        "E_bytes": len(app.payload),
        "direct_branches_to_console": hits,
        "aligned_pointers_to_console": pointers,
        "indirect_paths_excluded": False,
        "usb_bridge_verified": False,
        "physical_io": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(check(p.parse_args().folder), indent=2))

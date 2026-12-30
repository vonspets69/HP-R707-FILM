"""Trace stock dock drivers in RAM. No physical ports or monitor commands."""

import argparse
import json
import struct
from pathlib import Path

from check_arm import call, cpu
from check_boot_info import B, E, evidence
from check_console_transport import console, ports
from check_fwi import roundtrip
from check_startup import BASE, HEADER, require
from check_usb_diagnostics import scan
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)


def driver(raw, labels, image, base, delta, literals, os_open, port):
    # Both builds preserve relative layout within the driver and OS I/O group.
    def word(at):
        return struct.unpack_from("<I", raw, at + delta)[0]

    require(labels[0x1DF50 + delta].endswith(r"Dock\DockTI.cpp"), "Dock source")
    require(labels[0x1EFC0 + delta] == port, "Device name")
    require(
        labels[0x1F254 + delta] == "DockBtn"
        and literals[0x1F180 + delta] == base + delta + 0x1E838,
        "Button task",
    )
    require(word(0x1F18C) == 0xE28F10C0, "Task name reference")
    # Static ARM BL edges, including both ends of the button exchange.
    for site, target in [
        (0x1DCC0, 0x1DBC0),
        (0x1DC58, 0x1EF38),
        (0x1DEB4, 0x1EF38),
        (0x1E88C, 0x1E338),
        (0x1E370, 0x1E594),
        (0x1E5D0, 0x1E5F0),
        (0x1E678, 0x1F020),
        (0x1E694, 0x1F050),
    ]:
        require(
            word(site) == (0xEB000000 | (((target - site - 8) // 4) & 0xFFFFFF)),
            f"Call at {site + delta:#x}",
        )
    handles = {
        literals[site + delta]
        for site in [0x1DC64, 0x1DEA0, 0x1E5A8, 0x1EF44, 0x1F02C, 0x1F05C]
    }
    require(len(handles) == 1, "Shared handle")
    handle = handles.pop()
    flag = literals[0x1EF4C + delta]
    os_calls = {
        base + os_open + i: name
        for i, name in [
            (0, "open"),
            (0x1D4, "ioctl"),
            (0x100, "write"),
            (0x98, "read"),
            (0x23C, "close"),
        ]
    }
    buf = 0x43000
    events = []

    def mock(uc, pc, size, ctx):
        op = os_calls[pc]
        events.append(op)
        r0, r1, r2 = [
            uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
        ]
        result = 0
        if op == "open":
            require(bytes(uc.mem_read(r0, 6)) == port.encode() + b"\0", "Actual port")
            result = 31
        else:
            require(r0 == 31, "Different descriptor")
            if op in ("read", "write"):
                require((r1, r2) == (buf, 1), "Mock buffer")
                if op == "write":
                    require(uc.mem_read(buf, 1) == b"X", "TX")
                else:
                    uc.mem_write(buf, b"Y")
                result = 1
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    u = cpu()
    u.mem_map(BASE, 0x460000)
    u.mem_write(BASE, image)
    for pc in os_calls:
        u.hook_add(UC_HOOK_CODE, mock, begin=pc, end=pc)
    for disabled in (1, 0):
        events.clear()
        u.mem_write(handle, b"\xff" * 4)
        u.mem_write(flag, bytes([disabled]))
        u.mem_write(buf, b"X")
        call(u, base + delta + 0x1EF38, 0, limit=100)
        tx = call(u, base + delta + 0x1F020, 0, buf, 1, limit=100)
        rx = call(u, base + delta + 0x1F050, 0, buf, 1, 1, limit=100)
        if disabled:
            require(not events and tx == rx == 0xFFFFFFFF, "Inactive driver")
        else:
            require(events == ["open", "ioctl", "write", "ioctl", "read"], "OS trace")
            require(tx == rx == 1 and u.mem_read(buf, 1) == b"Y", "Mock exchange")
    return {
        "button_task_static_tx_rx": True,
        "mock_port": port,
        "mock_calls": events,
        "inactive_calls": 0,
    }


def check(folder):
    raw = (folder / "unpacked/tahiPP1t.fwi").read_bytes()
    _, records = roundtrip(raw)
    rea = folder / "rea"
    labels = {
        x["offset"]: x["value"]
        for x in evidence(rea, "stock-strings-all", "inspect_file_strings")["strings"]
    }
    port = console(
        records, ports(records, scan(rea, "uart-ports", B, 0x28000, 0x29000))
    )
    app = scan(rea, "dock-arm", B, 0x1DBC0, 0x1F300)
    outer = BASE - HEADER.size
    updater = scan(rea, "updater-dock-arm", outer, 0x41A554, 0x41BC50)
    usb = scan(rea, "usb-arm", E, 0x2F0000, 0x313000)
    require(usb[0x2FC928] == app[0x1EF4C], "Shared flag")
    payload = records[1].payload + records[2].payload
    # Observe the conditional branch only. Do not execute the transport opener.
    u = cpu()
    u.mem_map(BASE, 0x370000)
    u.mem_write(BASE, payload)
    for value, target in [(0, 0x2FC940), (1, 0x33FCEC)]:
        u.mem_write(usb[0x2FC928], bytes([value]))
        u.reg_write(UC_ARM_REG_R0, 0x42000)
        u.emu_start(E + 0x2FC928, E + target, count=6)
        require(u.reg_read(UC_ARM_REG_PC) == E + target, "Conditional stream call")
    return {
        "console_rx_tx": port,
        "application": driver(raw, labels, payload, B, 0, app, 0x15C80, port),
        "updater": driver(
            raw, labels, records[0].payload, outer, 0x3FC994, updater, 0x412618, port
        ),
        "opposite_dock_and_stream_conditions": True,
        "physical_io": False,
        "connector_pinout_verified": False,
        "usb_bridge_verified": False,
        "bootloader_read": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(check(p.parse_args().folder), indent=2))

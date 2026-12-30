"""Offline stock R707 diagnostics evidence. No USB calls, monitor commands or flash access."""

import argparse
import json
import struct
from pathlib import Path

from check_arm import call, cpu
from check_boot_info import B, E, evidence
from check_fwi import roundtrip
from check_startup import BASE, require
from unicorn import UC_HOOK_MEM_WRITE, UC_PROT_EXEC, UC_PROT_READ
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R4


def scan(rea, name, base, start, end):
    r = evidence(rea, name, "inspect_firmware_mmio")
    require(
        r["scan_range"] == {"start": start, "end": end}
        and r["architecture"] == "arm-a32"
        and int(r["base_address"], 16) == base
        and not r["mmio_only"],
        "REA range or mode",
    )
    return {
        entry["instruction_offset"]: int(entry["address"], 16)
        for entry in r["accesses"]
    }


def interface(raw, at):
    length, kind, _, _, count, device, subclass, proto, _ = struct.unpack_from(
        "9B", raw, at
    )
    require((length, kind, count) == (9, 4, 3), "USB interface format")
    for i in range(count):
        require(
            raw[at + 9 + i * 7 : at + 11 + i * 7] == b"\x07\x05", "Expected endpoint"
        )
    return f"{device:02x}/{subclass:02x}/{proto:02x}"


def trace(records):
    u = cpu()
    u.mem_map(BASE, 0x370000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(BASE, records[1].payload + records[2].payload)
    # Only the default vendor and product constants, before the mode query.
    obj = 0x42000
    u.reg_write(UC_ARM_REG_R4, obj)
    u.emu_start(E + 0x30FE1C, E + 0x30FE30, count=6)
    require(u.reg_read(UC_ARM_REG_PC) == E + 0x30FE30, "USB ID constants")
    product, vendor = struct.unpack("<HH", u.mem_read(obj + 0x14, 4))
    require((vendor, product) == (0x03F0, 0x6B02), "Default USB identity")
    # Call only the reader's name getter.
    label = call(u, E + 0x1EF938)
    require(bytes(u.mem_read(label, 8)) == b"MemRead\0", "Reader name")
    # Feed synthetic text to the formatter, never enter the monitor.
    reg = 0x30400
    u.mem_map(reg & ~0xFFF, 4096)
    text = 0x44000
    u.mem_write(text, b"R707\n\0")
    output = bytearray()

    def capture(uc, access, addr, size, value, ctx):
        require(addr == reg and size == 2 and value <= 255, "Unexpected output")
        output.append(value)

    u.hook_add(UC_HOOK_MEM_WRITE, capture, begin=reg & ~0xFFF, end=reg | 0xFFF)
    call(u, B + 0x25CE4, text)
    require(output == b"R707\r\n", "Character stream")
    return {
        "default_usb": f"{vendor:04x}:{product:04x}",
        "reader_label": "MemRead",
        "mock_console_output": output.decode("ascii"),
    }


def check(folder):
    raw = (folder / "unpacked/tahiPP1t.fwi").read_bytes()
    _, records = roundtrip(raw)
    rea = folder / "rea"
    strings = evidence(rea, "stock-strings-all", "inspect_file_strings")
    labels = {(s["offset"], s["value"].strip()) for s in strings["strings"]}
    for item in (
        (0x2726D, "Binford Mini-Monitor"),
        (0x135EC4, "CUSBDBG"),
        (0x30FE78, "USBSTILL In mfg mode"),
        (0x5CDC8, "CMemoryReader"),
        (0x135D8C, "TinCup"),
        (0x171386, "HP PhotoSmart R707 Camera"),
    ):
        require(item in labels, "Unexpected diagnostic label")

    def word(at):
        return struct.unpack_from("<I", raw, at)[0]

    start, end = 0x2F0000, 0x313000
    usb = scan(rea, "usb-arm", E, start, end)
    monitor = scan(rea, "platform-monitor", B, 0x25000, 0x28000)
    require(monitor[0x27074] == word(0x27268), "Platform literal")
    require(
        usb[0x30FE40] == E + 0x171384 and usb[0x30FEAC] == E + 0x1713DC,
        "PTP descriptors",
    )
    require(
        usb[0x3120C4] == E + 0x1714E4
        and word(0x1714E8) == E + 0x1714D4
        and word(0x1714D8) == E + 0x135EC4,
        "USB debug type",
    )
    require(
        word(0x146790) == E + 0x1EF938
        and word(0x146750) == E + 0x1466E4
        and word(0x1466E8) == E + 0x5CDC8,
        "Reader class",
    )
    classes = [interface(raw, k) for k in (0x1713DC, 0x17113C)]
    require(classes == ["06/01/01", "08/06/50"], "USB classes")

    def target(at, base):
        w = word(at)
        if (w >> 24) & 15 not in (10, 11) or w >> 28 == 15:
            return None
        return base + at + 8 + 4 * (((w & 0xFFFFFF) ^ 0x800000) - 0x800000)

    require(
        target(0x27104, B) == B + 0x25CE4 and target(0x27470, B) == B + 0x25CE4,
        "Console text calls",
    )
    destinations = {target(i, E) for i in range(start, end, 4)}
    # Negative evidence for direct branches only. No indirect dispatch model.
    selected = (0x27068, 0x25CE4, 0x39F0C, 0x3A138, 0x3A3DC)
    require(all(B + k not in destinations for k in selected), "Review direct links")
    return {
        **trace(records),
        "usb_classes": classes,
        "rea_literal_loads": {"usb_scope": len(usb), "monitor_scope": len(monitor)},
        "usb_debug_type_referenced": True,
        "direct_links_to_selected_helpers": 0,
        "indirect_paths_excluded": False,
        "verified_boot_export": False,
        "device_io": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(check(p.parse_args().folder), indent=2))

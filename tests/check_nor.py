"""Offline R707 driver geometry, service screen and update evidence.

The emulated driver only computes geometry in RAM. NOR is never mapped.
This is not a loader, a programmer or a hardware compatibility test.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path

from check_arm import FW_HASH, call, cpu
from check_boot_info import WINDOW, B, E, evidence, verify_rea
from check_fwi import roundtrip
from check_packed import ROOT, assemble
from check_page_model import pages
from check_startup import BASE, HEADER, require


def geometry(raw, records):
    # The two copies of the table initializer are identical.
    init = raw[0x3A138:0x3A1A4]
    require(init == raw[0x43AEA8:0x43AF14], "Updater geometry differs")
    u = cpu()
    u.mem_map(BASE, 0x54000)
    u.mem_write(BASE, records[1].payload)
    obj = 0x42000
    vt = B + 0x54338
    u.mem_write(obj, struct.pack("<I", vt))

    def method(slot, *args):
        addr = struct.unpack("<I", u.mem_read(vt + slot, 4))[0]
        require(
            addr - B
            == {0x54: 0x3A3DC, 0x5C: 0x3C638, 0x64: 0x3A09C, 0x74: 0x3A138}[slot],
            "Driver method changed",
        )
        return call(u, addr, obj, *args)

    origin = method(0x54)
    size = method(0x5C)
    method(0x74)
    n, ready = struct.unpack("<II", u.mem_read(obj + 0x3C, 8))
    require((origin, size, n, ready) == (0x02000000, 2097152, 4, 1), "Driver layout")
    rows = list(struct.iter_unpack("<III", u.mem_read(obj + 12, 12 * n)))
    cursor = origin
    results = []
    for start, step, end in rows:
        require(
            start == cursor and step > 0 and end > start and (end - start) % step == 0,
            "Invalid span",
        )
        for a in range(start, end, step):
            require(
                method(0x64, a) == step and method(0x64, a + 1) == 0,
                "Driver boundary mismatch",
            )
        results.append(
            {
                "start": hex(start),
                "exclusive_end": hex(end),
                "step_bytes": step,
                "units": (end - start) // step,
            }
        )
        cursor = end
    require(
        cursor == origin + size and rows[0][2] == origin + WINDOW,
        "Geometry vs BOOT search",
    )
    require(
        method(0x64, origin - 1) == method(0x64, cursor) == 0,
        "Unexpected outer boundary",
    )
    return {
        "driver_span_bytes": size,
        "ranges": results,
        "physical_chip_identified": False,
    }


def service(raw, folder):
    report = evidence(folder, "stock-service-arm", "inspect_firmware_mmio")
    require(
        report["scan_range"] == {"start": 0x1A2860, "end": 0x1A8460}
        and int(report["base_address"], 16) == E
        and report["architecture"] == "arm-a32",
        "Service scan",
    )
    # REA resolves literal pools, not the driver's indirect method calls.
    literals = {
        a["instruction_offset"]: int(a["address"], 16) for a in report["accesses"]
    }
    for ins, offset in [(0x1A400C, 0x1457EC), (0x1A4CEC, 0x144C94)]:
        require(literals[ins] == E + offset, "Service title pointer")
    require(raw[0x1A63F0:0x1A63F3] == b"rb\0", "LCD test file mode")
    # Only this specific A32 LDR pattern with r4 as receiver is counted.
    refs = [
        i
        for i in range(0x1A2860, 0x1A8460, 4)
        if struct.unpack_from("<I", raw, i)[0] & 0xFFFF0FFF == 0xE5940010
    ]
    groups = {}
    for name, start, end in (
        ("boot_display", 0x1A3DD8, 0x1A408C),
        ("flash_test", 0x1A4CC4, 0x1A5000),
        ("reset", 0x1A7F64, 0x1A8050),
    ):
        groups[name] = sum(start <= i < end for i in refs)
    require(
        groups == {"boot_display": 2, "flash_test": 12, "reset": 3}
        and sum(groups.values()) == len(refs),
        "Service references",
    )
    return {
        "literal_candidates": len(literals),
        "ldr_r4_0x10_counts": groups,
        "export_identified": False,
    }


def review(folder):
    raw = (folder / "unpacked/tahiPP1t.fwi").read_bytes()
    _, records = roundtrip(raw)
    rea = folder / "rea"
    verify_rea(rea, records)
    build = ROOT / "build"
    sample = (build / "R707-FILM-OFFLINE-UNVERIFIED.fwi").read_bytes()
    require(
        sample == assemble(raw, build / "R707-FILM-packed-private.elf")[0],
        "Stale lab fixture",
    )
    digest = hashlib.sha256(sample).hexdigest()
    for prefix in ("updater-arm", "camera-arm"):
        op = "inspect_firmware_vector_table"
        stock = evidence(rea, prefix, op)
        film = evidence(rea, "film-" + prefix, op, digest)
        require(
            {**stock, "artifact": film["artifact"]} == film, "Different vector evidence"
        )
    for prefix, sha in (("stock", FW_HASH), ("film", digest)):
        strings = evidence(rea, prefix + "-strings-all", "inspect_file_strings", sha)
        require(
            strings["window"] == {"offset": 0, "length": len(raw)}, "Partial strings"
        )
        tags = {(s["offset"], s["value"].strip()) for s in strings["strings"]}
        for pair in (
            (0x1457EC, "Service Data(2)"),
            (0x144C94, "Test 12: FLASH MEMORY"),
            (0x1A8104, "Error enabling flash writes."),
            (0x1A8124, "Error erasing share flash"),
            (0x1A63F4, r"B:\lcdtst.raw"),
            (0x1D9EE8, r"B:\FMDMP%d.TXT"),
            (0x135D80, r"B:\0EVT.BIN"),
        ):
            require(pair in tags, f"Missing service marker {pair[0]:x}")
    app = records[2]
    start = app.offset + HEADER.size
    end = start + len(app.payload)
    require(
        raw[:start] == sample[:start] and raw[end:] == sample[end:],
        "Change outside E payload",
    )
    count = sum(a != b for a, b in zip(raw, sample, strict=True))
    require(count > 0, "Expected a modified E payload")
    driver = geometry(raw, records)
    screen = service(raw, rea)
    result = pages(sample)
    require(result == pages(raw), "Page counts differ")
    return {
        "stock_sha256": FW_HASH,
        "film_sha256": digest,
        "driver": driver,
        "service": screen,
        "rea_vectors_match": True,
        "changed_bytes_in_E": count,
        "changed_bytes_elsewhere": 0,
        "isolated_readback": result,
        "negative_control": pages(sample, corrupt=True),
        "bootloader_bytes_obtained": False,
        "bootloader_acceptance": "unknown",
        "physical_recovery": "unknown",
        "camera_io": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(review(p.parse_args().folder), indent=2))

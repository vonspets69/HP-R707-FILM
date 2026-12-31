"""Exercise the fixed-size application through a private, unverified FWI lab fixture."""

import argparse
import contextlib
import hashlib
import io
import json
import re
import struct
from pathlib import Path
from zipfile import ZipFile

from check_arm import call, cpu
from check_fwi import read_record, roundtrip
from check_linked import check_loaded
from check_page_model import pages
from check_startup import BASE, HEADER, require, trace
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]
DELTA = 0x2984
FIRST = 0x9E644
SECOND = 0x9EE88
END = 0x9F6CC
DESCRIPTORS = 0x160368
BRANCHES = {
    0x1F39D0: "exif_name",
    0x259DE8: "quality_initial",
    0x25B440: "quality_commit",
    0x2852DC: "quality_rows",
    0x2197E4: "capture_native",
    0x219978: "finish_setup",
    0x21A870: "saved_preview",
    0x21AC70: "thumbnail",
    0x259D84: "initial_row",
    0x25B208: "check_item",
    0x25B398: "selected_row",
    0x25C66C: "browse",
    0x2845B4: "color_list",
}


def icon(blob):
    pixels = bytearray()
    pos = 0
    while len(pixels) < 36 * 26:
        token = blob[pos]
        pos += 1
        count = (token & 127) + 1
        require(len(pixels) % 36 + count <= 36, "Run crosses bitmap row")
        if token & 128:
            pixels.extend(blob[pos : pos + count])
            pos += count
        else:
            pixels.extend([blob[pos]] * count)
            pos += 1
    require(0 <= len(blob) - pos < 4 and not any(blob[pos:]), "Unexpected bitmap tail")
    return pixels


def read_icons(data, shared):
    decoded = []
    sizes = (536, 552, 504, 524)
    for n in range(8):
        descriptor = DESCRIPTORS + 16 * n
        tag, w, h, flags, fg, pointer = struct.unpack_from("<4HII", data, descriptor)
        require(
            (tag, w, h, flags, fg) == (0x811, 36, 26, 0, 255), "Descriptor mismatch"
        )
        start = pointer - BASE + DELTA
        origin = FIRST if shared or n < 4 else SECOND
        require(start == origin + sum(sizes[: n % 4]), "Unexpected bitmap reference")
        decoded.append(icon(data[start : start + sizes[n % 4]]))
    require(decoded[:4] == decoded[4:], "Icon groups differ")
    return decoded


def references(data):
    # Include unaligned little-endian pointers in the complete file.
    return [
        m.start()
        for m in re.finditer(rb"(?=..\x09\x08)", data, re.DOTALL)
        if BASE + SECOND - DELTA
        <= struct.unpack_from("<I", data, m.start())[0]
        < BASE + END - DELTA
    ]


def assemble(original, elf_path):
    stock, records = roundtrip(original)
    boot, app = records[1:3]
    require(stock[FIRST:SECOND] == stock[SECOND:END], "Duplicate bitmaps required")
    require(
        references(stock) == [DESCRIPTORS + 16 * n + 12 for n in range(4, 8)],
        "Unexpected bitmap references",
    )
    with elf_path.open("rb") as f:
        elf = ELFFile(f)
        require(
            elf.little_endian
            and elf.elfclass == 32
            and elf["e_machine"] == "EM_ARM"
            and elf["e_entry"] == boot.fields[6],
            "Unexpected CPU or entry",
        )
        (segment,) = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        require(
            segment["p_vaddr"] == segment["p_paddr"] == BASE
            and segment["p_filesz"]
            == segment["p_memsz"]
            == len(boot.payload) + len(app.payload),
            "Expected one fully initialized application",
        )
        symbols = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
        payload = segment.data()
    require(payload.startswith(boot.payload), "Boot changed")
    new_app = payload[len(boot.payload) :]
    pos = app.offset + HEADER.size
    result = stock[:pos] + new_app + stock[pos + len(new_app) :]
    # Check every byte except the Film section, four descriptor pointers and
    # the known branches. Keep all HP headers and updater bytes untouched.
    undo = bytearray(result)
    undo[SECOND:END] = stock[SECOND:END]
    for n in range(4, 8):
        p = DESCRIPTORS + 16 * n + 12
        undo[p : p + 4] = stock[p : p + 4]
    targets = {}
    for off, name in BRANCHES.items():
        word = struct.unpack_from("<I", result, off)[0]
        require(
            word >> 24 == (0xEA if name in ("finish_setup", "initial_row") else 0xEB),
            "Branch kind",
        )
        target = (
            BASE + off - DELTA + 8 + (((word & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4
        )
        require(
            target == symbols[name]
            and BASE + SECOND - DELTA <= target < symbols["saved"],
            "Branch range",
        )
        targets[name] = hex(target)
        undo[off : off + 4] = stock[off : off + 4]
    require(undo == stock, "Unexpected change outside application edits")
    used = symbols["saved"] + 1 - (BASE + SECOND - DELTA)
    require(
        0 < used <= END - SECOND and not result[SECOND + used - 1], "Unexpected state"
    )
    require(
        read_icons(result, True) == read_icons(stock, False), "Changed bitmap pixels"
    )
    return result, {
        "film_bytes": used,
        "spare_bytes": END - SECOND - used,
        "destinations": targets,
        "matching_bitmaps": 8,
        "entry": hex(boot.fields[6]),
    }


def exercise(data, photos):
    # Read the serialized payloads. No ELF segments or out-of-image Film page.
    boot = read_record(data, 0x2810, "B")
    app = read_record(data, boot.offset + len(boot.encode()), "E")
    require(
        boot.fields[4] == BASE and app.fields[4] == BASE + len(boot.payload),
        "Segment layout",
    )
    trace(boot.payload, *boot.fields[5:])
    for early in (False, True):
        u = cpu()
        u.mem_map(0x108000, 4096)
        u.mem_map(BASE, 0x370000)
        u.mem_write(BASE, boot.payload)
        if early:
            u.mem_write(app.fields[4], app.payload)
        call(u, BASE + 0x28FA0 - 0x2838)
        if not early:
            u.mem_write(app.fields[4], app.payload)
        require(
            bytes(u.mem_read(app.fields[4], len(app.payload))) == app.payload,
            "Startup damage",
        )
        check_loaded(u, *photos, packed=True)
        require(
            bytes(u.mem_read(BASE, len(boot.payload) + len(app.payload)))
            == boot.payload + app.payload,
            "Unexpected changes after Full Color reset",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("photos", nargs="*", type=Path)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    stock = args.stock.read_bytes()
    with ZipFile(args.backup) as z:
        require(stock == z.read("tahiPP1t.fwi"), "Backup mismatch")
    build = ROOT / "build"
    sample, report = assemble(stock, build / "R707-FILM-packed-private.elf")
    baseline = pages(stock)
    packed = pages(sample)
    require(baseline == packed, "Changed page dimensions")
    report["virtual_storage"] = {**packed, **pages(sample, corrupt=True)}
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        exercise(sample, args.photos)
    report.update(
        size=len(sample),
        sha256=hashlib.sha256(sample).hexdigest(),
        stock_backup_match=True,
        stock_headers_unchanged=True,
        app_load_orders_tested=2,
        raw_fixtures=len(args.photos),
        simulation=log.getvalue().splitlines(),
        installation="UNVERIFIED - offline only",
        pending=[
            "Updater acceptance of modified application",
            "Physical UI, capture, SD and recovery",
        ],
    )
    # The fixture has no card-update filename. Do not copy it to a camera.
    path = build / "R707-FILM-OFFLINE-UNVERIFIED.fwi"
    path.write_bytes(sample)
    require(path.read_bytes() == sample, "Fixture readback failed")
    summary = json.dumps(report, indent=2)
    (build / "R707-packed-report.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()

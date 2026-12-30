"""Offline round trip and ARM load coverage for one stock R707 image and its lab ELF."""

import argparse
import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from check_arm import FW_HASH, call, cpu
from check_startup import BASE, HEADER, require
from elftools.elf.elffile import ELFFile
from unicorn import UC_ERR_FETCH_UNMAPPED, UC_PROT_EXEC, UC_PROT_READ, UcError
from unicorn.arm_const import UC_ARM_REG_PC


@dataclass(frozen=True)
class Record:
    offset: int
    fields: tuple
    payload: bytes
    padding: bytes

    def encode(self):
        return HEADER.pack(*self.fields) + self.payload + self.padding

    def describe(self):
        label, span, tag, size, base, sp, pc = self.fields
        return {
            "offset": hex(self.offset),
            "name": label.decode(),
            "kind": chr(tag[0]),
            "span_field": span,
            "size_field": size,
            "content_bytes": len(self.payload),
            "padding_bytes": len(self.padding),
            "base": hex(base),
            "stack": hex(sp),
            "entry": hex(pc),
        }


def read_record(data, offset, expected):
    fields = HEADER.unpack_from(data, offset)
    label, span, tag, size, *_ = fields
    resource = expected in ("T", "D")
    require(
        label == (b"HPDCFW31TahitiPP" if resource else b"HPDCFW31Platform")
        and tag[:1] == expected.encode(),
        "Unexpected record",
    )
    first = offset + HEADER.size
    # In this specific image the next resource boundary uses the size field.
    # Using span here would consume the following header or updater bytes.
    if resource:
        require(span == size + HEADER.size, "Resource dimensions")
        limit = end = offset + size
    else:
        limit, end = first + size, offset + span
    require(first <= limit <= end <= len(data), "Record bounds")
    return Record(offset, fields, data[first:limit], data[limit:end])


def roundtrip(data):
    require(hashlib.sha256(data).hexdigest() == FW_HASH, "Expected stock R707 2.00.24")
    outer = read_record(data, 0, "B")
    ptr, sizeptr = struct.unpack_from("<II", data, 0x3FDFF8)
    start = ptr - BASE + HEADER.size
    length = struct.unpack_from("<I", outer.payload, sizeptr - BASE)[0]
    pos = start
    parts = []
    for kind in "BETD":
        part = read_record(data, pos, kind)
        parts.append(part)
        pos += len(part.encode())
    require(pos == start + length, "Bundle length")
    boot, app, strings, demo = parts
    require(
        boot.fields[4] == BASE and app.fields[4] == BASE + len(boot.payload), "Load map"
    )
    require(boot.padding == b"\xff" * 292 and not app.padding, "Application padding")
    require(
        app.payload.startswith(b"App\0")
        and strings.payload.startswith(b"engcompstringdata")
        and demo.payload.startswith(b"demo.xml"),
        "Contents",
    )
    rebuilt = (
        HEADER.pack(*outer.fields)
        + data[HEADER.size : start]
        + b"".join(p.encode() for p in parts)
        + data[pos:]
    )
    require(rebuilt == data, "Stock reconstruction mismatch")
    return rebuilt, [outer, *parts]


def missing_fetches(stock, linked, symbols):
    # Limit the experiment to the three known changes in the private lab build.
    # Never run the updater. No emulator-only film region is supplied here.
    expected = {
        0x219978: "finish_setup",
        0x25B398: "selected_row",
        0x2845B4: "color_list",
    }
    require(len(stock) == len(linked), "Application length")
    u = cpu()
    u.mem_map(BASE, (len(stock) + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(BASE, linked)
    result = []
    cursor = 0
    for offset, name in expected.items():
        i = offset - 0x2984
        require(
            stock[cursor:i] == linked[cursor:i]
            and stock[i : i + 4] != linked[i : i + 4],
            "Unexpected application differences",
        )
        cursor = i + 4
        word = struct.unpack_from("<I", linked, i)[0]
        require(
            word >> 24 == (0xEA if name == "finish_setup" else 0xEB),
            "Unexpected instruction",
        )
        pc = BASE + i
        dest = pc + 8 + (((word & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4
        require(
            dest == symbols[name] and not BASE <= dest < BASE + len(stock),
            "Lab destination changed",
        )
        try:
            u.emu_start(pc, BASE + len(stock), count=2)
        except UcError as e:
            if e.errno != UC_ERR_FETCH_UNMAPPED or u.reg_read(UC_ARM_REG_PC) != dest:
                raise
        else:
            raise ValueError("Expected missing instruction fetch")
        result.append(
            {
                "call": name,
                "pc": hex(pc),
                "destination": hex(dest),
                "result": "unmapped",
            }
        )
    require(stock[cursor:] == linked[cursor:], "Unexpected application suffix")
    return result


def startup_clear(stock, extra):
    """Measure the effect of the stock zero-init routine on an append-only layout."""
    first, end = struct.unpack_from("<II", stock, 0x2913C - 0x2838)
    require((first, end) == (0x08346364, 0x08368792), "Unexpected init bounds")
    u = cpu()
    u.mem_map(BASE, 0x370000)
    u.mem_write(BASE, stock)
    tail = BASE + len(stock)
    # A marker covers the whole extension. This runs the isolated startup
    # loop against RAM only, without executing the extension or the updater.
    stop = (end + 3) & ~3
    u.mem_write(tail, b"\xa5" * (stop - tail + 4))
    call(u, BASE + 0x28FA0 - 0x2838)
    require(
        bytes(u.mem_read(tail, first - tail)) == b"\xa5" * (first - tail)
        and not any(u.mem_read(first, stop - first))
        and bytes(u.mem_read(stop, 4)) == b"\xa5" * 4,
        "Unexpected zero-fill",
    )
    return {
        "start": hex(first),
        "exclusive_end": hex(stop),
        "bytes_before_clear": first - tail,
        "appended_bytes_cleared": max(0, min(stop, tail + extra) - first),
    }


def inspect(stock_path, elf_path, backup):
    rebuilt, records = roundtrip(stock_path.read_bytes())
    if backup:
        with ZipFile(backup) as z:
            require(z.read("tahiPP1t.fwi") == rebuilt, "Backup mismatch")
    stock = records[1].payload + records[2].payload
    with elf_path.open("rb") as f:
        elf = ELFFile(f)
        require(
            elf.little_endian and elf["e_machine"] == "EM_ARM" and elf.elfclass == 32,
            "ARM32 ELF",
        )
        syms = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
        require(elf["e_entry"] == records[1].fields[6], "Lab entry")
        segments = {
            s["p_vaddr"]: s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"
        }
        require(
            len(segments) == 3 and BASE in segments and 0x07000000 in segments,
            "Lab layout changed",
        )
        text = segments[0x07000000]
        require(
            text["p_filesz"] == text["p_memsz"]
            and 0x07000000 + text["p_filesz"] == syms["saved"],
            "Expected contiguous lab image",
        )
        state = segments[syms["saved"]]
        require(
            state["p_memsz"] == 1 and state.data() == bytes(1), "Unexpected lab state"
        )
        linked = segments.pop(BASE).data()
        missing = [
            {
                "address": hex(s["p_vaddr"]),
                "file_bytes": s["p_filesz"],
                "memory_bytes": s["p_memsz"],
            }
            for s in segments.values()
        ]
        failures = missing_fetches(stock, linked, syms)
    return {
        "stock_sha256": FW_HASH,
        "roundtrip_bytes": len(rebuilt),
        "backup_checked": bool(backup),
        "records": [r.describe() for r in records],
        "application_range": [hex(BASE), hex(BASE + len(stock))],
        "lab_segments_outside_application": missing,
        "stock_only_fetches": failures,
        "startup_zero_fill": startup_clear(
            stock, sum(s["memory_bytes"] for s in missing)
        ),
        "installation": "BLOCKED",
        "reason": "All three lab branches need code absent from the B and E payloads.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("elf", type=Path)
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.stock, args.elf, args.backup), indent=2))

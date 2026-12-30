"""Check private R707 backup and model interrupted page sequences in RAM only."""

import argparse
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from check_arm import FW_HASH, call
from check_fwi import roundtrip
from check_packed import ROOT, assemble
from check_page_model import PAGE, pages
from check_startup import BASE, HEADER, require, trace

BLOCK = 32
ERASED = bytes([255]) * PAGE


def verified_stock(folder):
    archive = folder / "R707-stock-2.00.24-backup.zip"
    members = {
        "tahiPP1t.fwi": "unpacked/tahiPP1t.fwi",
        "ReadMe.html": "unpacked/Eng/ReadMe.html",
        "COL6942_R707.exe": "COL6942_R707.exe",
    }
    with ZipFile(archive) as z:
        require(
            sorted(z.namelist()) == sorted(members) and z.testzip() is None,
            "Backup archive",
        )
        for member, path in members.items():
            require(
                z.read(member) == (folder / path).read_bytes(),
                f"Backup mismatch {member}",
            )
        original = z.read("tahiPP1t.fwi")
    require(hashlib.sha256(original).hexdigest() == FW_HASH, "Stock revision")
    return original


def schedule(image):
    events = []
    pages(image, events=events)
    # The driver call for a new block is modeled as an erase. Block
    # numbers are relative to the synthetic map in check_page_model.
    first = events[0][1]
    result = []
    for kind, idx, data in events:
        if kind == "block":
            result.append(((idx - first) * BLOCK, (ERASED,) * BLOCK))
        else:
            result.append((idx - first * BLOCK, (data,)))
    return result


def page_list(data):
    return [data[i : i + PAGE] for i in range(0, len(data), PAGE)]


def replay(initial, events):
    mem = list(initial)
    for start, values in events:
        require(0 <= start < len(mem), "Simulated page bounds")
        count = min(len(mem) - start, len(values))
        mem[start : start + count] = values[:count]
    return mem


def failures(stock, film, events):
    current = stock.copy()
    counts = Counter()
    diff_stock = set()
    diff_film = {i for i, (a, b) in enumerate(zip(stock, film, strict=True)) if a != b}
    for start, values in events:
        for i, value in enumerate(values, start):
            if i >= len(current):
                break
            current[i] = value
            for diff, expected in ((diff_stock, stock), (diff_film, film)):
                if value == expected[i]:
                    diff.discard(i)
                else:
                    diff.add(i)
        label = "stock" if not diff_stock else "film" if not diff_film else "neither"
        counts[label] += 1
        if current[0] == ERASED:
            counts["first_page_erased"] += 1
    require(current == film and not diff_film, "Model did not converge")
    return counts


def allocation_probe(stock, first):
    """Observe stock first-block selection against a synthetic allocation table.

    The real table resides on the device. Stop before the first block operation.
    """
    from check_arm import STACK, cpu
    from check_page_model import IO, ORIGIN
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import (
        UC_ARM_REG_LR,
        UC_ARM_REG_PC,
        UC_ARM_REG_R0,
        UC_ARM_REG_R1,
        UC_ARM_REG_R2,
        UC_ARM_REG_R3,
        UC_ARM_REG_R4,
        UC_ARM_REG_R10,
        UC_ARM_REG_SP,
    )

    u = cpu()
    u.mem_map(BASE, 0x450000)
    for begin, end in (
        (0x43C068, 0x43C22C),
        (0x43C3C8, 0x43C3CC),
        (0x43C630, 0x43C66C),
        (0x43C720, 0x43C724),
        (0x41EBEC, 0x41EC98),
    ):
        u.mem_write(ORIGIN + begin, stock[begin:end])
    device = 0x42000
    u.mem_write(device, struct.pack("<I", 0x42100))
    seen = []

    def read_only(uc, pc, size, context):
        resume = uc.reg_read(UC_ARM_REG_LR)
        caller = resume - ORIGIN - 4
        seen.append(caller)
        if caller == 0x43C0D4:
            require(uc.reg_read(UC_ARM_REG_R2) == 0, "Expected mock map page")
            # Four ranges before the filesystem. Only the application
            # range and the filesystem range are present in this fixture.
            table = struct.pack(
                "<12I",
                2048,
                *([0xFFFFFFFF] * 6),
                first,
                first + 253,
                first + 254,
                2047,
                0,
            )
            uc.mem_write(uc.reg_read(UC_ARM_REG_R1), table)
            uc.mem_write(uc.reg_read(UC_ARM_REG_R3), b"NBM1")
        else:
            require(caller in (0x43C09C, 0x41EC18), "Unexpected driver call")
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, resume)

    u.hook_add(UC_HOOK_CODE, read_only, begin=IO, end=IO)
    require(call(u, ORIGIN + 0x43C068, device) == 0, "Map could not be read")
    u.reg_write(UC_ARM_REG_R4, 0x41000)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R10, 0x3F7000)
    u.mem_write(STACK + 0xC, struct.pack("<I", device))
    u.mem_write(STACK + 0x238, b"\xff" * 2048)
    u.emu_start(ORIGIN + 0x41EBEC, ORIGIN + 0x41EC98, count=300)
    require(
        u.reg_read(UC_ARM_REG_PC) == ORIGIN + 0x41EC98
        and seen == [0x43C09C, 0x43C0D4, 0x41EC18],
        "Map probe",
    )
    target = u.reg_read(UC_ARM_REG_R1)
    require(target == first, "First block mismatch")
    return {"synthetic_application_start": first, "first_block_requested": target}


def application_name_test(original, name):
    """Compare a synthetic directory name inside the running HP application.

    This branch reads no card sectors and cannot accept a firmware payload.
    """
    from check_arm import STACK, cpu
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

    u = cpu()
    origin = BASE - 0x2984
    u.mem_map(BASE, 0x350000)
    u.mem_write(BASE, original[0x2838:0x560EC] + original[0x56238:0x348A10])
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.mem_write(STACK + 0x28, name + b"\0")

    def stop(uc, *unused):
        uc.emu_stop()

    u.hook_add(UC_HOOK_CODE, stop, begin=origin + 0x1D8DAC, end=origin + 0x1D8DAC)
    u.emu_start(origin + 0x1D8CC8, origin + 0x1D8DCC, count=20000)
    pc = u.reg_read(UC_ARM_REG_PC) - origin
    require(pc in (0x1D8DAC, 0x1D8DCC), "Unexpected directory branch")
    return pc == 0x1D8DAC


def check(folder, build):
    original = verified_stock(folder)
    _, records = roundtrip(original)
    names = {
        name: application_name_test(original, name.encode("ascii"))
        for name in ("TAHIPP1T.FWI", "R707-FILM-OFFLINE-UNVERIFIED.FWI", "OTHER.FWI")
    }
    require(
        list(names.values()) == [True, False, False],
        "Unexpected application name lookup",
    )
    expected, _ = assemble(original, build / "R707-FILM-packed-private.elf")
    candidate = (build / "R707-FILM-OFFLINE-UNVERIFIED.fwi").read_bytes()
    require(candidate == expected, "Candidate does not reproduce from packed ELF")
    # The outer RAM entry is reachable only if the physical loader accepts it.
    # Trace the first instructions separately from update and storage code.
    outer = records[0]
    for fwi in (original, candidate):
        trace(fwi[HEADER.size :], *outer.fields[5:])
    start = records[1].offset
    end = records[-1].offset + len(records[-1].encode())
    stock, film = [page_list(f[start:end]) for f in (original, candidate)]
    changed = [i for i, (a, b) in enumerate(zip(stock, film, strict=True)) if a != b]
    require(len(stock) == 8120 and changed, "No changed bundle")
    restore, update = schedule(original), schedule(candidate)
    require(
        [(p, len(v)) for p, v in restore] == [(p, len(v)) for p, v in update],
        "Different schedule",
    )
    require(replay(stock, update[:1])[0] == ERASED, "Expected first block erase")
    cuts = failures(stock, film, update)
    # Compare restoration from a complete, a blank, and a partial image.
    # This assumes a fully functioning update service and stable block map.
    partial = next(
        i + 1
        for i, (page, data) in enumerate(update)
        if page == changed[0] and len(data) == 1
    )
    for mem in (
        film,
        [ERASED] * len(stock),
        replay(stock, update[:1]),
        replay(stock, update[:partial]),
    ):
        require(replay(mem, restore) == stock, "Stock replay mismatch")
    return {
        "backup_matches_all_three_local_files": True,
        "stock_sha256": FW_HASH,
        "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
        "candidate_matches_elf": True,
        "both_ram_entries_reach_first_peripheral": True,
        "changed_bytes": sum(x != y for x, y in zip(original, candidate, strict=True)),
        "changed_bundle_pages": changed,
        "synthetic_maps": [allocation_probe(original, k) for k in (1, 4, 8)],
        "changed_logical_blocks": sorted({p // BLOCK for p in changed}),
        "model": "Identical logical block map, 32-page erase, no bad blocks, no interrupted individual writes",
        "event_boundaries": len(update),
        "boundaries_with_first_page_erased": cuts.pop("first_page_erased", 0),
        "boundary_states": dict(cuts),
        "running_application_name_comparison_only": names,
        "restored_if_updater_restarts": [
            "complete Film",
            "blank",
            "first erase",
            "first changed page",
        ],
        "physical_loader_acceptance": "unknown",
        "physical_recovery_after_interruption": "unknown",
        "camera_writes": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.folder, ROOT / "build"), indent=2))

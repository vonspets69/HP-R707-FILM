"""Replay the R707 Color highlight and restore code with mock UI objects."""

import argparse
import hashlib
import json
from pathlib import Path

from check_arm import BASE, call, cpu
from check_color import ORIGIN
from check_fwi import read_record
from check_linked import RAW_FLAG, choose, layout, menu, words
from check_startup import require
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

V2 = "9f76f3135bab8f02baef583b06b7c8316f5183ddaa9afcc52ff22d987eb427ad"


def check(data, prior=False, commit_only=False):
    digest = hashlib.sha256(data).hexdigest()
    if prior:
        require(digest == V2, "Expected the archived Film v2")
    u = cpu()
    u.mem_map(0x8000000, 0x370000)
    for at, kind in [(0x2810, "B"), (0x56210, "E")]:
        r = read_record(data, at, kind)
        u.mem_write(r.fields[4], r.payload)
    parent, children = 0x44000, 0x4A000
    words(u, parent + 0x20, 0x56)
    words(u, parent + 0x84, BASE)
    labels = menu(u)
    help_row = 9 if prior else (16 if len(labels) == 17 else 10)
    require(len(labels) == help_row + 1, "Unexpected row count")
    captured = []

    def mock(uc, pc, size, ctx):
        off = pc - ORIGIN
        if off == 0x25C688:
            result = focus
        elif off == 0x25C6C4:
            result = children + focus * 256
        elif off == 0x25C6E0:
            require(uc.reg_read(UC_ARM_REG_R0) == 0x45, "Help text")
            result = int.from_bytes(
                uc.mem_read(children + help_row * 256 + 0x40, 4), "little"
            )
        elif off == 0x25C7F0:
            require(uc.reg_read(UC_ARM_REG_R1) == 0x38, "Color setting")
            captured.append(uc.reg_read(UC_ARM_REG_R2))
            result = 0
        else:
            raise ValueError("Unexpected call")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, pc + 4)

    for site in (0x25C688, 0x25C6C4, 0x25C6E0, 0x25C7F0):
        u.hook_add(UC_HOOK_CODE, mock, begin=ORIGIN + site, end=ORIGIN + site)

    def native(row):
        return row if prior or row < 3 else 0

    count = 0
    for saved in range(help_row):
        setting, raw = choose(u, saved)
        layout(u, setting, saved, labels, True)
        words(u, parent + 0xA4, saved)
        state = bytes(u.mem_read(ORIGIN + 0x9EE88, 2116))
        for focus in range(help_row + 1):
            words(u, parent + 0xC0, 0)
            captured.clear()
            for restore in [0, 1]:
                require(
                    call(u, ORIGIN + 0x25C65C, parent, restore, limit=400) == 1,
                    "Preview result",
                )
            expected = (
                []
                if commit_only
                else [native(saved if focus == help_row else focus), native(saved)]
            )
            require(
                captured == expected,
                f"Unexpected preview {saved},{focus}: {captured}",
            )
            require(
                bytes(u.mem_read(ORIGIN + 0x9EE88, 2116)) == state,
                "Preview changed Film state",
            )
            require(
                int.from_bytes(u.mem_read(RAW_FLAG, 4), "little") == raw,
                "Preview changed RAW",
            )
            count += 1
    return {
        "sha256": digest,
        "focus_restore_pairs": count,
        "preview_values": []
        if commit_only
        else [native(row) for row in range(help_row)],
        "uses_hardware": False,
    }


if __name__ == "__main__":
    require(__debug__, "Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate", type=Path)
    p.add_argument("--v2", type=Path)
    p.add_argument("--commit-only", action="store_true", help="Film v5 Color policy")
    args = p.parse_args()
    report = {}
    if args.v2:
        report["v2"] = check(args.v2.read_bytes(), True)
    report["candidate"] = check(
        args.candidate.read_bytes(), commit_only=args.commit_only
    )
    print(json.dumps(report, indent=2))

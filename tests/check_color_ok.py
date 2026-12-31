"""Replay the Color OK control path on TI925T in RAM."""

import argparse
import hashlib
import itertools
import json
import struct
from pathlib import Path

from check_arm import STACK, cpu
from check_color import ORIGIN, run
from check_fwi import read_record
from check_linked import confirm, layout, menu, setup, words
from check_startup import require
from unicorn import UC_ERR_INSN_INVALID, UC_HOOK_CODE, UcError
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

V1 = "5f92ed191af2a621a05d0f6ee72819fe837b67677ee0de73693aa25f2ae4d4e3"


def handler(data):
    # Recreate just the vector copy and address calculation in isolated RAM.
    # This does not model what triggered the original prefetch abort.
    from check_arm import call
    from unicorn.arm_const import UC_ARM_REG_CPSR

    u = cpu()
    u.mem_map(0, 4096)
    u.mem_map(0x8000000, 0x370000)
    u.mem_write(0x8000000, read_record(data, 0x2810, "B").payload)
    call(u, 0x8000000 + 0x28F6C - 0x2838, limit=4096)
    vector = bytes(u.mem_read(4, 0x340))
    require(vector == data[0x2850:0x2B90], "Vector copy")
    base = 0xFFFF0000
    u.mem_map(base, 4096)
    u.mem_write(base + 4, vector)
    u.reg_write(UC_ARM_REG_CPSR, 0x97)
    u.emu_start(base + 12, base + 0xE8, count=16)
    pc = u.reg_read(UC_ARM_REG_PC)
    addr = u.reg_read(UC_ARM_REG_R0)
    require(
        pc == base + 0xE8
        and addr == 0x93
        and bytes(u.mem_read(pc, 4)) == struct.pack("<I", 0xE580D000),
        "Exception display values",
    )
    return {
        "pc": hex(pc),
        "unaligned_store_address": hex(addr),
        "initial_fault_identified": False,
    }


def transitions(count=10):
    """Eulerian circuit over all distinct pairs of selectable rows."""
    edges = {i: [j for j in range(count) if i != j] for i in range(count)}
    edges[0].remove(5)
    edges[0].append(5)
    stack = [0]
    path = []
    while stack:
        if edges[stack[-1]]:
            stack.append(edges[stack[-1]].pop())
        else:
            path.append(stack.pop())
    path.reverse()
    require(
        path[:2] == [0, 5]
        and len(set(itertools.pairwise(path))) == count * (count - 1),
        "Transition coverage",
    )
    return path[1:]


def check(data, previous=False):
    digest = hashlib.sha256(data).hexdigest()
    if previous:
        require(digest == V1, "Expected first Film build")
    clz = [
        i
        for i in range(0x9EE88, 0x9F6CC, 4)
        if struct.unpack_from("<I", data, i)[0] & 0x0FFF0FF0 == 0x016F0F10
    ]
    require(
        clz == ([0x9F0D8, 0x9F0E8, 0x9F114] if previous else []), "Unexpected CLZ count"
    )
    boot = read_record(data, 0x2810, "B")
    app = read_record(data, 0x56210, "E")
    u = cpu()
    u.mem_map(0x108000, 4096)
    u.mem_map(0x8000000, 0x370000)
    for record in (boot, app):
        u.mem_write(record.fields[4], record.payload)
    labels = menu(u)
    layout(u, 0, 0, labels, True)
    packet, timer, entry = 0x4C000, 0x4C100, 0x4C200
    words(u, 0x834EB28, 0x4C300)
    words(u, 0x4C300, packet)
    words(u, 0x834EB2C, 1, 0, 0, 0x4C400)
    words(u, 0x8365B60, timer)
    events = []

    def mock(uc, pc, size, ctx):
        off = pc - ORIGIN
        if off == 0x228A74:
            require(
                uc.reg_read(UC_ARM_REG_R0) == 0
                and uc.reg_read(UC_ARM_REG_R1) == 0x38
                and uc.reg_read(UC_ARM_REG_R2) == packet,
                "Callback arguments",
            )
            events.append(int.from_bytes(uc.mem_read(packet + 4, 2), "little"))
            value = 0
        elif off == 0x22BD50:
            require(uc.reg_read(UC_ARM_REG_R0) == 20, "Timer size")
            value = entry
        else:
            require(off == 0x22BD64, "Clock service")
            value = 100
        uc.reg_write(UC_ARM_REG_R0, value)
        uc.reg_write(UC_ARM_REG_PC, pc + 4)

    for site in [0x228A74, 0x22BD50, 0x22BD64]:
        u.hook_add(UC_HOOK_CODE, mock, begin=ORIGIN + site, end=ORIGIN + site)
    results = {}
    count = len(labels) - 1
    require(count in (10, 16) or previous, "Color list length")
    for row in transitions(count):
        words(u, timer + 16, 0)
        expected = row if row < 3 else 0
        # Unicorn may reuse the dispatcher block from the prior continuation.
        u.ctl_remove_cache(ORIGIN + 0x228888, ORIGIN + 0x22888C)
        try:
            choice = confirm(u, row)
        except UcError as err:
            pc = u.reg_read(UC_ARM_REG_PC)
            if not (
                previous
                and row == 5
                and err.errno == UC_ERR_INSN_INVALID
                and pc == ORIGIN + clz[0]
            ):
                raise
            return {
                "build_sha256": digest,
                "first_selection": "Silver",
                "emulator_error": "unsupported CLZ",
                "emulator_pc": hex(pc),
                "clz_count": len(clz),
            }
        require(not previous, "First build should fail on TI925T")
        require(choice == (expected, 0), "Selection")
        # Resume at the original dispatcher with the actual OK handler stack.
        run(u, 0x228888, 0x25ABA0)
        require(u.reg_read(UC_ARM_REG_SP) == STACK, "Unbalanced OK stack")
        require(events == [expected], "Native color packet")
        events.clear()
        require(
            int.from_bytes(u.mem_read(timer + 16, 4), "little") == entry, "Timer linked"
        )
        require(int.from_bytes(u.mem_read(entry + 8, 2), "little") == 7, "Timer event")
        mix, shared, curves = setup(u, expected, (1024, 0, 0, 0, 1024, 0, 0, 0, 1024))
        if row == 5:
            require(
                mix[:3] == mix[3:6] == mix[6:] and not shared and len(set(curves)) == 1,
                "Acros",
            )
        result = (mix, shared, tuple(curves))
        require(
            result == results.setdefault(row, result),
            "Previous selection affected result",
        )
        layout(u, expected, row, labels, True)
    require(
        len({results[i] for i in range(count)}) == count,
        "Color separation",
    )
    return {
        "build_sha256": digest,
        "cpu": "TI925T",
        "clz_count": len(clz),
        "rows": labels,
        "distinct_transitions": count * (count - 1),
        "distinct_color_outputs": count,
        "timer_event": 7,
        "hardware": False,
        "mocked": [
            "UI services",
            "subscriber",
            "allocation",
            "clock",
            "image pipeline registers",
        ],
    }


if __name__ == "__main__":
    require(__debug__, "Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous", type=Path)
    args = p.parse_args()
    report = {
        "hp_handler": handler(
            Path("build/R707-FILM-OFFLINE-UNVERIFIED.fwi").read_bytes()
        )
    }
    if args.previous:
        previous = args.previous.read_bytes()
        require(handler(previous) == report["hp_handler"], "Different handler")
        report["negative_control"] = check(previous, previous=True)
    report["candidate"] = check(
        Path("build/R707-FILM-OFFLINE-UNVERIFIED.fwi").read_bytes()
    )
    print(json.dumps(report, indent=2))

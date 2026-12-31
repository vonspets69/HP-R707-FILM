"""Read-only R707 AF/AE experiments on Film v7 or v8.1. No build or device access."""

import hashlib
import struct
import sys
from pathlib import Path

from unicorn import (
    UC_ARCH_ARM,
    UC_HOOK_CODE,
    UC_MODE_ARM,
    UC_PROT_EXEC,
    UC_PROT_READ,
    Uc,
)
from unicorn.arm_const import UC_ARM_REG_LR as LR
from unicorn.arm_const import UC_ARM_REG_PC as PC
from unicorn.arm_const import UC_ARM_REG_R0 as R
from unicorn.arm_const import UC_ARM_REG_SP as SP

IMAGES = {
    "e280e5595ebd7abe0518d14c5332ac5a96f75aa41b4b0549e49e8c0e08b5b804": "v7",
    "140994972208cc1dd184f81f3660035496dc52346a16952948ab357665b0ddea": "v8.1",
}
E = 0x8000000 - 0x2984
OBJ, RESULT, LENS, STACK, STOP = 0x10000, 0x18000, 0x19000, 0x2F000, 0x30000
PLAN = OBJ + 0x104C


def put(u, p, fmt, *values):
    u.mem_write(p, struct.pack("<" + fmt, *values))


def get(u, p, fmt):
    return struct.unpack("<" + fmt, u.mem_read(p, struct.calcsize("<" + fmt)))[0]


def machine(fw):
    version = IMAGES.get(hashlib.sha256(fw).hexdigest())
    if not version:
        raise ValueError("Expected the Film v7 release or the original Film v8.1 image")
    print(f"Verified R707 FILM {version}")
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    u.mem_map(0x8000000, 0x370000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_write(0x8000000, fw[0x2838:0x560EC] + fw[0x56238:0x348A10])
    u.mem_map(OBJ, 0x21000)
    return u


def start(u, offset, *args):
    u.reg_write(SP, STACK)
    u.reg_write(LR, STOP)
    for i, value in enumerate(args[:4]):
        u.reg_write(R + i, value & 0xFFFFFFFF)
    for i, value in enumerate(args[4:]):
        put(u, STACK + i * 4, "I", value)
    run(u, E + offset, STOP)
    return u.reg_read(R)


def run(u, pc, end):
    u.emu_start(pc, end, count=50000)
    assert u.reg_read(PC) == end, hex(u.reg_read(PC))


def rank(u, scores, local, radius=2):
    # Model measured positions only. Provide empty guard records for HP's second pass.
    assert 1 <= radius <= 4 and 1 <= len(scores) <= 57
    u.mem_write(OBJ, bytes(0x6000))
    put(u, OBJ + 0x6E, "h", radius)
    for i, score in enumerate(scores):
        put(u, OBJ + 0x1634 + 96 * i, "I", score)
    ok = start(
        u,
        0x2ECEDC,
        OBJ,
        0,
        len(scores) - 1,
        RESULT,
        *(RESULT + i * 4 for i in range(1, 6)),
        local,
    )
    return ok, [
        (get(u, RESULT + i * 4, "h"), get(u, RESULT + 12 + i * 4, "I"))
        for i in range(3)
    ]


def fit(u, scores, radius, enabled=True):
    # Call only HP's optional estimation routine. Samples spaced by radius.
    rank(u, scores, 1, radius)
    put(u, OBJ + 0x1F, "B", int(enabled))
    put(u, OBJ + 0x48, "H", sum(v > 0 for v in scores))
    put(u, RESULT, "hxxI", -999, 0)
    ok = start(u, 0x2EF75C, OBJ, RESULT, RESULT + 4)
    return ok, get(u, RESULT, "h"), get(u, RESULT + 4, "I")


def exposure(u, zoom, bv, manual=0, smart=False):
    # Exercise the r1=0,r2=0 capture path. No flash, EV or late gain corrections modeled.
    u.mem_write(OBJ, bytes(0xB000))
    put(u, OBJ + 8, "III", LENS + 0x100, LENS, LENS + 0x200)
    put(u, LENS + 0x108, "I", LENS)
    put(u, LENS + 4, "H", (100, 120, 147, 177, 213, 257, 283)[zoom])
    put(u, LENS + 0x34, "I", LENS + 0x300)
    put(u, OBJ + 0x2E, "B", int(not manual))
    put(u, OBJ + 0x6A, "H", manual or 100)
    limit = get(u, 0x804CC28 + zoom * 2, "H")

    def get_zoom(cpu, pc, size, data):
        assert pc in (E + 0x2D5A20, E + 0x2F1640)
        cpu.reg_write(R, zoom)
        cpu.reg_write(LR, pc + 4)
        cpu.reg_write(PC, pc + 4)

    def proposal(cpu, pc, size, data):
        assert cpu.reg_read(R + 2) == PLAN
        sv = get(cpu, PLAN + 0x18, "h")
        tv = sv + get(cpu, PLAN + 0x12, "h") - get(cpu, PLAN + 0x16, "h")
        if (
            smart
            and get(cpu, OBJ + 0x2E, "B") == 1
            and get(cpu, OBJ + 0x2F, "B") < 3
            and sv in (1280, 1536)
        ):
            while sv < 1792 and tv < target_tv:
                step = min(256, 1792 - sv)
                sv += step
                tv += step
            put(cpu, PLAN + 0x18, "h", sv)
            put(cpu, PLAN + 0x0E, "H", 100 << ((sv - 1280) // 256))

    target_tv = {16666: 1514, 11111: 1663, 8000: 1784}[limit]
    hooks = [
        u.hook_add(UC_HOOK_CODE, cb, begin=E + pos, end=E + pos)
        for pos, cb in [
            (0x2D5A20, get_zoom),
            (0x2F1640, get_zoom),
            (0x2D33AC, proposal),
        ]
    ]
    try:
        start(u, 0x2D2F50, OBJ, 0, 0, bv, 0)
    finally:
        for hook in hooks:
            u.hook_del(hook)
    return tuple(
        get(u, PLAN + off, fmt)
        for off, fmt in [
            (0, "I"),
            (4, "I"),
            (12, "H"),
            (14, "H"),
            (16, "H"),
            (18, "h"),
            (22, "h"),
            (24, "h"),
            (26, "h"),
        ]
    )


def check_af(u):
    # Precision hypothesis: verify an estimated peak with three actual positions.
    coarse = [
        20000 - 200 * (i - 10) ** 2 if i % 3 == 0 and abs(i - 10) <= 9 else 0
        for i in range(24)
    ]
    assert rank(u, coarse, 1, 3)[1][0] == (9, 19800)
    assert fit(u, coarse, 3, enabled=False)[0] == 0
    assert fit(u, coarse, 3) == (1, 10, 20000)
    # Confirm only an interior maximum. Do not invent a successful lock.
    for measured, expected in [
        ([19800, 20000, 19800], 10),
        ([19800, 18000, 17000], None),
        ([1, 1, 1], None),
        ([0, 100, 50], None),
    ]:
        triplet = [0] * 9 + measured
        best = rank(u, triplet, 1, 1)[1][0][0]
        verified = (
            best
            if (
                best == 10
                and min(measured) > 0
                and measured[1] > max(measured[0], measured[2])
            )
            else None
        )
        assert verified == expected
    # A synthetic single-frame spike changes the winner. Recheck the suspect
    # position twice in the model. This does not simulate the DSP or motor.
    scores = [2000, 3500, 6000, 9000, 6400, 3900, 11000, 1800]
    for local in (0, 1):
        _, peaks = rank(u, scores, local)
        assert peaks[0] == (6, 11000)
        confirmed = scores.copy()
        confirmed[6] = sorted([scores[6], 2200, 2100])[1]
        assert rank(u, confirmed, local)[1][0] == (3, 9000)
    assert rank(u, [0] * 8, 1)[1][0][1] == 0
    print(
        "HP coarse 9, optional HP fit 10. Simulated repeat median changed peak 6 -> 3."
    )


def check_ae(u):
    auto = manual = changed = reached = 0
    for limit, tv in [(16666, 1514), (11111, 1663), (8000, 1784)]:
        for t in (tv - 1, tv):
            put(u, RESULT, "h", t)
            assert (start(u, 0x2D4918, OBJ, RESULT) <= limit) == (t == tv)
    for z in range(7):
        for bv in range(-2 * 256, 8 * 256 + 1, 64):
            before = exposure(u, z, bv)
            after = exposure(u, z, bv, smart=True)
            auto += 1
            if before != after:
                changed += 1
                assert before[1] and after[0] < before[0]
                assert after[2] == before[2] and before[3] < after[3] <= 400
                assert after[4] > before[4] and after[5] == before[5]
                assert after[7] - before[7] == after[8] - before[8]
                reached += int(after[1] == 0)
            for iso in (100, 200, 400):
                ref = exposure(u, z, bv, iso)
                assert ref[3] == iso and ref == exposure(u, z, bv, iso, True)
                manual += 1
    assert changed and reached
    print(
        f"AE: {auto} Auto, {changed} faster, {reached} crossed limit. {manual} manual unchanged."
    )
    for z, bv in [(0, 2), (3, 3.5), (6, 5), (0, -2)]:
        plans = [exposure(u, z, int(bv * 256), smart=a) for a in (False, True)]
        print(z, bv, [(p[3], p[0]) for p in plans])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -B tests/probe_af_ae.py path/to/image.fwi")
    arm = machine(Path(sys.argv[1]).read_bytes())
    check_af(arm)
    check_ae(arm)

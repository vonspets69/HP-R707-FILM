"""Cross-check REA evidence and HP's BOOT label reader in isolated ARM RAM.

Only stock R707 2.00.24 code runs. No USB, raw disk or physical flash I/O.
Optional technician-supplied flat NOR copies are data, never executed.
"""

import argparse
import hashlib
import json
import struct
import tempfile
from pathlib import Path

from check_arm import FW_HASH, STACK, cpu
from check_fwi import roundtrip
from check_startup import BASE, require
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

B = BASE - 0x2838
E = BASE - 0x2984
WINDOW = 16 * 1024


def evidence(folder, name, operation, digest=FW_HASH):
    e = json.loads((folder / (name + ".json")).read_text(encoding="utf-8-sig"))
    a = e["normalized_result"]
    require(
        e["operation"] == operation
        and e["subject"]["identity"]["sha256"] == digest
        and a["artifact"]["sha256"] == digest,
        "REA input mismatch",
    )
    return a


def verify_rea(folder, records):
    entries = {}
    for name, r in zip(("updater-arm", "camera-arm"), records[:2], strict=True):
        a = evidence(folder, name, "inspect_firmware_vector_table")
        require(
            a["vector_table_offset"] == r.offset + 40
            and int(a["vector_table_address"], 16) == r.fields[4]
            and int(a["reset_code_address"], 16) == r.fields[6],
            "REA reset vector",
        )
        entries[name] = a["reset_code_address"]
    a = evidence(folder, "stock-strings-all", "inspect_file_strings")
    require(
        a["window"] == {"offset": 0, "length": len(records[0].encode())}, "Partial scan"
    )
    matches = {}
    for s in a["strings"]:
        if s["encoding"] == "utf-8":
            matches.setdefault(s["value"], []).append(s["offset"])
    for marker, pos in (
        ("BLRevTag: ", 0x1A3F50),
        ("BLBuildStamp: ", 0x1A4260),
        ("BootLoader ", 0x1A4248),
        ("BOOT: %s", 0x1A42A0),
        ("CIntFlashAMDTI", 0x4EAD0),
    ):
        require(pos in matches[marker], "REA marker missing")
    return {
        "reset_targets": entries,
        "rea_strings": a["encoding_counts"],
        "populated_boot_tags": [
            k.split(":")[0]
            for k in (s["value"] for s in a["strings"])
            if any(
                t in k and k.split(t, 1)[1].strip()
                for t in ("BLRevTag: ", "BLBuildStamp: ", "BootLoader ")
            )
        ],
    }


def screen_route(records, share):
    """Trace the normal power-on branch with synthetic button readings."""
    u = cpu()
    u.mem_map(BASE, 0x370000)
    u.mem_write(BASE, records[1].payload + records[2].payload)
    view = 0x44000
    u.reg_write(UC_ARM_REG_SP, STACK)

    def word(address):
        return struct.unpack("<I", u.mem_read(address, 4))[0]

    def text_at(address):
        return bytes(u.mem_read(address, 64)).split(b"\0", 1)[0].decode("ascii").strip()

    def run(start, end):
        u.emu_start(E + start, E + end, count=100)
        require(u.reg_read(UC_ARM_REG_PC) == E + end, f"Unexpected path from {start:x}")

    # Get the button IDs from HP's own button-test name table.
    table = word(E + 0x1A5FA4)
    for k, name in ((6, "Share"), (17, "Flash"), (12, "Four Way Right")):
        require(text_at(word(table + 4 * k)) == name, "Wrong button label")
    run(0x1A19B8, 0x1A19BC)
    run(0x1A19C0, 0x1A19C4)
    for offset, key, pressed in ((0x1A19C8, 17, 1), (0x1A19D8, 6, int(share))):
        run(offset, offset + 4)
        require(u.reg_read(UC_ARM_REG_R0) == key, "Button check")
        u.reg_write(UC_ARM_REG_R0, pressed)
        run(offset + 8, 0x1A19D8 if key == 17 else 0x1A19EC)
    # Omit unrelated device polling and assume Right is released at startup.
    run(0x1A1A90, 0x1A1AD8 if share else 0x1A1AB0)
    message = u.reg_read(UC_ARM_REG_R1)
    require(word(message) == 0x10000002, "Service event")
    mode = word(message + 4)
    require(mode == (16 if share else 1), "Service mode")

    def event():
        u.reg_write(UC_ARM_REG_R0, view)
        u.reg_write(UC_ARM_REG_R1, message)
        u.reg_write(UC_ARM_REG_SP, STACK)

    # Deliver the event directly. No RTOS, storage, peripheral or LCD calls.
    event()
    run(0x1A28D8, 0x1A2F70)
    run(0x1A3138, 0x1A3A98 if share else 0x1A3C3C)
    u.reg_write(UC_ARM_REG_R4, view)
    run(0x1A3BB0 if share else 0x1A3D00, 0x1A3BC0 if share else 0x1A3D04)
    title = text_at(u.reg_read(UC_ARM_REG_R0))
    require(
        title == ("Service Data(1) - HP" if share else "CAMERA SELF-DIAGNOSTICS"),
        "First page",
    )
    run(0x1A3C30 if share else 0x1A3D48, 0x1A3C38 if share else 0x1A3D50)
    # One Right event. Stop before any test can run.
    u.mem_write(message, struct.pack("<4I", 0x2800000C, 0, 0, 0))
    event()
    run(0x1A28D8, 0x1A3DD8 if share else 0x1A3D54)
    if share:
        run(0x1A400C, 0x1A4010)
        second = text_at(u.reg_read(UC_ARM_REG_R0))
        run(0x1A4034, 0x1A4038)
        require(text_at(u.reg_read(UC_ARM_REG_R0)) == "BOOT: %s", "BOOT field")
    else:
        run(0x1A3D60, 0x1A3D78)
        run(0x1A3D7C, 0x1A3D80)
        second = text_at(u.reg_read(UC_ARM_REG_R0)).strip("=")
    require(second == ("Service Data(2)" if share else "CAMERA TESTS"), "Second page")
    return [title, second]


def display(records, window):
    require(len(window) == WINDOW, "Expected a 16 KiB diagnostic window")
    u = cpu()
    u.mem_map(BASE, 0x370000)
    u.mem_write(BASE, records[1].payload + records[2].payload)
    app, flash, view = 0x42000, 0x43000, 0x44000

    def step(start, stop):
        u.emu_start(start, stop, count=1500000)
        require(u.reg_read(UC_ARM_REG_PC) == stop, "Unexpected diagnostic control flow")

    def get32(p):
        return struct.unpack("<I", u.mem_read(p, 4))[0]

    # Reuse an allocated mock driver instead of initializing the RTOS.
    # Execute the AMDTI constructor's vtable assignment and the stock
    # application lookup of its cached internal-flash object.
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_R4, flash)
    step(B + 0x3A3CC, B + 0x3A3D4)
    vtable = get32(flash)
    require(get32(get32(vtable + 4) + 4) == B + 0x4EAD0, "Flash class")
    require(get32(vtable + 0x54) == B + 0x3A3DC, "Unexpected service")
    u.mem_write(get32(B + 0x3A244), struct.pack("<I", flash))
    u.reg_write(UC_ARM_REG_R4, app)
    step(E + 0x1BD73C, E + 0x1BD744)
    require(get32(app + 0x170) == flash, "Application flash field")
    u.reg_write(UC_ARM_REG_R4, app)
    step(E + 0x1732A8, E + 0x1A2860)
    require(u.reg_read(UC_ARM_REG_R1) == flash, "Diagnostic argument")
    u.reg_write(UC_ARM_REG_R0, view)
    step(E + 0x1A2860, E + 0x1A2894)
    # Skip unrelated base UI construction.
    require(u.reg_read(UC_ARM_REG_R6) == flash, "Diagnostic field source")
    step(E + 0x1A2898, E + 0x1A28A0)
    require(get32(view + 0x10) == flash, "Diagnostic flash field")
    u.reg_write(UC_ARM_REG_SP, STACK)
    step(E + 0x1A3DF4, E + 0x1A3E20)
    end = u.reg_read(UC_ARM_REG_R10)
    require(
        (end, u.reg_read(UC_ARM_REG_R0)) == (0x02004000, 0x02000000),
        "Unexpected interval",
    )
    # Map a synthetic buffer only after the driver returns its base.
    u.mem_map(end - WINDOW, WINDOW)
    u.mem_write(end - WINDOW, window)
    step(E + 0x1A3E48, E + 0x1A3FDC)
    p = u.reg_read(UC_ARM_REG_R5)
    require(
        STACK <= p < STACK + 128 or end - WINDOW <= p < end, "Unexpected text address"
    )
    return (
        bytes(u.mem_read(p, min(96, end - p)))
        .split(b"\0", 1)[0]
        .decode("ascii", "replace")
    )


def parse_label(window):
    """Conservative ASCII subset. Only synthetic cases go into the emulator."""
    require(len(window) == WINDOW, "Expected a 16 KiB diagnostic window")

    def printable(value):
        require(value and all(32 <= c < 127 for c in value), "Invalid BOOT text")
        return value.decode("ascii")

    for key in (b"BLRevTag: ", b"BootLoader "):
        _, found, rest = window.partition(key)
        if found:
            version, nul, _ = rest[:49].partition(b"\0")
            require(nul, "Missing or late BOOT terminator")
            text = printable(version)
            _, stamp, tail = window.partition(b"BLBuildStamp: ")
            if key == b"BLRevTag: " and stamp:
                require(len(tail) >= 8, "Short build stamp")
                text += ":" + printable(tail[:8])
            return text
    return "not found"


def readout(paths):
    # A technician must establish the correct origin, byte order and board.
    a, b = paths
    require(a.is_file() and b.is_file() and not a.samefile(b), "Need two regular files")
    require(
        WINDOW <= a.stat().st_size == b.stat().st_size <= 64 * 1024 * 1024,
        "Unexpected sizes",
    )
    data = a.read_bytes()
    require(data == b.read_bytes(), "Readouts disagree")
    require(not data.startswith(b"HPDCFW31"), "FWI is not a flat NOR copy")
    label = parse_label(data[:WINDOW])
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "boot_label": label,
        "matches_reported_text_exactly": label == "7,50 :20040120",
        "matches_driver_span_length": len(data) == 2 * 1024 * 1024,
        "loader_approval": "unknown",
    }


def check_reader():
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "one.bin", Path(d) / "two.bin"
        good = b"BLRevTag: TEST-4\0".ljust(WINDOW, b"\xff")
        a.write_bytes(good)
        b.write_bytes(good)
        short = readout((a, b))
        require(
            short["boot_label"] == "TEST-4" and not short["matches_driver_span_length"],
            "Flat file label",
        )

        def rejected(paths, reason):
            try:
                readout(paths)
            except ValueError as exc:
                require(str(exc) == reason, "Unexpected rejection")
            else:
                raise ValueError(f"Missed rejection: {reason}")

        rejected((a, a), "Need two regular files")
        b.write_bytes(good[:-1] + b"\x00")
        rejected((a, b), "Readouts disagree")
        for data, reason in (
            (good[:-1], "Unexpected sizes"),
            (b"HPDCFW31" + good[8:], "FWI is not a flat NOR copy"),
            (b"BootLoader \x01\0".ljust(WINDOW), "Invalid BOOT text"),
            (b"BLRevTag: X".rjust(WINDOW), "Missing or late BOOT terminator"),
            (b"BLRevTag: X\0BLBuildStamp: 1".rjust(WINDOW), "Short build stamp"),
        ):
            a.write_bytes(data)
            b.write_bytes(data)
            rejected((a, b), reason)

        # Match the reported label and the whole driver span independently.
        full = b"BLRevTag: 7,50 \0BLBuildStamp: 20040120\0".ljust(2097152, b"\xff")
        a.write_bytes(full)
        b.write_bytes(full)
        copy = readout((a, b))
        require(
            copy["matches_driver_span_length"]
            and copy["matches_reported_text_exactly"]
            and copy["loader_approval"] == "unknown",
            "Synthetic service pair",
        )


def check(stock, rea, paths=None):
    raw = stock.read_bytes()
    _, records = roundtrip(raw)
    result = verify_rea(rea, records)
    check_reader()
    cases = {}
    for name, tag in (
        ("empty", b""),
        ("legacy", b"BootLoader TEST-1\0"),
        ("revision", b"BLRevTag: TEST-2\0"),
        ("both", b"BLRevTag: TEST-3\0BLBuildStamp: 20040102_010203\0"),
        # One possible encoding of the owner's transcription, not a NOR dump.
        ("reported_example", b"BLRevTag: 7,50 \0BLBuildStamp: 20040120\0"),
    ):
        buf = bytearray([255]) * WINDOW
        buf[128 : 128 + len(tag)] = tag
        cases[name] = display(records, bytes(buf))
        require(cases[name] == parse_label(bytes(buf)), "Label mismatch")
    require(
        cases
        == {
            "empty": "not found",
            "legacy": "TEST-1",
            "revision": "TEST-2",
            "both": "TEST-3:20040102",
            "reported_example": "7,50 :20040120",
        },
        "Unexpected label",
    )
    # REA used a five-character minimum. Also check the shorter versions
    # directly, including both decimal separators, in the unmodified file.
    hits = {
        token: [
            enc for enc in ("ascii", "utf-16le", "utf-16be") if token.encode(enc) in raw
        ]
        for token in ("7,50", "7.50", "20040120")
    }
    require(not any(hits.values()), "Unexpected stock BOOT text match")
    result.update(
        stock_boot_text_hits=hits,
        stock_sha256=FW_HASH,
        diagnostic_window_bytes=WINDOW,
        diagnostic_window_start="0x02000000",
        service_reader_self_test="passed",
        synthetic_labels=cases,
        simulated_pages_after_right={
            "Flash": screen_route(records, False),
            "Flash + Share": screen_route(records, True),
        },
        loader_acceptance="untested",
    )
    if paths:
        result["service_readout"] = readout(paths)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stock", type=Path)
    p.add_argument("rea", type=Path)
    p.add_argument("--nor-copies", nargs=2, type=Path)
    args = p.parse_args()
    print(json.dumps(check(args.stock, args.rea, args.nor_copies), indent=2))

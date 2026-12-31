"""Offline R707 startup frame check. No camera, flash or updater access."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hashlib
import struct
import zlib

from check_arm import STACK, STOP, cpu
from check_fwi import read_record
from unicorn import UC_HOOK_CODE, UcError
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

BASE = 0x8000000
DELTA = 0x2838
START = 0x481BC
SIZE = 23960
RAW = 320 * 240 * 2
OUT = 0x1100000
STOCK = Path("../HP-R707/unpacked/tahiPP1t.fwi")
FILM = Path("build/film-v5/R707-FILM-OFFLINE-UNVERIFIED.fwi")


def replay(fw):
    boot = read_record(fw, 0x2810, "B")
    assert boot.fields[4] == BASE
    assert struct.unpack_from("<I", fw, START - 4)[0] == SIZE
    assert struct.unpack_from("<I", fw, 0x51B30)[0] == 1
    assert struct.unpack_from("<I", fw, 0x24EC8)[0] == BASE + START - DELTA
    u = cpu()
    u.mem_map(BASE, 0x54000)
    u.mem_write(BASE, boot.payload)
    u.mem_map(OUT - 4096, 0x28000)
    u.mem_write(OUT - 32, b"\xa7" * (RAW + 64))
    heap = 0x1200000
    u.mem_map(heap, 0x40000)

    def pc(n):
        return BASE + n - DELTA

    events = []
    allocated = set()

    def event(uc, addr, size, ctx):
        nonlocal heap
        off = addr - BASE + DELTA
        r0, r1, r2, r3 = [
            uc.reg_read(r)
            for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
        ]
        if off == 0x16280:
            assert 0 < r0 <= 65536
            allocated.add(heap)
            uc.reg_write(UC_ARM_REG_R0, heap)
            heap += (r0 + 7) & ~7
            assert heap <= 0x1240000
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        elif off == 0x16208:
            if r0:
                allocated.remove(r0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        elif off == 0x449D4:
            assert int.from_bytes(uc.mem_read(r1, 4), "little") == RAW
            assert (r0, r2, r3) == (OUT, pc(START), SIZE)
            events.append("inflate")
        elif off == 0x24C30:
            written = int.from_bytes(
                uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 4), "little"
            )
            assert r0 == 0 and written == RAW, (r0, written)
            events.append("decoded")

    for off in (0x16280, 0x16208, 0x449D4, 0x24C30):
        u.hook_add(UC_HOOK_CODE, event, begin=pc(off), end=pc(off))
    u.reg_write(UC_ARM_REG_R0, OUT)
    u.reg_write(UC_ARM_REG_SP, STACK)
    u.reg_write(UC_ARM_REG_LR, STOP)
    try:
        u.emu_start(pc(0x24BAC), pc(0x24C94), count=30000000)
    except UcError:
        print("at", hex(u.reg_read(UC_ARM_REG_PC) - BASE + DELTA), events, allocated)
        raise
    assert u.reg_read(UC_ARM_REG_PC) == pc(0x24C94)
    assert events == ["inflate", "decoded"] and not allocated
    assert (
        u.reg_read(UC_ARM_REG_R0) == OUT
        and u.reg_read(UC_ARM_REG_R1) == 1
        and u.reg_read(UC_ARM_REG_R2) == 2
    )
    for at in (OUT - 32, OUT + RAW):
        assert u.mem_read(at, 32) == b"\xa7" * 32
    result = bytes(u.mem_read(OUT, RAW))
    assert result == zlib.decompress(fw[START : START + SIZE])
    return result


def test_fit(put, fw, frame):
    for invalid in (frame[:-1], frame + b"X", hashlib.shake_128(b"noise").digest(RAW)):
        try:
            put(fw, invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Accepted malformed or oversized slot")
    modified = put(fw, frame)
    assert len(modified) == len(fw)
    assert (
        modified[:START] == fw[:START]
        and modified[START + SIZE :] == fw[START + SIZE :]
    )
    assert modified[START : START + SIZE] != fw[START : START + SIZE]
    assert replay(modified) == frame
    return modified


def put(fw, frame):
    from demo.boot_logo import slot

    if (
        hashlib.sha256(fw).hexdigest()
        != "3559649405270fa7bcea6efdc3269298a350459a14d03082f403082de596f80b"
    ):
        raise ValueError("Expected the verified v5 file")
    return fw[:START] + slot(frame) + fw[START + SIZE :]


def check(png=None):
    import json

    import numpy as np
    from check_arm import FW_HASH
    from check_page_model import pages
    from check_preview import decode
    from check_startup import trace
    from PIL import Image

    from demo.boot_logo import film_frame, to_uyvy

    original = STOCK.read_bytes()
    fw = FILM.read_bytes()
    assert hashlib.sha256(original).hexdigest() == FW_HASH
    assert fw[0x2810:0x56210] == original[0x2810:0x56210]
    assert replay(fw) == replay(original)
    if png:
        with Image.open(png) as im:
            if (
                im.format != "PNG"
                or im.mode != "RGB"
                or im.size != (320, 240)
                or "transparency" in im.info
                or getattr(im, "is_animated", False)
            ):
                raise ValueError("Use one opaque RGB8 PNG, 320x240 pixels, sRGB")
            frame = to_uyvy(np.asarray(im))
    else:
        frame = film_frame()
    n = len(zlib.compress(frame, 9))
    print("Compressed bytes:", n, "of", SIZE)
    changed = test_fit(put, fw, frame)
    boot = read_record(changed, 0x2810, "B")
    trace(boot.payload, *boot.fields[5:])
    model = pages(changed)
    assert model == pages(fw)
    result = {
        "slot_start": hex(START),
        "slot_end_exclusive": hex(START + SIZE),
        "slot_bytes": SIZE,
        "compressed_bytes": n,
        "decoded_bytes": len(frame),
        "arm_matches_original": True,
        "arm_matches_test_frame": True,
        "unchanged_outside_slot": True,
        "page_model": model,
        "device_tested": False,
        "firmware_written": False,
    }
    dest = Path("build/boot-logo")
    dest.mkdir(exist_ok=True)
    label = hashlib.sha256(frame).hexdigest()[:12] if png else "sample"
    (dest / (label + ".json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    for prefix, data in [("original", replay(original)), (label, replay(changed))]:
        array = np.frombuffer(data, "u1").reshape(240, 160, 4)
        Image.fromarray(decode(array, True)).save(dest / (prefix + ".png"))
    print(json.dumps(result, indent=2))
    return changed, result, dest / (label + ".png")


if __name__ == "__main__":
    import argparse

    if not __debug__:
        raise RuntimeError("Assertions required")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("png", nargs="?", type=Path)
    check(p.parse_args().png)

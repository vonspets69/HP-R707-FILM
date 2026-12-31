"""Offline RGB edit test with ARM film code, HP resize/pack and a host JPEG encoder."""

import struct
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from check_arm import BASE, MENU, OUT, PLAN, call, cpu, load_build, select
from check_stock import reference
from PIL import Image
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

ORIGIN = 0x8000000 - 0x2984
RGB, SMALL, PACKED, WORK = 0x1000000, 0x2000000, 0x2040000, 0x2070000
WIDTH, HEIGHT = 2592, 1952


def preview(hp, pixels):
    # Four small line / interpolation buffers replace RTOS heap services.
    allocated = set()

    def allocate(u, pc, length, context):
        assert len(allocated) < 4 and 0 < u.reg_read(UC_ARM_REG_R0) <= 4096
        address = WORK + len(allocated) * 4096
        allocated.add(address)
        u.reg_write(UC_ARM_REG_R0, address)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    def release(u, pc, length, context):
        allocated.remove(u.reg_read(UC_ARM_REG_R0))
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    for pc, service in [(ORIGIN + 0xFEE8, allocate), (ORIGIN + 0xFE70, release)]:
        hp.hook_add(UC_HOOK_CODE, service, begin=pc, end=pc)
    hp.mem_map(RGB, 0x1000000)
    hp.mem_map(SMALL, 0x80000)
    hp.mem_write(RGB, pixels)
    hp.mem_write(BASE, struct.pack("<4I", WIDTH, HEIGHT, 320, 240))
    call(hp, ORIGIN + 0x216E48, RGB, SMALL, BASE, BASE + 8, limit=40000000)
    assert not allocated
    call(hp, ORIGIN + 0x324770, SMALL, PACKED, 320, 240, 320, 320, limit=10000000)
    assert hp.mem_read(RGB, len(pixels)) == pixels
    small = np.frombuffer(hp.mem_read(SMALL, 320 * 240 * 3), np.uint8).reshape(-1, 3)
    packed = np.frombuffer(hp.mem_read(PACKED, 320 * 240 * 2), np.uint8).reshape(-1, 4)
    r, g, b = small.astype(np.int32).T
    y = (19595 * r + 38470 * g + 7471 * b) >> 16
    cb = ((32768 * b - 11055 * r - 21712 * g) >> 16) + 128
    cr = ((32768 * r - 27440 * g - 5328 * b) >> 16) + 128
    assert np.array_equal(packed[:, 1::2].reshape(-1), y)
    assert np.array_equal(packed[:, 0], (cb[::2] + cb[1::2]) // 2)
    assert np.array_equal(packed[:, 2], (cr[::2] + cr[1::2]) // 2)
    return small


def jpeg_setup(hp):
    # Synthetic edit object and an initialized TI image service. Restrict
    # execution to argument marshalling and simulated descriptor writes.
    from check_arm import STACK
    from unicorn.arm_const import (
        UC_ARM_REG_R1,
        UC_ARM_REG_R4,
        UC_ARM_REG_R5,
        UC_ARM_REG_SP,
    )

    target = 0x3000002
    hp.mem_map(0x3000000, 4096)
    hp.mem_write(STACK + 0x18, b"\x11" * 192)
    hp.mem_write(BASE + 4, struct.pack("<II", target, RGB))
    hp.mem_write(BASE + 0x1C, struct.pack("<II", WIDTH, HEIGHT))
    hp.mem_write(0x834D7DC, struct.pack("<I", OUT))
    hp.mem_write(OUT, struct.pack("<I", ORIGIN + 0x14BAE0))
    hp.reg_write(UC_ARM_REG_R1, 0)
    hp.reg_write(UC_ARM_REG_R4, BASE)
    hp.reg_write(UC_ARM_REG_R5, STACK + 0x18)
    hp.reg_write(UC_ARM_REG_SP, STACK)
    for start, end in [(0x3250E4, 0x222140), (0x222170, 0x222284)]:
        hp.emu_start(ORIGIN + start, ORIGIN + end, count=50000)
        assert hp.reg_read(UC_ARM_REG_PC) == ORIGIN + end
        if start == 0x3250E4:
            args = struct.unpack(
                "<11I", hp.mem_read(hp.reg_read(UC_ARM_REG_SP) + 0x4C, 44)
            )
            assert args[4] == 3 * WIDTH and args[6] == 2
    src_hi, src_lo, dst_hi, dst_lo, w, h, _, _, fmt = struct.unpack(
        "<9H", hp.mem_read(0x108000, 18)
    )
    assert ((src_hi << 16) | src_lo) * 2 == RGB
    assert (w, h, fmt) == (WIDTH, HEIGHT, 2)
    end_addr = ((dst_hi << 16) | dst_lo) * 2
    assert 0 < end_addr - target < 4094
    header = bytes(hp.mem_read(target, end_addr - target))
    assert header.startswith(b"\xff\xdb") and header[-14:-12] == b"\xff\xda"
    return header


def check(elf, firmware, photo=None, mode="2"):
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    mode = int(mode)
    if mode not in range(15):
        raise ValueError(mode)
    if photo:
        with Image.open(photo) as image:
            assert image.size == (WIDTH, HEIGHT)
            source = np.asarray(image.convert("RGB"))
    else:
        source = np.random.default_rng(707).integers(
            256, size=(HEIGHT, WIDTH, 3), dtype=np.uint8
        )
    app = cpu()
    sym = load_build(app, elf)
    app.mem_map(RGB, 0x1000000)
    app.mem_write(RGB, source.tobytes())
    select(app, sym, mode)
    app.mem_write(PLAN, bytes(12))
    assert call(app, sym["still_begin"], PLAN, MENU) == 0
    app.mem_write(
        OUT, struct.pack("<6I", RGB, source.nbytes, WIDTH, HEIGHT, 3 * WIDTH, 1)
    )
    assert call(app, sym["still_process"], PLAN, OUT, limit=2500000000) == 0
    assert call(app, sym["still_process"], PLAN, OUT) != 0
    result = bytes(app.mem_read(RGB, source.nbytes))
    rgb = np.frombuffer(result, np.uint8).reshape(source.shape)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from filmi import film

    names = (
        "normal",
        "raw+jpeg",
        "ilta",
        "satama",
        "hopea",
        "dia",
        "katu",
        "provia",
        "xtra",
        "astia",
        "classic_neg",
        "reala",
        "bleach",
        "pro_hi",
        "pro_std",
    )
    peak = 0
    for start in range(0, HEIGHT, 64):
        block = source[start : start + 64]
        expected = (
            block
            if mode < 2
            else np.asarray(film(block.astype("f") / 255, names[mode]))
        )
        peak = max(
            peak, int(np.abs(rgb[start : start + 64].astype(np.int16) - expected).max())
        )
    print("ARM RGB", names[mode], "peak error", peak, flush=True)
    assert peak <= int(mode >= 2)
    hp = reference(firmware)
    small = preview(hp, result)
    assert small.shape == (320 * 240, 3)
    header = jpeg_setup(hp)
    # Host entropy coding, with matching standard Huffman tables, uniform
    # quantization, 4:2:0 and no restart interval. Keep both images in RAM.
    stream = BytesIO()
    Image.fromarray(rgb).save(
        stream, "JPEG", qtables=[[17] * 64] * 3, subsampling=2, optimize=False
    )
    host = stream.getvalue()
    sos = host.index(b"\xff\xda")
    assert host[sos : sos + 14] == header[-14:]
    merged = b"\xff\xd8" + header + host[sos + 14 :]
    with Image.open(BytesIO(merged)) as edited, Image.open(BytesIO(host)) as expected:
        assert edited.size == (WIDTH, HEIGHT)
        assert edited.tobytes() == expected.tobytes()
    print("HP preview, JPEG header, source descriptor and host-coded scan passed")


if __name__ == "__main__":
    check(*sys.argv[1:])

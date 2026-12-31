"""On the serialized local v8 image, exercise ARM branches without hardware."""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from build_v8 import (
    END,
    HOOKS,
    INLINE,
    OPTIONS,
    OUT,
    PAD,
    STATE,
    V7,
    E,
    assemble,
    digest,
)
from check_arm import IDENTITY, STACK
from check_boot_logo import replay
from check_linked import check_rows, choose, confirm, layout, menu, quality, words
from check_page_model import pages
from check_v3 import boot, exif
from check_v5 import (
    CAST,
    draw,
    test_browse,
    test_domain,
    test_empty_ok,
    test_native_priority,
)
from PIL import Image
from unicorn.arm_const import UC_ARM_REG_PC as PC
from unicorn.arm_const import UC_ARM_REG_R0 as R
from unicorn.arm_const import UC_ARM_REG_SP as SP


def run(u, start, end, limit=500000):
    u.emu_start(E + start, E + end, count=limit)
    assert u.reg_read(PC) == E + end, hex(u.reg_read(PC) - E)


def regs(u, **values):
    u.reg_write(SP, STACK)
    for k, v in values.items():
        u.reg_write(R + int(k[1:]), v)


def settings(data):
    u = boot(data)
    labels = menu(u)
    assert (
        len(labels) == 28
        and labels[:16] == menu(boot(V7.read_bytes()))[:16]
        and labels[-1] == "Help..."
    )

    def status():
        return bytes(u.mem_read(E + STATE, 4))

    def press(row):
        prev = status()[0]
        layout(u, prev if prev < 3 else 0, prev, menu(u), True)
        if row != prev:
            assert confirm(u, row, key=12) is None
            assert confirm(u, 27) is None
            native, raw = confirm(u, row)
            assert native == (status()[0] if status()[0] < 3 else 0) and not raw

    for a in range(16):
        for b in range(16):
            if a == b:
                continue
            choose(u, a)
            press(b)
            assert status()[0] == b
    for slot, group in enumerate(OPTIONS, 16):
        for s in group:
            assert menu(u)[slot] == s
            press(slot)
        assert menu(u)[slot] == group[0]
    for row in (13, 16, 17, 18, 19, 20, 21, 22, 23):
        press(row)
    first = status()
    assert first == bytes([13, 1, 1, 117])
    for row in (11, 16, 17, 19, 20, 25):
        press(row)
    second = status()
    assert second == bytes([11, 2, 2, 122])
    for slot, expected in [(24, first), (26, second)]:
        press(slot)
        assert status() == expected
    for raw in (0, 1):
        quality(u, 6 if raw else 0)
        for row in range(16):
            assert choose(u, row) == (row if row < 3 else 0, raw)
            header = exif(u)
            x = Image.Exif()
            x.load(header)
            assert x[270] == labels[row] and header[377:380] == bytes([249, 0x5D, 0xAB])
    return labels


def outputs(data):
    u = boot(data)
    v = boot(V7.read_bytes())
    count = 0
    for row in range(3, 16):
        choose(v, row)
        for matrix in (IDENTITY, CAST):
            old, _ = draw(v, "main", matrix, STACK)
            for strength in range(3):
                for wb in range(3):
                    u.mem_write(E + STATE, bytes([row, strength, wb, 0]))
                    result = None
                    for path in ("main", "app4", "exif"):
                        for sp in (STACK, STACK - 4):
                            got, depth = draw(u, path, matrix, sp)
                            if result is None:
                                result = got
                            assert got == result and not depth
                            count += 1
                    if strength == wb == 0:
                        assert result == old
                    for k, c in enumerate(result[2]):
                        base = np.array(old[2][k], int)
                        ramp = (np.arange(129) * 4095 + 64) // 128
                        base = base + (ramp - base) * strength // 4
                        if wb and k != 1:
                            base = np.minimum(
                                4095,
                                base
                                + (base // 8) * (1 if (k == 0) == (wb == 1) else -1),
                            )
                        assert np.array_equal(c, base), (row, strength, wb, k)
    return count


def live(data, choose=choose):
    u = boot(data)
    desc = 0x42000
    cfg = 0x44000

    def once(native):
        words(u, STACK + 0x60, cfg)
        words(u, cfg + 0x94C, native)
        regs(u, r4=desc, r5=0)
        run(u, 0x2D9F8C, 0x2DA074)
        assert u.reg_read(R) == desc + 0x4C
        w = struct.unpack("<20H", u.mem_read(desc + 0x4C, 40))
        assert max(w) <= 255
        return bytes(w)

    original = [once(i) for i in range(3)]
    frames = set()
    for i in range(3, 16):
        choose(u, i)
        arr = once(0)
        frames.add(arr)
        assert arr[12:] == original[0][12:]
        if i == 5:
            assert not any(arr[3:9])
        assert all(once(n) == original[n] for n in (1, 2))
        choose(u, 18)
        assert once(0) == original[0]
        choose(u, 18)
    assert len(frames) == 13, len(frames)
    return len(frames)


def spatial(data):
    u = boot(data)
    plane = 0x1200100
    u.mem_map(plane - 256, 0x500000)
    desc = 0x42500
    cfg = 0x43000
    words(u, cfg + 4, 0x44000)

    def frame(small, flags, pitch=None):
        w, h, step = (320, 240, 2) if small else (2592, 1952, 1)
        n = w * h * step
        u.mem_write(plane - 32, b"G" * 32 + bytes([128]) * n + b"G" * 32)
        regs(u, r4=cfg if small else desc, r5=cfg)
        u.mem_write(E + STATE, bytes([6, 0, 0, flags]))
        if small:
            words(u, STACK + 0x18, plane, w, h)
            run(u, 0x21EF60, 0x21EF64, 3000000)
        else:
            words(u, desc, plane, 0, 0, pitch or w, 0, w, h)
            run(u, 0x219170, 0x219174, 105000000)
        assert u.reg_read(SP) == STACK and u.reg_read(R + 2) == 0x44000
        assert (
            bytes(u.mem_read(plane - 32, 32))
            == bytes(u.mem_read(plane + n, 32))
            == b"G" * 32
        )
        a = np.frombuffer(u.mem_read(plane, n), "u1").reshape(h, w, step)
        if small:
            assert np.all(a[:, :, 0] == 128)
        return a[:, :, -1]

    assert np.all(frame(False, 0) == 128)
    assert np.all(frame(False, 10, 2560) == 128)
    for small in (False, True):
        for g in (1, 2):
            a = frame(small, g)
            assert abs(a.mean() - 127.5) < 0.2 and a.std() > 0
            if g == 1:
                low = a.std()
            else:
                assert a.std() > low * 1.7
        a = frame(small, 8)
        h, w = a.shape
        assert a[h // 2, w // 2] == 128 and a[1, 1] < 64 and a[-1, -1] < 64
        print(
            "Y plane", w, h, "corner", a[1, 1], "center", a[h // 2, w // 2], flush=True
        )


def stamp(data):
    u = boot(data)
    desc = 0x46000
    mask = 0x47200
    y = 0x1200000
    cb = y + 0x500000
    cr = cb + 2592
    u.mem_map(y, 0xF00000)
    # Match the complete HP foreground call with an opaque and transparent pixel.
    for enabled in (0, 16):
        u.mem_write(E + STATE, bytes([6, 0, 0, enabled]))
        regs(u, r4=desc)
        words(u, desc, y, cb, cr, 2592 + (5184 << 16), 5184, 2592, 1952)
        words(u, STACK, STACK + 0xB0, STACK + 0xB8, 2592, 224)
        words(u, STACK + 0x20, mask)
        words(u, STACK + 0xB0, 2, 1, 2592, 1952, 2, 1, 0x47000)
        u.mem_write(mask, b"\xff\0")
        for p in (y + 2592, cb + 5184, cr + 5184):
            u.mem_write(p, bytes([128]) * 8)
        run(u, 0x221A24, 0x221A38)
        values = []
        for p in (y + 2592, cb + 5184, cr + 5184):
            buf = u.mem_read(p, 8)
            assert buf[:2] == buf[3:5] == buf[5:7] == b"\x80\x80" and buf[7] == 128
            values.append(buf[2])
        assert values == ([150, 54, 203] if enabled else [223, 128, 128]), values
    return values


def bracket(data, choose=choose):
    import io
    import tempfile

    from test_dng import segment

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from bracket_v8 import expand, read_settings, save_settings

    u = boot(data)
    choose(u, 10)
    choose(u, 22)
    header = bytearray(exif(u))
    # The isolated HP builder leaves the external ExifIFD pointer unset.
    struct.pack_into("<I", header, 132, 500)
    header[506:512] = bytes(6)
    header = bytes(header)
    assert header[377:380] == bytes([249, 0x56, 0x8B])
    w, h = 2608, 1968
    pixels = np.arange(w * h, dtype="<u2").reshape(h, w) % 4096
    fields = {
        256: w,
        257: h,
        258: 16,
        259: 1,
        273: 110,
        277: 1,
        278: h,
        279: pixels.nbytes,
    }
    tif = (
        b"II*\0"
        + struct.pack("<IH", 8, len(fields))
        + b"".join(struct.pack("<HHII", k, 4, 1, v) for k, v in fields.items())
        + bytes(4)
    )
    app7 = segment(b"ASTARTOFBOX002" + tif) + b"".join(
        segment(row.tobytes()) for row in pixels
    )
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        folder = Path(folder)
        src = folder / "HPIM0001.JPG"
        jpg = io.BytesIO()
        Image.new("RGB", (2592, 1952)).save(jpg, "JPEG", exif=header)
        original = jpg.getvalue()
        src.write_bytes(original[:2] + app7 + original[2:])
        before = digest(src.read_bytes())
        dest = folder / "developed"
        assert read_settings(src)["C1"] == {
            "Color": "Velvia 100",
            "Film": "75%",
            "WB": "Warm",
        }
        paths = expand(src, dest)
        assert before == digest(src.read_bytes())
        names = []
        for path in paths:
            with Image.open(path) as im:
                im.load()
                assert im.size == (2592, 1952)
                names.append(im.getexif()[270])
        assert names == ["Velvia 100", "CLASSIC Neg."]
        assert paths[0].read_bytes() != paths[1].read_bytes()
        try:
            expand(src, dest)
        except FileExistsError:
            pass
        else:
            raise AssertionError("duplicate output")
        src.write_bytes(original)
        try:
            expand(src, folder / "other")
        except ValueError as exc:
            assert "RAW" in str(exc)
        else:
            raise AssertionError("Accepted no RAW")
        choose(u, 22)
        choose(u, 19)
        choose(u, 17)
        header = exif(u)
        assert header[377:380] == bytes([248, 4, 1])
        Image.new("RGB", (32, 24)).save(src, "JPEG", exif=header)
        settings = json.loads(save_settings(src, dest).read_text())
        assert (
            settings["WB"] == "Warm"
            and settings["Grain"] == "Fine"
            and settings["Color"] == "ASTIA/SOFT"
        )
        return names


def routing(data):
    u = boot(data)
    desc = 0x42000
    words(u, desc + 4, 0x44000)
    for size in [(2592, 1952), (1280, 960)]:
        for stock in (0, 1):
            for effect in (0, 1, 2, 4, 8, 16, 32, 64):
                u.mem_write(E + STATE, bytes([6, 0, 0, effect]))
                regs(u, r5=desc)
                words(u, 0x44000 + 0x954, stock)
                words(u, 0x44000 + 0x980, 0)
                words(u, STACK + 0xC0, *size)
                use = stock or (size == (2592, 1952) and (effect & 15))
                run(u, 0x218EC0, 0x218ED8 if use else 0x219214, 80)
    for enabled in (0, 16):
        for fg in (16, 224):
            u.mem_write(E + STATE, bytes([6, 0, 0, enabled]))
            regs(u, r1=0x41000, r2=0x42000, r3=0x43000)
            words(u, STACK, STACK + 0xB0, STACK + 0xB8, 640, fg)
            words(u, STACK + 0xB0, 2, 1, 320, 240)
            words(u, 0x43000, 2, 1)
            u.mem_write(0x41000, bytes([255, 255]))
            u.mem_write(0x42000 + 640, bytes([128]) * 16)
            run(u, 0x221CFC, 0x221E10)
            value = u.mem_read(0x42000 + 640, 16)
            assert value[4:8:2] == (
                bytes([54, 204]) if enabled and fg == 224 else bytes([128, 128])
            )
            assert value[:4] + value[8:] == bytes([128]) * 12


def ae_series(data, choose=choose, names=None):
    from check_arm import OUT as config
    from unicorn.arm_const import UC_ARM_REG_LR

    u = boot(data)
    # Enter the real bracket dispatch before HP selects +/-EV. Stub out
    # only the settings object and the exposure-value table.
    shared = struct.unpack_from("<I", data, 0x1AA9D8)[0]
    root, ev, lookup, values = 0x51100, 0x51900, 0x52300, 0x52600
    owner, job = 0x53000, 0x53100
    words(u, shared, root)
    words(u, struct.unpack_from("<I", data, 0x1AA5E0)[0], root)
    words(u, root + 0x1A4, ev)
    words(u, ev + 0x338, 9)
    words(u, ev + 0x380, 2)
    words(u, root + 0x240, lookup)
    words(u, lookup, 19, values)
    u.mem_write(values, struct.pack("<19h", *range(19)))
    if names is None: names = menu(u)
    for active in (False, True):
        choose(u, 10)
        if active:
            choose(u, 22)
        for i in (0, 1, 2):
            addr = config + i * 0x1000
            regs(u, r4=addr, r5=owner, r0=addr, r1=0)
            run(u, 0x2CD598, 0x2CD59C)
            words(u, owner + 8, i)
            run(u, 0x1AA740, 0x1AA800)
            assert u.reg_read(R) == i
            if i:
                index = int.from_bytes(u.mem_read(addr + 0x996, 2), "little")
                assert index == (9 if active else (7 if i == 1 else 11)), index
        for i in (2, 0, 1):
            # Supply each captured settings address, independent of order.
            expect = [10, 6, 11][i] if active else 10
            ref = boot(data)
            ref.mem_write(
                E + STATE,
                bytes(
                    [
                        expect,
                        int(expect == 6),
                        1 if expect == 6 else 2 if expect == 11 else 0,
                        0,
                    ]
                ),
            )
            for path in ("main", "app4", "exif"):
                got, _ = draw(u, path, IDENTITY, STACK, config=config + 0x1000 * i)
                expected, _ = draw(ref, path, IDENTITY, STACK)
                assert got == expected, (i, path, expect)
            words(u, job, config + 0x1000 * i)
            u.reg_write(R + 4, job)
            u.reg_write(UC_ARM_REG_LR, E + 0x218A88)
            info = Image.Exif()
            info.load(exif(u))
            assert info[270] == names[expect], (i, info[270])
    for i in (1, 2):
        regs(u, r0=config + 0x1000 * i, r1=0)
        run(u, 0x2CD598, 0x2CD59C)
    assert not any(u.mem_read(E + STATE + 12, 8))
    return True


def main():
    data, _ = assemble()
    old = V7.read_bytes()
    assert replay(data) == replay(old)
    assert pages(data) == pages(old)
    assert data[:PAD] == old[:PAD] and data[0x348A10:] == old[0x348A10:]
    undo = bytearray(data)
    for start, end in [(PAD, END), (0x9F61C, 0x9F6CC)] + [
        (i, i + 4) for i in (*HOOKS, *INLINE, 0x9F294, 0x9F2C4)
    ]:
        undo[start:end] = old[start:end]
    assert undo == old
    print("logo + layout passed", flush=True)
    names = settings(data)
    print("menu OK", flush=True)
    count = outputs(data)
    print("output paths OK", count, flush=True)
    frames = live(data)
    assert ae_series(data)
    routing(data)
    colors = stamp(data)
    spatial(data)
    test_browse(data)
    test_empty_ok(data)
    test_native_priority(data)
    cases = test_domain(data)
    names_pc = bracket(data)
    u = boot(data)
    for p in sys.argv[1:]:
        check_rows(u, p, True)
    result = {
        "sha256": digest(data),
        "size": len(data),
        "menu": names,
        "changes": 240,
        "output_cases": count,
        "preview_descriptors": frames,
        "ae_series": True,
        "stamp_yuv": colors,
        "base_table_checks": cases,
        "bracket_pc": names_pc,
        "raw_fixtures": len(sys.argv) - 1,
        "hardware": False,
    }
    target = OUT / "R707-FILM-v8-EXPERIMENTAL.fwi"
    if not target.exists():
        with target.open("xb") as f:
            f.write(data)
    assert target.read_bytes() == data
    (OUT / "report.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(target, result["sha256"])


if __name__ == "__main__":
    main()

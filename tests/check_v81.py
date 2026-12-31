"""Verify the split menus on the serialized, local Film v8.1 image."""

import json
import struct
import sys

import check_v8 as v8
from build_v8 import ACTIONS, OPTIONS, PAD, STATE, TABLE, V7, B, E, digest
from build_v81 import HOOKS, LOGO, OUT, assemble
from check_arm import BASE, STACK, call
from check_boot_logo import replay
from check_linked import (
    check_rows,
    choose,
    confirm,
    layout,
    menu,
    quality,
    read_label,
    words,
)
from check_page_model import pages
from check_v3 import boot, exif
from check_v8 import regs, run
from PIL import Image
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR as LR
from unicorn.arm_const import UC_ARM_REG_PC as PC
from unicorn.arm_const import UC_ARM_REG_R0 as R
from unicorn.arm_const import UC_ARM_REG_SP as SP


def get(u, p, n=4):
    return int.from_bytes(u.mem_read(p, n), "little")


def parent(data, addr, fail=False, stock=False):
    """Run HP's Capture constructor, refresh, arrows, OK and destruction.
    Only memory allocation, icons, hardware services and UI calls are mocked."""
    u = boot(data)
    view, owner, config = 0x41000, 0x42000, 0x43000
    heap = 0x50000
    live = {}
    allocations = []

    def service(uc, pc, size, ctx):
        nonlocal heap
        off = pc - E
        a, b, c = (uc.reg_read(R + i) for i in range(3))
        result = 0
        if off in (0x2EE50, 0x2ED90, 0x303C4):
            n = b * c if off == 0x303C4 else a
            assert 0 < n < 1024
            if not (
                fail
                and pc == E + 0x2EE50
                and sum(size == 52 for _, size in allocations) == 17
            ):
                result = heap
                live[heap] = n
                allocations.append((heap, n))
                uc.mem_write(heap + n, b"guard")
                heap += (n + 15) & ~7
        elif off in (0x2EDD8, 0x2ED40, 0x30608):
            live.pop(a)
        elif off == 0x24B420:
            result = 0x815D614
        elif off == 0x282F64:
            assert a in (0x6A, 0x93)
            result = 0x46500
        elif off == 0x56138:
            result = a
        else:
            assert off in (0x1D138, 0x1D230)
        uc.reg_write(R, result)
        uc.reg_write(PC, uc.reg_read(LR))

    for off in (
        0x2EE50,
        0x2ED90,
        0x303C4,
        0x24B420,
        0x1D138,
        0x1D230,
        0x2EDD8,
        0x2ED40,
        0x30608,
        0x56138,
        0x282F64,
    ):
        u.hook_add(UC_HOOK_CODE, service, begin=E + off, end=E + off)
    from unicorn import UC_HOOK_MEM_INVALID

    def invalid(uc, kind, p, n, value, ctx):
        print("memory", hex(uc.reg_read(PC) - E), hex(p))
        return False

    u.hook_add(UC_HOOK_MEM_INVALID, invalid)
    cap = call(u, E + 0x260BBC, 0, 0, config)
    words(u, view + 0x108, cap)
    words(u, owner + 0xD4, view)
    words(u, 0x8365B58, 0x46000)
    words(u, 0x8365B5C, owner)
    words(u, owner + 0x3C, 0x46800)
    words(u, 0x46000 + 0xD4, 0x46800)
    rows = get(u, cap)
    count = get(u, cap + 32)
    assert count == (16 if fail or stock else 17) and live[rows] == (64 if stock else 68)
    fail = fail or stock

    def pointers():
        return list(struct.unpack(f"<{count}I", u.mem_read(rows, 4 * count)))

    ptr = pointers()
    assert len(set(ptr)) == count and all(live[x] == 52 for x in ptr)
    stock = ptr.copy()
    if not fail:
        new = stock.pop(8)
        assert get(u, new + 24, 2) == 0 and get(u, new + 28) == addr["title"]
        assert read_label(u, addr["title"]) == "FILM settings"
        if "film_icons" in addr:
            from check_packed import icon
            from film_roll import PAIRS, ROLL

            assert u.mem_read(new + 8, 16) != u.mem_read(ptr[7] + 8, 16)
            for i, (bg, fg) in enumerate(PAIRS):
                words(u, STACK + 0x70, i & 1)
                u.mem_write(new, bytes([i >> 1]))
                regs(u, r5=new)
                run(u, 0x2605F8, 0x260654)
                desc = u.reg_read(R)
                assert desc == addr["film_header"] + i * 16
                header = struct.unpack("<4HII", u.mem_read(desc, 16))
                assert header[:5] == (0x811, 36, 26, 0, 255)
                pixels = icon(bytes(u.mem_read(header[5], 180)))
                assert pixels == bytes(
                    fg if p == "#" else bg for row in ROLL for p in row
                )
            u.mem_write(new, bytes(1))
        else:
            assert u.mem_read(new + 8, 16) == u.mem_read(ptr[7] + 8, 16)
        assert get(u, new + 34, 2) == get(u, new + 36) == get(u, new + 40, 2) == 0
        regs(u, r0=new, r2=0x47000)
        run(u, 0x2601C0, 0x260274)
        assert get(u, u.reg_read(SP) + 44) == addr["title"]
    for mode, locked in [(0, 0), (9, 0), (9, 1), (0, 1), (0, 0)]:
        words(u, config + 0x33C, mode)
        words(u, config + 0x28, locked)
        words(u, config + 0x350, 2)
        words(u, config + 0x31C, 1)
        call(u, E + 0x262C90, cap, config)
        assert pointers() == ptr
        assert get(u, stock[7] + 32, 2) == 2 and get(u, stock[8] + 32, 2) == 1
        assert get(u, stock[7], 1) == locked
        if not fail:
            assert get(u, new, 1) == locked and get(u, new + 28) == addr["title"]
        assert [get(u, p + 24, 2) for p in stock[7:13]] == (
            list(range(0x93, 0x99))
            if mode == 9
            else [0x6A, 0x6F, 0x74, 0x79, 0x7E, 0x81]
        )
        visible = [i for i, p in enumerate(ptr) if not get(u, p + 1, 1)]
        for arrow, order in [(0x262C3C, visible), (0x262BE4, visible[::-1])]:
            i = 0xFFFFFFFF
            for expected in order + [0xFFFFFFFF]:
                i = call(u, E + arrow, cap, i)
                assert i == expected
    for i in range(count):
        regs(u, r5=cap, r6=i, r0=1)
        run(u, 0x2625E8, 0x262614)
        assert (get(u, ptr[i] + 24, 2) == 0x3C) == (i == count - 1)
    events = [
        0x20,
        0x21,
        0x2C,
        0x22,
        0x28,
        0x2A,
        0x2B,
        0x29,
        0x25,
        0x26,
        0x27,
        0x30,
        0x32,
        0x1A,
    ]
    if not fail:
        events.insert(8, 0x29)
    for i, event in enumerate(events):
        words(u, view + 0x100, i)
        regs(u, r0=view, r1=config)
        run(u, 0x2642DC, 0x264940)
        msg = u.reg_read(R + 1)
        assert get(u, msg, 2) == 0x4000 + event and get(u, msg + 16) == config, (
            i,
            hex(get(u, msg, 2)),
        )
        if event == 0x29:
            film = i == 8
            u.mem_write(0x45600, bytes(u.mem_read(msg, 20)))
            regs(u, r0=owner, r1=0x45600)
            u.ctl_remove_cache(E + 0x258CD4, E + 0x258CD8)
            run(u, 0x23D13C, 0x258CD4)
            assert u.reg_read(R + 2) == (0x156 if film else 0x56)
            assert u.reg_read(R + 3) == config
            regs(u, r0=0x47000)
            run(u, 0x258CD4, 0x26C17C)
            assert u.reg_read(R + 2) == 0x56
            words(u, 0x47000 + 0x3C, 0x46800)
            run(u, 0x258DC8, 0x2843A4)
            assert get(u, 0x47020, 2) == 0x56
            assert get(u, 0x47074) == (addr["title"] if film else 0x46500)
            assert get(u, 0x47078) == (
                addr.get("film_header", 0x815D614) if film else 0x815D614
            )
            assert u.reg_read(R + 1) == (0xFE if film else 0x6E)
            assert u.reg_read(R + 3) == (0 if film else 2)
    for i, target in [(count - 2, 0x264440), (count - 1, 0x264810), (-1, 0x264810)]:
        words(u, view + 0x100, i & 0xFFFFFFFF)
        regs(u, r0=view, r1=config)
        run(u, 0x2642DC, target)
    call(u, E + 0x261EDC, cap, 3)
    assert not live
    assert all(bytes(u.mem_read(p + n, 5)) == b"guard" for p, n in allocations)


def menus(data, addr):
    u = boot(data)
    title = addr["title"]
    colors = menu(u)
    controls = menu(u, 0xFE)
    assert colors == menu(boot(V7.read_bytes())) and len(colors) == 17
    options = [group.copy() for group in OPTIONS]
    if "film_icons" in addr:
        options[4] = ["Vignette Off", "Vignette 1", "Vignette 2"]
    assert controls == [g[0] for g in options] + ACTIONS

    def state():
        return bytes(u.mem_read(E + STATE, 4))

    def press(row):
        prev = state()
        mode = prev[0]
        if row < 16:
            layout(u, mode if mode < 3 else 0, mode, colors, True, title=0)
            assert confirm(u, 16) is None
            which = None
        else:
            row -= 16
            layout(
                u,
                mode if mode < 3 else 0,
                0,
                menu(u, 0xFE),
                True,
                list_id=0xFE,
                title=title,
            )
            which = title
            regs(u, r6=BASE, r5=row)
            run(u, 0x25B948, 0x25C154)
            assert get(u, STACK + 8) == addr["tip" if row < 7 else "recipe"]
        assert confirm(u, row, key=12, film_title=which) is None
        assert state() == prev
        native, raw = confirm(u, row, film_title=which)
        assert not raw and native == (state()[0] if state()[0] < 3 else 0)

    for a in range(16):
        for b in range(16):
            if a != b:
                choose(u, a, title=0)
                press(b)
                assert state()[0] == b
    choose(u, 15, title=0)
    for i, group in enumerate(options):
        for label in group:
            assert menu(u, 0xFE)[i] == label
            press(16 + i)
            assert state()[0] == 15
        assert menu(u, 0xFE)[i] == group[0]
    for row in (13, 16, 17, 18, 19, 20, 21, 22, 23):
        press(row)
    first = state()
    assert first == bytes([13, 1, 1, 117])
    for row in (11, 16, 17, 19, 20, 25):
        press(row)
    second = state()
    assert second == bytes([11, 2, 2, 122])
    for slot, expected in [(24, first), (26, second)]:
        press(slot)
        assert state() == expected
    for raw in (0, 1):
        quality(u, 6 if raw else 0)
        for row in range(16):
            assert choose(u, row, title=0) == (row if row < 3 else 0, raw)
            header = exif(u)
            x = Image.Exif()
            x.load(header)
            assert x[270] == colors[row] and header[377:380] == bytes([249, 0x5D, 0xAB])
        for bad, tag in [(16, 0), (26, 0), (11, title), (0xFFFF, title)]:
            prev = state()
            choose(u, bad, title=tag)
            assert prev == state()
    return colors, controls


def main():
    args = sys.argv[1:]
    film_icon = bool(args and args[0] == "--film-icon")
    if film_icon:
        args = args[1:]
    output = OUT.parent / "film-next" if film_icon else OUT
    data, addr, old = assemble(film_icon=film_icon)
    undo = bytearray(data)
    for p, q in [(LOGO, PAD), (TABLE + 108, TABLE + 112)] + [
        (i, i + 4) for i in (*HOOKS, 0x260C44, PAD + 0x1DC)
    ]:
        undo[p:q] = old[p:q]
    if film_icon:
        for loc in (addr["vignette_slot"] - B, TABLE + 20 * 4):
            undo[loc : loc + 4] = old[loc : loc + 4]
    assert undo == old
    v82 = film_icon and args[:1] == ["--v82"]
    if v82:
        import build_v82

        assert data == build_v82.base
        data = build_v82.fw
        args = args[1:]
        output = output / "verified-v82"
        output.mkdir(exist_ok=True)
    parent(data, addr)
    parent(data, addr, True)
    print("Capture, stock actions, allocation failure and teardown passed", flush=True)
    colors, controls = menus(data, addr)
    print("Color and FILM settings passed", flush=True)
    assert replay(data) == replay(V7.read_bytes())
    assert pages(data) == pages(old)

    def split(u, row):
        return (
            choose(u, row - 16, title=addr["title"])
            if row >= 16
            else choose(u, row, title=0)
        )

    outputs = v8.outputs(data)
    frames = v8.live(data, split)
    assert v8.ae_series(data, split)
    v8.routing(data)
    stamp = v8.stamp(data)
    v8.spatial(data)
    v8.test_browse(data)
    v8.test_empty_ok(data)
    v8.test_native_priority(data)
    cases = v8.test_domain(data)
    names = v8.bracket(data, split)
    for p in args:
        check_rows(boot(data), p, True)
    result = {
        "sha256": digest(data),
        "size": len(data),
        "color": colors,
        "film_settings": controls,
        "capture_count": 17,
        "profile_changes": 240,
        "output_cases": outputs,
        "preview_descriptors": frames,
        "ae_series": True,
        "stamp_yuv": stamp,
        "base_table_checks": cases,
        "bracket_pc": names,
        "raw_fixtures": len(args),
        "hardware": False,
    }
    target = output / (
        "R707-FILM-next-EXPERIMENTAL.fwi"
        if film_icon
        else "R707-FILM-v8.1-EXPERIMENTAL.fwi"
    )
    if v82:
        target = build_v82.out
    if not target.exists():
        with target.open("xb") as f:
            f.write(data)
    assert target.read_bytes() == data
    (output / "report.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(target, digest(data))


if __name__ == "__main__":
    main()

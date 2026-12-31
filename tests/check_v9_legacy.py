"""Exercise all 16 Color choices with a separate simulated Help string."""

from check_v81 import (
    ACTIONS,
    BASE,
    OPTIONS,
    STACK,
    STATE,
    V7,
    E,
    Image,
    assemble,
    boot,
    choose,
    confirm,
    digest,
    exif,
    get,
    layout,
    menu,
    pages,
    parent,
    quality,
    regs,
    replay,
    run,
    v8,
)


def menus(data, addr):
    u = boot(data)
    title = addr["title"]
    colors = menu(u)
    controls = menu(u, 0xFE)
    assert colors == menu(boot(V7.read_bytes()))[:-1] and len(colors) == 16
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
            which = 0  # Empty title selects Color and keeps row 15 selectable.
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


def check(data):
    _, addr, old = assemble(film_icon=True)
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
        "raw_fixtures": 0,
        "hardware": False,
    }
    return result

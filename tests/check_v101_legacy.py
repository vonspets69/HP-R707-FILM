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


def check(data,expected_boot=None):
    _, addr, old = assemble(film_icon=True)
    parent(data,addr,stock=True)
    colors=["Full Color","Black & White","Sepia"]
    u=boot(data)
    assert menu(u)==colors
    for mode in [0,1,2]:
        for film in [0,6,15]:
            u.mem_write(E+0x9f6ac,bytes([film]))
            layout(u,mode,mode,colors,True,title=0)
        assert choose(u,mode,title=0)[0]==mode
    print("Capture 16 rows and 3 original Color options, navigation and focus OK")
    assert replay(data) == (replay(V7.read_bytes()) if expected_boot is None else expected_boot)
    assert pages(data) == pages(old)

    def split(u, row):
        return (
            choose(u, row - 16, title=addr["title"])
            if row >= 16
            else choose(u, row, title=0)
        )

    outputs = v8.outputs(data)
    frames = v8.live(data, split)
    from check_analog_lcd import profiles
    assert v8.ae_series(data,split,profiles())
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

        "capture_count": 16,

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

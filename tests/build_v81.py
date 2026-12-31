"""Split v8 Capture menus. Build locally in memory, no device access."""

import struct
import sys
import zlib
from pathlib import Path

from build_v8 import PAD, TABLE, B, E, digest
from build_v8 import assemble as base_image
from elftools.elf.elffile import ELFFile

OUT = Path("build/film-v8-1")
sys.path.insert(0, str(OUT / "tools"))
import zopfli.zlib as packer

V8_PIN = "2e2e0f575dd9348802bf6d4330fd98ef4b125bdad5fdb5523910187054954c1c"
LOGO = 0x481BC
START = 0x4CE00
HOOKS = {
    0x261400: "insert",
    0x262CD0: "before",
    0x26383C: "refresh",
    0x2625F4: "exit_row",
    0x264350: "dispatch",
    0x23FD74: "open",
    0x258D08: "base_id",
    0x258DC8: "parent_id",
    0x258E98: "header",
    0x259D7C: "initial",
    0x2844AC: "list_id",
    0x9F2A0: "profiles",
    0x25B1A0: "same",
    0x9EEB0: "choose",
    0x25B948: "footer",
}


def assemble(*, film_icon=False):
    old, v8 = base_image()
    assert digest(old) == V8_PIN
    assert (v8["select_v8"], v8["current"], v8["labels_v8"], v8["exif_v8"]) == (
        0,
        0x124,
        0x134,
        0x1E0,
    )
    data = bytearray(old)
    raw = zlib.decompress(old[LOGO:PAD])
    packed = packer.compress(raw, numiterations=25)
    assert LOGO + len(packed) <= START
    data[LOGO:START] = packed.ljust(START - LOGO, b"\0")
    obj = OUT.parent / "film-next" / "menu.o" if film_icon else OUT / "v81.o"
    with obj.open("rb") as f:
        elf = ELFFile(f)
        assert elf["e_machine"] == "EM_ARM" and elf.little_endian
        assert not elf.get_section_by_name(".rel.text")
        code = bytearray(elf.get_section_by_name(".text").data())
        sym = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
    assert ("film_icons" in sym) == film_icon
    assert B + START == sym["base"]
    assert START + len(code) <= PAD
    for name, value, limit in [
        ("title", "FILM settings", 32),
        ("tip", "OK: next value", 32),
        ("recipe", "OK: save or recall recipe", 52),
    ]:
        blob = (value + "\0").encode("utf-16le")
        assert len(blob) <= limit
        code[sym[name] : sym[name] + len(blob)] = blob
    if film_icon:
        from film_roll import install

        install(code, sym, START, data, v8)
    rows = struct.unpack_from("<29I", old, TABLE)
    struct.pack_into("<18I", code, sym["colors"], *rows[:16], rows[27], 0)
    struct.pack_into("<I", data, TABLE + 27 * 4, 0)
    data[START:PAD] = code.ljust(PAD - START, b"\0")
    # Grow the pointer vector only. The new count is committed after allocation.
    assert struct.unpack_from("<I", old, 0x260C44)[0] == 0xE3A00040
    data[0x260C44] = 68
    addr = {name: B + START + i for name, i in sym.items() if i < len(code)}

    def branch(pos, origin, label, link=False):
        delta = addr[label] - (origin + pos + 8)
        assert delta % 4 == 0 and abs(delta) < 2**25
        struct.pack_into(
            "<I",
            data,
            pos,
            (0xEB000000 if link else 0xEA000000) | ((delta >> 2) & 0xFFFFFF),
        )

    for pos, label in HOOKS.items():
        branch(pos, E, label, label == "header")
    branch(PAD + 0x1DC, B, "options_ready")
    assert len(data) == len(old) and zlib.decompress(data[LOGO:PAD]) == raw
    print("Capture overlay", len(code), "spare", PAD - START - len(code), digest(data))
    if film_icon:
        addr["vignette_slot"] = B + PAD + v8["options"] + 11 * 4
    return bytes(data), addr, old

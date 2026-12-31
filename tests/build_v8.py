"""Private v8 assembly from the verified v7 image. No device I/O."""

import hashlib
import struct
import zlib
from pathlib import Path

import numpy as np
from elftools.elf.elffile import ELFFile

OUT = Path("build/film-v8")
V7 = Path("build/film-v7/R707-FILM-v7-UNVERIFIED.fwi")
PIN = "e280e5595ebd7abe0518d14c5332ac5a96f75aa41b4b0549e49e8c0e08b5b804"
PAD = 0x4D4D0
END = 0x4DF54
TABLE = 0x9F638
STATE = 0x9F6AC
B = 0x8000000 - 0x2838
E = 0x8000000 - 0x2984
INLINE = {0x9EE88: 0xE1A08000, 0x9EE8C: 0xE590094C, 0x9EF10: 0xE1A00000}
HOOKS = {
    0x1AA760: "ae_step",
    0x1AA7FC: "ae_bind",
    0x2CD598: "ae_init",
    0x9EF28: "choose_render",
    0x9F188: "choose_exif",
    0x9EEB0: "select_v8",
    0x9F2A0: "labels_v8",
    0x9F1C4: "exif_v8",
    0x9EFDC: "mix_v8",
    0x9F104: "tone_v8",
    0x2DA070: "live_v8",
    0x218ED4: "route_v8",
    0x21915C: "still_fx",
    0x219170: "still_fx",
    0x21EF60: "small_fx",
    0x221A34: "stamp_v8",
    0x221DC0: "stamp_small",
}
OPTIONS = [
    ["Film 100%", "Film 75%", "Film 50%"],
    ["WB Zero", "WB Warm", "WB Cool"],
    ["Live On", "Live Off"],
    ["Grain Off", "Grain Fine", "Grain Bold"],
    ["Vignette 0", "Vignette 1", "Vignette 2"],
    ["HP Stamp", "Orange Stamp"],
    ["Bracket Off", "Bracket On"],
]
ACTIONS = ["Save C1", "Recall C1", "Save C2", "Recall C2"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def live_table(fw):
    # Fit a luma/chroma map to the firmware recipes around neutral gray.
    # DM310 uses 6 fractional bits, signed chroma and 8-bit register lanes.
    mat = np.array([[19, 38, 7], [-11, -21, 32], [32, -27, -5]], float)
    table = bytearray()
    for i in range(13):
        at = 0x9F2C8 + 40 * i
        m = np.array(struct.unpack_from("<9h", fw, at)).reshape(3, 3) / 1000
        curve = np.array(struct.unpack_from("<21B", fw, at + 18)).reshape(3, 7)
        mid = curve[:, 3]
        scale = np.clip((curve[:, 4] - curve[:, 2]) / 128, 0.45, 1.35)
        approx = np.rint(mat @ np.diag(scale) @ m).astype(int)
        for ch, target in enumerate((64, 0, 0)):
            approx[ch, np.argmax(abs(approx[ch]))] += target - approx[ch].sum()
        uv = np.rint(mat[1:] @ mid / 64).clip(-28, 28).astype(int)
        if i == 2:
            approx[1:] = 0
            uv[:] = 0
        table.extend(struct.pack("<12b", *approx.ravel(), *uv, 0))
    return table


def assemble():
    if not __debug__:
        raise RuntimeError("Assertions required")
    old = V7.read_bytes()
    assert digest(old) == PIN
    fw = bytearray(old)
    assert not any(old[PAD:END])
    assert zlib.decompress(old[0x481BC:PAD]) == zlib.decompress(old[0x481BC:END])
    with (OUT / "v8.o").open("rb") as f:
        e = ELFFile(f)
        assert (
            e["e_machine"] == "EM_ARM"
            and e.little_endian
            and not e.get_section_by_name(".rel.text")
        )
        payload = bytearray(e.get_section_by_name(".text").data())
        symbols = {
            s.name: s["st_value"]
            for s in e.get_section_by_name(".symtab").iter_symbols()
        }

    def text(s):
        assert len(s) <= 20 and s.isascii()
        addr = B + PAD + len(payload)
        payload.extend((s + "\0").encode("utf-16le"))
        return addr

    labels = []
    for i, group in enumerate(OPTIONS):
        for s in group:
            labels.append(text(s))
    struct.pack_into("<18I", payload, symbols["options"], *labels)
    i = symbols["live_lut"]
    payload[i : i + 156] = live_table(old)
    # Relocate the three strings overlapped by the extended pointer list.
    ptrs = list(struct.unpack_from("<17I", old, 0x9F664))
    for i, p in enumerate(ptrs):
        pos = p - E
        name = old[pos : pos + 48].decode("utf-16le").split(chr(0))[0]
        assert name.isascii() and len(name) <= 20
        if i == 11:
            short = (name + "\0").encode("utf-16le")
            assert len(short) <= TABLE - 0x9F61C
            fw[0x9F61C : 0x9F61C + len(short)] = short
            ptrs[i] = E + 0x9F61C
        elif pos + len(name) * 2 + 2 > TABLE:
            ptrs[i] = text(name)
    ptrs = (
        ptrs[:16]
        + [labels[i] for i in [0, 3, 6, 8, 11, 14, 16]]
        + [text(s) for s in ACTIONS]
        + [ptrs[16], 0]
    )
    assert TABLE + 4 * len(ptrs) == STATE
    struct.pack_into("<29I", fw, TABLE, *ptrs)
    for loc in (0x9F294, 0x9F2C4):
        struct.pack_into("<I", fw, loc, E + TABLE)
    # Initial C1 and C2. Save overwrites only the current RAM session.
    struct.pack_into("<II", fw, STATE + 4, 0x00010106, 0x0002000B)
    assert PAD + len(payload) <= END, len(payload)
    fw[PAD : PAD + len(payload)] = payload
    for off, word in INLINE.items():
        struct.pack_into("<I", fw, off, word)
    for off, label in HOOKS.items():
        delta = B + PAD + symbols[label] - (E + off + 8)
        assert delta % 4 == 0 and abs(delta) < 2**25
        struct.pack_into("<I", fw, off, 0xEA000000 | ((delta >> 2) & 0xFFFFFF))
    assert len(fw) == len(old)
    assert zlib.decompress(fw[0x481BC:END]) == zlib.decompress(old[0x481BC:END])
    print("Overlay", len(payload), "free", END - PAD - len(payload), digest(fw))
    return bytes(fw), symbols


if __name__ == "__main__":
    assemble()

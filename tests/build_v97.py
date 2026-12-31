"""Single shutter sound on the tested FILM v9.6 base."""

from pathlib import Path
import struct
from build_v96 import BUILD as BASE, digest, E

BUILD = BASE.parent / "film-v9-7"
V96 = "1722c5452bfdec87e50ac44fa77d2815364eed9bc708a78a9c0ca0bb912c958b"


def assemble(raw):
    assert digest(raw) == V96 and len(raw) == 4504812
    assert struct.unpack_from("<I", raw, 0x1735DC)[0] == E + 0x175628
    assert raw[0x196214:].startswith(b"B:\\SHSTART.SND")
    assert raw[0x196228:].startswith(b"B:\\SHEND.SND")
    fw = bytearray(raw)
    # Event 2 after two SUBS: branch to the existing epilogue instead
    # of loading SHEND (9). Preserve SHSTART (8) and SHUTTER (5).
    pc = 0x175640
    assert struct.unpack_from("<I", raw, pc)[0] == 0x0A000002
    struct.pack_into("<I", fw, pc, 0x0A000000 | ((0x175660 - pc - 8) // 4))
    assert fw[:pc] == raw[:pc] and fw[pc + 1 :] == raw[pc + 1 :]
    return bytes(fw)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    from check_v9_trim import check
    from check_page_model import pages

    fw = assemble((BASE / "R707-FILM-v9.6-TEST.fwi").read_bytes())
    check(fw, shutter=True)
    print(pages(fw))
    BUILD.mkdir(exist_ok=True)
    path = BUILD / "R707-FILM-v9.7-TEST.fwi"
    if not path.exists():
        path.write_bytes(fw)
    assert path.read_bytes() == fw
    print(path, digest(fw))

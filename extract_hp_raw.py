"""Extract the original HP APP7 TIFF and its uncompressed sample strip."""

import hashlib
import struct
import sys
from pathlib import Path


def read_mosaic(p):
    b = p.read_bytes()
    if not b.startswith(b"\xff\xd8"):
        raise ValueError("Not JPEG")
    i = 2
    parts = []
    while i + 4 <= len(b) and b[i] == 255:
        tag = b[i + 1]
        if tag == 218:
            break
        n = int.from_bytes(b[i + 2 : i + 4], "big")
        if n < 2 or i + n + 2 > len(b):
            raise ValueError("Invalid JPEG segment")
        if tag == 231:
            parts.append(b[i + 4 : i + 2 + n])
        i += 2 + n
    magic = b"ASTARTOFBOX002"
    if not parts or not parts[0].startswith(magic + b"II*\0"):
        raise ValueError("No HP RAW TIFF")
    tif = b"".join(parts)[len(magic) :]
    off = struct.unpack_from("<I", tif, 4)[0]
    count = struct.unpack_from("<H", tif, off)[0]
    fields = {}
    for j in range(count):
        k, typ, num, value = struct.unpack_from("<HHII", tif, off + 2 + 12 * j)
        if num == 1 and typ in (3, 4):
            fields[k] = value
    w, h = fields[256], fields[257]
    start, size = fields[273], fields[279]
    raw = tif[start : start + size]
    if (
        (fields[258], fields[259], fields[277], fields[278]) != (16, 1, 1, h)
        or len(raw) != size
        or size != w * h * 2
        or len(parts) < h
        or any(len(row) != w * 2 for row in parts[-h:])
        or raw != b"".join(parts[-h:])
    ):
        raise ValueError("Unexpected TIFF layout")
    return tif, raw, w, h, start


def extract(p):
    tif, raw, w, h, start = read_mosaic(p)
    size = len(raw)
    for ext, data in [(".tif", tif), (".raw", raw)]:
        out = p.with_suffix(ext)
        if not out.exists():
            with out.open("xb") as f:
                f.write(data)
        if out.read_bytes() != data:
            raise ValueError("Output mismatch " + str(out))
        print(out, len(data), hashlib.sha256(data).hexdigest())
    print(w, h, start, size)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        extract(Path(name))

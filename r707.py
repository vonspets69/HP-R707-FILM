"""R707 2.00.24. Convert an HP APP7 JPEG, extracted TIFF or LE16 dump."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

base = Path(__file__).resolve().parent

import numpy as np
import rawpy
import tifffile
from PIL import Image

from extract_hp_raw import extract

profile = json.loads((base / "r707_profile.json").read_text())
M = np.array(profile["matrix"])
white = np.ones(3) @ np.linalg.inv(M)
neutral = white / white.max()
XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.072175],
        [0.0193339, 0.119192, 0.9503041],
    ]
)
cm = np.linalg.inv(XYZ @ M.T) / white.max()


def rats(a):
    return tuple(int(v) for x in np.ravel(a) for v in (round(x * 1000000), 1000000))


def convert(p):
    p = Path(p).resolve()
    ext = p.suffix.lower()
    orientation = 1
    if ext in (".jpg", ".jpeg"):
        with Image.open(p) as im:
            orientation = im.getexif().get(274, 1)
        with tempfile.TemporaryDirectory(dir=p.parent) as tmp:
            src = Path(tmp) / p.name
            shutil.copyfile(p, src)
            extract(src)
            buf = src.with_suffix(".raw").read_bytes()
    elif ext == ".raw":
        buf = p.read_bytes()
    elif ext in (".tif", ".tiff"):
        with Image.open(p) as im:
            if im.size != (2608, 1968) or im.mode != "I;16":
                raise ValueError("Expected HP 16-bit TIFF")
            buf = im.tobytes()
    else:
        raise ValueError("Expected HP JPEG, TIFF or .raw")
    raw = np.frombuffer(buf, "<u2").reshape(1968, 2608)
    if raw.max() > 4095:
        raise ValueError("Unexpected sample range")
    data = np.array(profile["inverse"], np.uint16)[raw]
    output = p.with_suffix(".dng")
    tags = []

    def tag(id, t, vals):
        tags.append((id, t, len(vals) // 2 if t in (5, 10) else len(vals), vals, False))

    tag(271, 2, "Hewlett-Packard")
    tag(272, 2, "HP PhotoSmart R707")
    tag(274, 3, (orientation,))
    tag(33421, 3, (2, 2))
    tag(33422, 1, (0, 1, 1, 2))
    tag(50706, 1, (1, 4, 0, 0))
    tag(50707, 1, (1, 1, 0, 0))
    tag(50708, 2, "HP PhotoSmart R707 experimental")
    tag(50710, 1, (0, 1, 2))
    tag(50711, 3, (1,))
    tag(50714, 3, (profile["black"],))
    tag(50717, 4, (4095,))
    tag(50719, 4, (4, 4))
    tag(50720, 4, (2592, 1952))
    tag(50721, 10, rats(cm))
    tag(50728, 5, rats(neutral))
    tag(50778, 3, (21,))
    tag(50730, 10, rats([np.log2((4095 - profile["black"]) / white.max())]))
    with tempfile.TemporaryDirectory(dir=p.parent) as tmp:
        f = Path(tmp) / output.name
        tifffile.imwrite(
            f,
            data,
            photometric=32803,
            metadata=None,
            extratags=tags,
            software="R707 experimental 1.0",
            rowsperstrip=1968,
        )
        with rawpy.imread(str(f)) as d:
            if not np.array_equal(data, d.raw_image):
                raise ValueError("LibRaw mismatch")
            print(
                d.raw_pattern,
                d.black_level_per_channel,
                d.white_level,
                d.camera_whitebalance,
            )
        if output.exists():
            if f.read_bytes() != output.read_bytes():
                raise FileExistsError(output)
        else:
            f.rename(output)
    print(output)
    return output


if __name__ == "__main__":
    for name in sys.argv[1:]:
        convert(name)

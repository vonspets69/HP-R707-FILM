"""Develop Film v8 C1 and C2 bracket variants from a single embedded APP7 mosaic."""

import argparse
import io
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from extract_hp_raw import read_mosaic
from filmi import develop, recipe
from r707 import convert

LOOKS = (
    "Full Color",
    "Black & White",
    "Sepia",
    "Nostalgic Neg.",
    "Eterna Cinema",
    "Acros",
    "Velvia 100",
    "Classic Chrome",
    "Provia 100F",
    "X-TRA 400",
    "ASTIA/SOFT",
    "CLASSIC Neg.",
    "REALA ACE",
    "ETERNA BLEACH BYPASS",
    "PRO Neg. Hi",
    "PRO Neg. Std",
)
KEYS = (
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
KNOTS = np.array([0, 32, 64, 128, 192, 224, 255], dtype="f")


def unpack(code):
    row, strength, wb = code & 15, (code >> 4) & 3, code >> 6
    if strength > 2 or wb > 2:
        raise ValueError("Invalid v8 recipe")
    return row, 100 - 25 * strength, wb


def render(rgb, code):
    row, percent, wb = unpack(code)
    if row < 3:
        if row:
            gray = rgb @ np.array([0.299, 0.587, 0.114], dtype="f")
            rgb = gray[..., None] * np.array(
                [1, 1, 1] if row == 1 else [1.12, 1, 0.82], dtype="f"
            )
        return np.rint(255 * rgb.clip(0, 1)).astype("u1")
    matrix, curves = recipe(KEYS[row - 3])
    f = percent / 100
    mixed = rgb @ (np.array(matrix, "f") * f + np.eye(3, dtype="f") * (1 - f)).T
    curves = np.array(curves, "f") * f + KNOTS * (1 - f)
    gains = ((1, 1, 1), (1.125, 1, 0.875), (0.875, 1, 1.125))[wb]
    for ch in range(3):
        mixed[..., ch] = np.interp(mixed[..., ch] * 255, KNOTS, curves[ch]) * gains[ch]
    return np.rint(mixed.clip(0, 255)).astype("u1")


def read_settings(src):
    """Recover the menu settings kept in v8's reserved EXIF space."""
    with Image.open(src) as im:
        meta = im.getexif()
        raw = im.info.get("exif", b"")
        name = meta.get(270)
        if (
            im.format != "JPEG"
            or not meta.get(272, "").strip().lower().startswith("hp photosmart r707")
            or name not in LOOKS
            or raw[356:377].split(b"\0")[0] != name.encode("ascii")
            or len(raw) < 380
        ):
            raise ValueError("Expected an original Film v8 photo")
    marker, a, b = raw[377:380]

    def details(code):
        row, strength, wb = unpack(code)
        return {
            "Color": LOOKS[row],
            "Film": f"{strength}%",
            "WB": ("Zero", "Warm", "Cool")[wb],
        }

    if marker == 249:
        return {"Color": name, "Bracket": "On", "C1": details(a), "C2": details(b)}
    if marker != 248 or a > 10 or b & 0xA0 or (b & 3) == 3 or (b & 12) == 12:
        raise ValueError("No complete Film v8 settings in this file")
    return {
        **details(LOOKS.index(name) | (a << 4)),
        "Grain": ("Off", "Fine", "Bold")[b & 3],
        "Vignette": (b >> 2) & 3,
        "Stamp color": "Orange" if b & 16 else "HP",
        "Live": "Off" if b & 64 else "On",
        "Bracket": "Off",
    }


def save_settings(src, out):
    import json

    settings = read_settings(src)
    out.mkdir(parents=True, exist_ok=True)
    file = out / (src.stem + "-recipe.json")
    with file.open("x", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    return file


def expand(src, out):
    with Image.open(src) as im:
        e = im.getexif()
        raw_exif = im.info.get("exif", b"")
        if not (
            im.format == "JPEG"
            and im.size == (2592, 1952)
            and e.get(272, "").strip().lower().startswith("hp photosmart r707")
            and e.get(270) in LOOKS
        ):
            raise ValueError("Expected an original 5 MP R707 Film capture")
        tag = raw_exif[377:380]
        if (
            len(tag) != 3
            or tag[0] != 249
            or raw_exif[356:377].split(b"\0")[0] != e[270].encode("ascii")
        ):
            raise ValueError("Set Color > Bracket On before taking the shot")
        codes = tag[1:]
        meta = {k: e[k] for k in (271, 272, 274, 306) if k in e}
        shot = e.get_ifd(34665)
        keep = {
            k: shot[k]
            for k in (33434, 33437, 34855, 36867, 36868, 37385, 37386)
            if k in shot
        }
    for code in codes:
        unpack(code)
    if codes[0] == codes[1]:
        raise ValueError(
            "C1 and C2 have the same colors. Save distinct recipes before capture."
        )
    paths = [out / (src.stem + f"-C{i}.jpg") for i in (1, 2)]
    if any(p.exists() for p in paths):
        raise FileExistsError("Output already present")
    try:
        _, buf, w, h, _ = read_mosaic(src)
    except ValueError as exc:
        raise ValueError(
            "Use Image Quality > 5MP RAW + JPEG. Embedded RAW required."
        ) from exc
    if (w, h) != (2608, 1968):
        raise ValueError("Unexpected mosaic dimensions")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as d:
        raw = Path(d) / "frame.raw"
        raw.write_bytes(buf)
        rgb = develop(convert(raw))
    result = []
    for p, code in zip(paths, codes):
        row, percent, wb = unpack(code)
        tags = Image.Exif()
        for k, v in meta.items():
            tags[k] = v
        if keep:
            tags[34665] = keep
        tags[270] = LOOKS[row]
        tags[305] = f"R707 FILM v8 PC {percent}% WB {('Neutral', 'Warm', 'Cool')[wb]}"
        image = Image.fromarray(render(rgb, code))
        assert image.size == (2592, 1952)
        dest = io.BytesIO()
        image.save(dest, "JPEG", quality=96, subsampling=0, exif=tags)
        result.append(dest.getvalue())
    for p, b in zip(paths, result):
        with p.open("xb") as f:
            f.write(b)
    return paths


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", nargs="+", type=Path)
    p.add_argument(
        "--out", type=Path, default=Path(__file__).parent / "build" / "brackets"
    )
    args = p.parse_args()
    for source in args.images:
        if read_settings(source)["Bracket"] == "Off":
            print(save_settings(source, args.out))
        else:
            for path in expand(source, args.out):
                print(path)

"""Compare Film v4 with the exact archived v3. No edits to captures or firmware."""

import argparse
import hashlib
import json
import struct
from itertools import combinations
from pathlib import Path

import numpy as np
from check_preview import decode

from h3x0 import unpack

V3 = "114c598bb796169866325a8bec559ad48e305661afda991329108d5ba9f25487"
BASE = 0x9F454
NAMES = (
    "Nostalgic Neg.",
    "Eterna Cinema",
    "Acros",
    "Velvia 100",
    "Classic Chrome",
    "Provia 100F",
    "X-TRA 400",
)
KNOTS = (0, 32, 64, 128, 192, 224, 255)


def palette(image, i):
    at = BASE + 40 * i
    m = np.array(struct.unpack_from("<9h", image, at)).reshape(3, 3)
    curves = np.array(struct.unpack_from("<21B", image, at + 18)).reshape(3, 7)
    assert (m.sum(axis=1) == 1000).all() and (abs(m).sum(axis=1) <= 1450).all()
    assert (np.diff(curves) >= 0).all()
    if NAMES[i] == "Acros":
        assert (m == m[0]).all() and (curves == curves[0]).all()
    return m / 1000, curves


def evaluate(rgb, pal):
    m, c = pal
    mixed = rgb @ m.T
    return np.rint(
        np.stack([np.interp(mixed[..., i], KNOTS, c[i]) for i in range(3)], axis=-1)
    ).astype(np.int16)


def scores(image, rgb):
    mapped = [evaluate(rgb, palette(image, i)) for i in range(len(NAMES))]
    return np.array([np.abs(a - b).mean() for a, b in combinations(mapped, 2)])


def check(old, new, photos):
    assert hashlib.sha256(old).hexdigest() == V3
    assert len(new) == len(old)
    restored = bytearray(new)
    for i in range(len(NAMES)):
        p = BASE + 40 * i
        assert old[p : p + 39] != new[p : p + 39]
        restored[p : p + 39] = old[p : p + 39]
    assert restored == old, "Unexpected change outside seven palette records"
    samples = []
    for path in photos:
        rgb = decode(unpack(path.read_bytes()), False).astype(float)
        samples.append([scores(image, rgb) for image in (old, new)])
    if not samples:
        levels = np.arange(4, 256, 8)
        rgb = np.stack(np.meshgrid(levels, levels, levels), axis=-1)
        samples.append([scores(image, rgb) for image in (old, new)])
    a, b = np.mean(samples, axis=0)
    pairs = [
        {"pair": list(pair), "v3": round(x, 3), "v4": round(y, 3)}
        for pair, x, y in zip(combinations(NAMES, 2), a, b)
    ]
    return {
        "sha256": hashlib.sha256(new).hexdigest(),
        "changed_bytes": sum(x != y for x, y in zip(old, new)),
        "only_palettes_changed": True,
        "preview_count": len(photos),
        "mean_rgb_distance": [round(a.mean(), 3), round(b.mean(), 3)],
        "min_rgb_distance": [round(a.min(), 3), round(b.min(), 3)],
        "wider_pairs": int((b > a).sum()),
        "pairs": pairs,
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photos", type=Path, nargs="*")
    args = parser.parse_args()
    path = Path("build/film-v4/R707-FILM-OFFLINE-UNVERIFIED.fwi")
    report = check(
        (path.parent.parent / "film-v3" / path.name).read_bytes(),
        path.read_bytes(),
        args.photos,
    )
    print(json.dumps(report, indent=2))

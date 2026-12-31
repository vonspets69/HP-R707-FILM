"""Compare the C settings model against all looks on RGB8 input."""

import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from filmi import film


def simulate(rgb, matrix, curves):
    # Uniform node spacing and matrix before curve are model assumptions.
    v = (rgb.astype(np.int32) @ matrix.T).clip(0, 255 * 1024)
    channels = [
        np.interp(v[..., c] / 2040, np.arange(129), curves[c]) for c in range(3)
    ]
    return np.rint(np.stack(channels, axis=-1) * (255 / 4095)).astype(np.uint8)


def check(executable, rgb):
    data = subprocess.check_output([executable, "--dump"], text=True)
    settings = np.fromstring(data, sep=" ", dtype=np.int32).reshape(15, 396)
    print(
        f"{rgb.shape[1]} x {rgb.shape[0]} RGB8, maximum and mean absolute channel error"
    )
    for mode, name in enumerate(
        (
            "normal",
            "raw+jpeg",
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
    ):
        matrix = settings[mode, :9].reshape(3, 3)
        curves = settings[mode, 9:].reshape(3, 129)
        peak = total = 0
        for start in range(0, len(rgb), 64):
            block = rgb[start : start + 64]
            ref = block if mode < 2 else np.asarray(film(block.astype("f") / 255, name))
            actual = simulate(block, matrix, curves)
            diff = np.abs(actual.astype(np.int16) - ref)
            peak = max(peak, int(diff.max()))
            total += int(diff.sum())
        print(f"{name:10} {peak} {total / rgb.size:.5f}")
        if peak > (0 if mode < 2 else 1):
            raise AssertionError(name)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        with Image.open(sys.argv[2]) as photo:
            pixels = np.asarray(photo.convert("RGB"))
    else:
        levels = np.rint(np.linspace(0, 255, 65)).astype(np.uint8)
        pixels = np.stack(np.meshgrid(levels, levels, levels), axis=-1).reshape(
            65, -1, 3
        )
    check(sys.argv[1], pixels)

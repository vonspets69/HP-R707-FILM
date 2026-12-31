"""Check HP H3X0 preview packing and the portable film adapter on real or synthetic data."""

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from filmi import film
from h3x0 import unpack


def decode(packed, video):
    u, y0, v, y1 = packed.astype(float).transpose(2, 0, 1)
    y = np.stack([y0, y1], axis=2).reshape(240, 320)
    u, v = [np.repeat(a - 128, 2, axis=1) for a in (u, v)]
    if video:
        y, u, v = (y - 16) * 255 / 219, u * 255 / 224, v * 255 / 224
    return (
        np.rint(
            np.stack(
                [y + 1.402 * v, y - 0.344136 * u - 0.714136 * v, y + 1.772 * u], axis=-1
            )
        )
        .clip(0, 255)
        .astype("uint8")
    )


def encode(rgb, video):
    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    u, v = [a.reshape(240, 160, 2).mean(2) for a in ((b - y) / 1.772, (r - y) / 1.402)]
    if video:
        y, u, v = 16 + y * 219 / 255, u * 224 / 255, v * 224 / 255
    return np.rint(np.stack([u + 128, y[:, ::2], v + 128, y[:, 1::2]], axis=-1)).clip(
        0, 255
    )


def inspect(path):
    packed = unpack(path.read_bytes())
    with Image.open(path) as im:
        print("Components", im.layer)
        ref = np.asarray(
            im.convert("RGB").resize((320, 240), Image.Resampling.BOX), float
        )
    for video in (False, True):
        expected = encode(ref, video)
        print(
            "Video range",
            video,
            "component MAE",
            np.abs(expected - packed).mean((0, 1)).round(3),
        )
    print("Pearson by byte position vs full-range reference")
    print(
        np.corrcoef(
            np.column_stack(
                (packed.reshape(-1, 4), encode(ref, False).reshape(-1, 4))
            ).T
        )[:4, 4:].round(4)
    )
    return packed


def check(exe, packed):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        src = Path(tmp) / "input"
        dst = Path(tmp) / "output"
        packed.tofile(src)
        for video in (0, 1):
            subprocess.run([exe, src, dst, str(video)], check=True)
            out = np.fromfile(dst, "u1").reshape(15, 240, 160, 4)
            for identity in out[:2]:
                np.testing.assert_array_equal(identity, packed)
            rgb = decode(packed, video).astype("f") / 255
            for i, name in enumerate(
                (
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
                ),
                2,
            ):
                predicted = encode(np.asarray(film(rgb, name)), video)
                error = np.abs(out[i] - predicted)
                print(video, name, round(error.mean(), 4), int(error.max()))
                assert error.max() <= 3 and error.mean() < 0.15
                if name == "hopea":
                    assert (out[i, :, :, ::2] == 128).all()


if __name__ == "__main__":
    check(
        sys.argv[1],
        np.random.default_rng(707).integers(0, 256, (240, 160, 4), dtype=np.uint8),
    )
    if len(sys.argv) > 2:
        check(sys.argv[1], inspect(Path(sys.argv[2])))

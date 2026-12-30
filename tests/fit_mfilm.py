"""Fit compact R707 palettes to offline M-Film spektrafilm tables.

Profile data derived from spektrafilm by Andrea Volpato
https://github.com/andreavolpato/spektrafilm under CC BY-SA 4.0.
M-Film sampled the stock models. HP R707 FILM fits the RGB coefficients.
See profiles/CHANGELOG.txt. No Canon firmware or Canon code required.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

hashes = {
    "pro400h": "c5880750cb6871dc4e74cb9d141104794d7c23e30bdbb1c1fac06c071ae34c8e",
    "velvia100": "7668bb0b008d8a2684174ec418a4760659193d166ec5554c7358e5d7dd874518",
    "provia100f": "64fba655c02d0bc745603036329d76be6d5482b8b93ddc3bc91ad189e250398e",
    "c200": "88f0d2bc845c0900b7d1ca787290c6caf0f5cdc9cfba68f3d7ed0b2e7c0e3c22",
    "xtra400": "eec0a6f67ced2235a6b2effbf7b0f10f2d1278506d53405e3040efc0c136028a",
}
knots = np.array([0, 32, 64, 128, 192, 224, 255])


def lookup(table, rgb):
    # Approximate HP's input as display sRGB. M-Film indexes its 33^3
    # table by Cineon code, with red varying fastest.
    x = rgb / 255
    linear = np.where(x < 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    q = np.rint(8192 * (685 + 300 * np.log10(0.0108 + 0.9892 * linear)) / 1023).astype(
        int
    )
    step = np.array([1, 33, 1089])
    order = np.argsort(-(q % 256), axis=1)
    frac = np.take_along_axis(q % 256, order, axis=1)
    w = -np.diff(frac, axis=1, prepend=256, append=0)
    offset = np.cumsum(step[order], axis=1)
    indices = ((q // 256) @ step)[:, None] + np.column_stack(
        [np.zeros(len(q), int), offset]
    )
    return ((table[indices] * w[:, :, None]).sum(axis=1) + 128) // 256


def cube(levels):
    return np.stack(np.meshgrid(levels, levels, levels), axis=-1).reshape(-1, 3)


def fit(rgb, out, c):
    # Weight everyday colours and neutrals above saturated cube corners.
    weight = (1 + 6 * (1 - np.ptp(rgb, axis=1) / 255) ** 4) + 155 * (
        np.ptp(rgb, axis=1) == 0
    )
    m = np.eye(3, dtype=int)[c] * 1000

    def loss(a):
        if abs(a).sum() > 1450:
            return 1e15, None
        z = (rgb @ a / 1000).clip(0, 255)
        j = np.searchsorted(knots[1:-1], z)
        t = (z - knots[j]) / (knots[j + 1] - knots[j])

        def hist(i, v):
            return np.bincount(i, v * weight, minlength=7)

        diag = hist(j, (1 - t) ** 2) + hist(j + 1, t * t)
        edge = hist(j, t * (1 - t))[:-1]
        h = np.diag(diag) + np.diag(edge, 1) + np.diag(edge, -1)
        y = hist(j, (1 - t) * out) + hist(j + 1, t * out)
        curve = np.maximum.accumulate(
            np.rint(np.linalg.solve(h, y)).clip(0, 255)
        ).astype(int)
        return np.sum(curve * (h @ curve - 2 * y)), curve

    best, curve = loss(m)
    for step in (80, 40, 20, 10, 5, 2, 1):
        for _ in range(6):
            old = best
            for d in [(1, -1, 0), (1, 0, -1), (0, 1, -1)]:
                for sign in (-1, 1):
                    a = m + step * sign * np.array(d)
                    err, v = loss(a)
                    if err < best - 1e-6:
                        best, curve, m = err, v, a
            if best == old:
                break
    return m, curve


def run(root):
    train = cube(np.linspace(0, 255, 15))
    test = cube(np.arange(4, 256, 8))
    results = {}
    for name, digest in hashes.items():
        data = (root / (name + ".tab")).read_bytes()
        if len(data) != 33**3 * 3 or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(name)
        table = np.frombuffer(data, "u1").reshape(-1, 3)
        # Remap nominal white for a display-referred camera JPEG.
        # Maintain the model's black point and hue in the shadows.
        black, white = lookup(table, np.array([[0, 0, 0], [255, 255, 255]])).mean(
            axis=1
        )

        def reference(rgb, table=table, black=black, white=white):
            return (
                (lookup(table, rgb) - black) * (247 - black) / (white - black) + black
            ).clip(0, 255)

        target = reference(train)
        m, v = map(np.array, zip(*(fit(train, target[:, c], c) for c in range(3))))
        pred = np.column_stack(
            [np.interp(test @ m[c] / 1000, knots, v[c]) for c in range(3)]
        )
        err = np.abs(reference(test) - pred)
        print(
            name,
            m.tolist(),
            v.tolist(),
            round(err.mean(), 2),
            round(np.percentile(err, 95), 2),
            round(np.ptp(pred, axis=1).mean(), 1),
        )
        results[name] = [m.tolist(), v.tolist()]
    return results


if __name__ == "__main__":
    root = Path("build/mfilm-tables")
    (root / "fit.json").write_text(json.dumps(run(root), indent=2) + "\n")

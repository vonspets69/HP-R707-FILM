import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

p = Path(sys.argv[1])
x = np.fromfile(p.with_suffix(".raw"), "<u2").reshape(1968, 2608)
y = np.array(Image.open(p))
inv = np.array(
    json.loads(Path(__file__).with_name("r707_profile.json").read_text())["inverse"]
)
lin = inv[x]
R = np.stack(
    [lin[a : a + 1952 : 2, b : b + 2592 : 2] for a in (4, 5) for b in (4, 5)], -1
)
A = np.stack([R[:, :, 0], R[:, :, 1:3].mean(2), R[:, :, 3]], -1)
B = y.reshape(976, 2, 1296, 2, 3).mean((1, 3)) / 255


def block(a):
    return a.reshape(122, 8, 162, 8, 3).mean((1, 3)).reshape(-1, 3)


a = block(A)
b = block(B)

idx = (b.max(1) < 0.95) & (b.min(1) > 0.05)
test = np.arange(len(b)) % 5 == 0


def srgb(z):
    return np.where(
        z <= 0.0031308, 12.92 * z, 1.055 * np.maximum(z, 0) ** (1 / 2.4) - 0.055
    )


def fit(black):
    A = (a - black).clip(0)
    B = np.where(b < 0.04045, b / 12.92, ((b + 0.055) / 1.055) ** 2.4)
    q = idx & ~test
    w = 1 / (0.045 + B.mean(1))
    for i in range(5):
        M = np.linalg.lstsq(A[q] * w[q, None], B[q] * w[q, None], rcond=None)[0]
        err = np.abs(srgb(A @ M) - b).mean(1)
        w = 1 / (0.045 + B.mean(1)) / np.sqrt(1 + (err / 0.06) ** 2)
    return M, err


import json

print(
    "channel correlation",
    np.corrcoef(np.column_stack((R.reshape(-1, 4), B.reshape(-1, 3))).T)[:4, 4:],
)
for n in range(28, 45, 2):
    M, e = fit(n)
    print(n, e[test].mean() * 255, e[test & (b.mean(1) < 0.12)].mean() * 255)
M, e = fit(38)
print(M, np.ones(3) @ np.linalg.inv(M))
print("green pair", np.corrcoef(R[:, :, 1].flatten(), R[:, :, 2].flatten())[0, 1])
print("near black", np.percentile(a[b.max(1) < 0.06], [10, 50, 90], axis=0))

import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from filmi import film

samples = np.indices((16, 16, 16)).reshape(3, -1).T.astype("uint8") * 17
expected = [samples, samples] + [
    np.asarray(film(samples[None].astype("f") / 255, name))[0]
    for name in (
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
]
result = subprocess.check_output([sys.argv[1]], text=True)
actual = np.fromstring(result, sep=" ", dtype=int).reshape(len(expected), -1, 3)
diff = np.max(np.abs(actual - np.array(expected)), axis=(1, 2))
print("Maximum channel errors", diff)
assert np.all(diff <= ([0, 0] + [1] * (len(expected) - 2)))

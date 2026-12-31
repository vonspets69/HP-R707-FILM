"""Local Film v6 build from a private PNG and a verified v5 base."""

import argparse
import hashlib
import json
from pathlib import Path

from check_boot_logo import FILM, SIZE, START, check, replay
from check_packed import exercise
from check_v5 import check as regression


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(png, photos):
    if not __debug__:
        raise RuntimeError("Enable assertions for the offline tests")
    out = Path("build/film-v6")
    out.mkdir(exist_ok=True)
    target = out / "R707-FILM-v6-UNVERIFIED.fwi"
    if target.exists():
        raise FileExistsError(target)
    source = png.read_bytes()
    candidate, logo, preview = check(png)
    assert source == png.read_bytes()
    base = FILM.read_bytes()
    assert candidate[:START] == base[:START]
    assert candidate[START + SIZE :] == base[START + SIZE :]
    exercise(candidate, photos)
    tests = regression(candidate)
    assert digest(candidate) == tests["sha256"]
    report = {
        "input_sha256": digest(source),
        "v5_sha256": digest(base),
        "v6_sha256": digest(candidate),
        "size": len(candidate),
        "changed_bytes": sum(x != y for x, y in zip(base, candidate, strict=True)),
        "logo": {k: v for k, v in logo.items() if k != "firmware_written"},
        "startup_orders_tested": 2,
        "regression": tests,
        "device_tested": False,
    }
    preview_bytes = preview.read_bytes()
    report["preview_sha256"] = digest(preview_bytes)
    with target.open("xb") as f:
        f.write(candidate)
    saved = target.read_bytes()
    assert saved == candidate
    assert replay(saved) == replay(candidate)
    (out / "preview.png").write_bytes(preview_bytes)
    (out / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(target, report["v6_sha256"], report["changed_bytes"], "bytes changed")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("png", type=Path)
    p.add_argument("photos", type=Path, nargs=4)
    args = p.parse_args()
    build(args.png, args.photos)

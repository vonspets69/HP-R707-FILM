"""Build the private Film v7 fixture from stock, the v6 splash and both v7 ELFs."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

from check_arm import BASE, IDENTITY, OUT, PLAN, RAMP, STACK, call, cpu, load_build
from check_boot_logo import SIZE, START, STOCK, replay
from check_linked import V7_NAMES, choose, menu
from check_packed import END, SECOND, assemble, exercise
from check_page_model import pages
from check_v3 import boot
from check_v3 import check as quality_exif
from check_v5 import CAST, draw
from check_v5 import check as regression

OUT_DIR = Path("build/film-v7")
V6 = Path("build/film-v6/R707-FILM-v6-UNVERIFIED.fwi")
EXPECTED_V6 = "6fe9ff1abf409c595e328a3fa8e2f4046133fe0abe1e3fb080418a31f52e56ae"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compare_outputs(data):
    # Compare each serialized ARM path with the separately compiled C pipeline.
    ref, camera = cpu(), boot(data)
    symbols = load_build(ref, OUT_DIR / "film-arm.elf")
    rows = menu(camera)
    assert len(rows) == 17 and tuple(rows[10:16]) == V7_NAMES
    count = 0
    for row in range(3, 16):
        assert choose(camera, row) == (0, 0)
        ref.mem_write(PLAN, struct.pack("<II", row - 1, 0))
        for matrix in (IDENTITY, CAST):
            ref.mem_write(BASE, struct.pack("<9h387H", *matrix, *RAMP))
            assert call(ref, symbols["film_prepare"], PLAN, BASE, OUT) == 0
            expected_mix = struct.unpack("<9h", ref.mem_read(OUT, 18))
            curves = [
                struct.unpack("<129H", ref.mem_read(OUT + 18 + c * 258, 258))
                for c in range(3)
            ]
            assert all(list(c) == sorted(c) and max(c) <= 4095 for c in curves)
            for path in ("main", "app4", "exif"):
                for sp in (STACK, STACK - 4):
                    result, depth = draw(camera, path, matrix, sp)
                    assert depth == 0 and result == (expected_mix, 0, curves), (
                        row,
                        path,
                    )
                    count += 1
    return count


def build(photos):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    stock = STOCK.read_bytes()
    base = V6.read_bytes()
    assert digest(base) == EXPECTED_V6
    packed, layout = assemble(stock, OUT_DIR / "R707-FILM-packed-private.elf")
    end = START + SIZE
    data = packed[:START] + base[START:end] + packed[end:]
    assert len(data) == len(base)
    assert data[:SECOND] == base[:SECOND] and data[END:] == base[END:]
    assert replay(data) == replay(base)
    storage = pages(data)
    assert storage == pages(stock)
    comparisons = compare_outputs(data)
    exercise(data, photos)
    quality_exif(data, expected=16)
    checks = regression(data)
    assert checks["ok"]["distinct_transitions"] == 240
    assert checks["hover"]["focus_restore_pairs"] == 272
    report = {
        "v6_sha256": digest(base),
        "v7_sha256": digest(data),
        "size": len(data),
        "unchanged_outside_film_region": True,
        "v6_splash_identical": True,
        "layout": layout,
        "storage_simulation": storage,
        "startup_orders": 2,
        "raw_fixtures": len(photos),
        "exif_quality_cases": 32,
        "all_profile_output_comparisons": comparisons,
        "regression": checks,
        "device_tested": False,
    }
    target = OUT_DIR / "R707-FILM-v7-UNVERIFIED.fwi"
    if not target.exists():
        with target.open("xb") as f:
            f.write(data)
    assert target.read_bytes() == data
    (OUT_DIR / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(target, digest(data), layout["spare_bytes"], "bytes left")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photos", type=Path, nargs=4)
    build(parser.parse_args().photos)

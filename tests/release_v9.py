"""Local build and readback only. No SD card I/O."""

import json
import os
import sys
import tempfile
from pathlib import Path

from build_v9 import BUILD, V82, assemble, compile_arm, digest


def verify(data, syms):
    import check_v9_cut
    import check_v9_review
    import check_v9_roll
    import check_v9_trim
    import check_v9_ui
    import check_v92_counter

    check_v9_trim.check(data)
    check_v9_cut.check(data)
    roll = check_v9_roll.check(data, syms)
    check_v9_ui.check(data, syms)
    check_v9_review.check(data, syms)
    check_v92_counter.check(data, syms)
    import check_v93

    check_v93.check(data, syms)
    import check_v9_legacy
    from check_page_model import pages

    report = check_v9_legacy.check(data)
    report.update(
        page_model=pages(data), corrupted_page_model=pages(data, corrupt=True)
    )
    report.update(
        base=V82,
        firmware="FILM v9.3 EXPERIMENTAL",
        roll=roll,
        tested=[
            "trim",
            "cut",
            "ui",
            "film_frame",
            "review",
            "legacy",
            "mock_SD",
            "log",
            "initial_counter",
            "saving_counter_share_and_repeat",
        ],
    )
    return report


def release():
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply original FILM v8.2, run without -O")
    source = Path(sys.argv[1]).resolve(strict=True)
    compile_arm()
    data, syms = assemble(source)
    assert (data, syms) == assemble(source)
    final = BUILD / "R707-FILM-v9.3-EXPERIMENTAL.fwi"
    print("Candidate", digest(data), len(data), flush=True)
    with tempfile.NamedTemporaryFile(dir=BUILD, suffix=".candidate", delete=False) as f:
        temp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        reread = temp.read_bytes()
        assert reread == data
        result = verify(reread, syms)
        assert result["sha256"] == digest(data)
        assert temp.read_bytes() == data
        if not final.exists():
            os.link(temp, final)  # Atomic, never replace another build.
        assert final.read_bytes() == data
        for name, report in [("report.json", result), ("symbols.json", syms)]:
            (BUILD / name).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
        print("Verified", final, digest(data), flush=True)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    release()

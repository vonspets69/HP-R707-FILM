"""Build the offline menu simulation using Zig 0.13.0."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
(root / "build").mkdir(exist_ok=True)
exports = [
    "pixels",
    "cursor",
    "selected",
    "opened",
    "count",
    "key",
    "apply",
    "menu_label",
    "menu_id",
    "stock",
]
subprocess.run(
    [
        sys.argv[1] if len(sys.argv) > 1 else "zig",
        "cc",
        "-std=c99",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-Ifirmware",
        "-target",
        "wasm32-freestanding",
        "-Os",
        "-nostdlib",
        "-Wl,--no-entry",
        *["-Wl,--export=" + name for name in exports],
        "firmware/menu.c",
        "firmware/film.c",
        "firmware/uyvy.c",
        "tests/menu_demo.c",
        "-o",
        "build/menu.wasm",
    ],
    cwd=root,
    check=True,
)

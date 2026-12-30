"""Build the freestanding test ELF for the Unicorn ARM926 harness."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
(root / "build").mkdir(exist_ok=True)
symbols = (
    "still_begin",
    "still_process",
    "film_capture",
    "menu_plan",
    "menu_init",
    "menu_label",
    "menu_id",
    "menu_color",
    "menu_open_color",
    "menu_key",
    "film_row",
)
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
        "arm-freestanding-eabi",
        "-mcpu=arm926ej_s",
        "-Os",
        "-g",
        "-ffreestanding",
        "-nostdlib",
        "-Wl,-e,film_prepare",
        *["-Wl,-u," + symbol for symbol in symbols],
        "firmware/film.c",
        "firmware/menu.c",
        "firmware/ipipe.c",
        "firmware/still.c",
        "-o",
        "build/film-arm.elf",
    ],
    cwd=root,
    check=True,
)

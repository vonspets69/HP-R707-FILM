"""Link the local camera application with R707 Film for offline emulation."""

import hashlib
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
fw = Path(sys.argv[1]).read_bytes()
if (
    hashlib.sha256(fw).hexdigest()
    != "a54d94ea13f129cb8e90cbe138e3b0208e6fd3286d03c4a8e186afbb613363b0"
):
    raise ValueError("Expected the original R707 2.00.24 image")
build = root / "build"
build.mkdir(exist_ok=True)
# Import the inner application only. Omit the burner and the FWI container.
camera = fw[0x2838:0x560EC] + fw[0x56238:0x348A10]
if len(camera) != 0x34608C:
    raise ValueError("Application layout mismatch")
temp = build / "camera-private.bin"
with temp.open("xb") as stream:
    stream.write(camera)
try:
    subprocess.run(
        [
            sys.argv[2] if len(sys.argv) > 2 else "zig",
            "cc",
            "-target",
            "arm-freestanding-eabi",
            "-mcpu=arm926ej_s",
            "-Os",
            "-g",
            "-ffreestanding",
            "-nostdlib",
            "-Ifirmware",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-Wl,-T,demo/color_lab.ld",
            "-Wl,-e,hp_entry",
            "-DR707_LINKED_LAB",
            "firmware/film.c",
            "firmware/menu.c",
            "firmware/ipipe.c",
            "firmware/color_lab.c",
            "demo/color_lab.S",
            "-o",
            "build/R707-FILM-private.elf",
        ],
        cwd=root,
        check=True,
    )
finally:
    temp.unlink()
print("Private ARM simulation image built. Contains HP code. Keep local.")

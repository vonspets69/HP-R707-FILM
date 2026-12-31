"""Link the local camera application with R707 Film for offline emulation."""

import argparse
import hashlib
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("stock", type=Path)
parser.add_argument("zig", nargs="?", default="zig")
parser.add_argument(
    "--packed",
    action="store_true",
    help="Share duplicate icons in the offline application",
)
parser.add_argument("--out-dir", type=Path, default=Path("build"))
args = parser.parse_args()
fw = args.stock.read_bytes()
layout = "packed" if args.packed else "lab"
output = "R707-FILM-packed-private.elf" if args.packed else "R707-FILM-private.elf"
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
args.out_dir.mkdir(parents=True, exist_ok=True)
temp = build / "camera-private.bin"
with temp.open("xb") as stream:
    stream.write(camera)
try:
    subprocess.run(
        [
            args.zig,
            "cc",
            "-target",
            "arm-freestanding-eabi",
            "-mcpu=arm9tdmi",
            "-Os",
            "-g",
            "-ffreestanding",
            "-nostdlib",
            "-Ifirmware",
            "-Wall",
            "-Wextra",
            "-Werror",
            f"-Wl,-T,demo/color_{layout}.ld",
            *(["-DR707_PACKED"] if args.packed else []),
            "-Wl,-e,hp_entry",
            "-DR707_LINKED_LAB",
            "firmware/film.c",
            "firmware/menu.c",
            "firmware/ipipe.c",
            "firmware/color_lab.c",
            "demo/color_lab.S",
            "-o",
            str(args.out_dir / output),
        ],
        cwd=root,
        check=True,
    )
finally:
    temp.unlink()
print("Private ARM simulation image built. Contains HP code. Keep local.")

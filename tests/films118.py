"""R707 v11.8. Edit rows, run python films118.py in a new folder.
Copy the resulting FILMS.BIN to the root of the SD card.
Base IDs: 3 Nostalgic Neg, 4 Eterna, 5 Acros, 6 Velvia, 7 Classic Chrome,
8 Provia, 9 X-TRA, 10 Astia, 11 Classic Neg, 12 Reala, 13 Bleach Bypass,
14 Pro Neg Hi, 15 Pro Neg Std. Strength 0/1/2 = 100/75/50 percent.
Highlight, Shadow, Color, Red, Blue: -4..4. Last three switches 0/1.
"""

import struct, zlib
from pathlib import Path

# name, base, strength, highlights, shadows, color, red, blue, chrome, halo, border
films = [
    ("Sunlit 100", 8, 0, 2, 1, 3, 4, -4, 0, 0, 0),
    ("Soft Portrait", 10, 0, -3, 4, -3, 2, -1, 0, 0, 0),
    ("Deep Forest", 6, 0, -2, -2, 4, -4, -2, 1, 0, 0),
    ("Blue Hour", 4, 0, 1, -3, -1, -4, 4, 0, 0, 0),
    ("Silver Frame", 5, 0, 4, -2, -4, 0, 0, 0, 0, 1),
    ("Neon Night", 7, 0, 3, -2, 4, 2, 4, 0, 1, 0),
    ("Faded Summer", 3, 0, -2, 4, -4, 3, -4, 0, 0, 0),
    ("Slide 50", 8, 0, 4, -3, 4, 1, -1, 1, 0, 1),
]


def pack():
    data = bytearray()
    if len(films) != 8:
        raise ValueError("Expected 8 rows")
    for name, base, strength, *fx in films:
        if not (
            name.isascii()
            and name.isprintable()
            and 1 <= len(name) <= 15
            and 3 <= base <= 15
            and 0 <= strength <= 2
            and len(fx) == 8
            and all(-4 <= n <= 4 for n in fx[:5])
            and all(n in (0, 1) for n in fx[5:])
        ):
            raise ValueError(name)
        row = struct.pack(
            "<I8b32s", base | (strength << 8), *fx, name.encode("utf-16le")
        )
        data.extend(row + struct.pack("<I", zlib.crc32(row)))
    return bytes(data)


if __name__ == "__main__":
    data = pack()
    with Path("FILMS.BIN").open("xb") as f:
        f.write(data)

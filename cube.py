import math
import sys
from pathlib import Path

from PIL import Image, ImageFilter


def load_cube(path):
    size = None
    data = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        items = line.partition("#")[0].split()
        if not items or items[0] == "TITLE":
            continue
        if items[0] == "LUT_3D_SIZE":
            if size is not None:
                raise ValueError("Duplicate LUT size")
            size = int(items[1])
            if not 2 <= size <= 65:
                raise ValueError("Expected 2..65")
        elif items[0] in ("DOMAIN_MIN", "DOMAIN_MAX"):
            if list(map(float, items[1:])) != [float(items[0] == "DOMAIN_MAX")] * 3:
                raise ValueError("Expected unit domain")
        else:
            if len(items) != 3 or size is None or len(data) >= size**3:
                raise ValueError("Invalid 3D cube")
            rgb = tuple(map(float, items))
            if not all(math.isfinite(x) and 0 <= x <= 1 for x in rgb):
                raise ValueError("Expected normalized RGB")
            data.append(rgb)
    if not size or len(data) != size**3:
        raise ValueError("Incomplete cube")
    return ImageFilter.Color3DLUT(size, data)


if __name__ == "__main__":
    src, table, dest = map(Path, sys.argv[1:])
    with Image.open(src) as im:
        result = im.convert("RGB").filter(load_cube(table))
    with dest.open("xb") as f:
        result.save(f, format="PNG")

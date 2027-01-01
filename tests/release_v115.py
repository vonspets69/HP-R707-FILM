"""Build test firmware and recipes. Never access a physical SD card."""

from build_v115 import BUILD, assemble, digest, load_base
import sys
import check_v115, check_v115_ui, fx115, films10
import check_v101_cut, check_v9_review, check_v9_trim, check_v101_legacy
from probe_storage_budget import decoder, IMAGES
from check_page_model import pages

if not __debug__:
    raise RuntimeError("Enable assertions")
source = sys.argv[1]
fw, sym = assemble(source)
base = load_base(source)
assert (fw, sym) == assemble(source)
IMAGES[digest(fw)] = "11.5"
IMAGES[digest(base)] = "8.2"
assert decoder(fw, True) == decoder(base, True)
import zlib
assert decoder(fw,False)==zlib.decompress(fw[0x481bc:0x4cdf0])
import af115
af115.check(fw,sym)
check_v115.check(fw, sym)
check_v115_ui.check(fw, sym)
fx115.check(fw, sym)
check_v9_review.check(fw, sym)
check_v9_trim.check(fw, shutter=True, nav_address=sym["nav"])
import nav115
nav115.check(fw,sym)
check_v101_cut.check(fw)
from demo.boot_logo import to_uyvy
import numpy as np
from PIL import Image
with Image.open("demo/v115/fuji.png") as im:
    expected=to_uyvy(np.asarray(im))
assert check_v101_legacy.check(fw,expected)["sha256"] == digest(fw)
print(pages(fw), pages(fw, corrupt=True))
for name, data in [("FILMS.BIN", films10.pack()), ("R707-FILM-v11.5-TEST.fwi", fw)]:
    path = BUILD / name
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data
    print(name, len(data), digest(data))

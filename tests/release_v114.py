"""Build test firmware and recipes. Never access a physical SD card."""

from build_v114 import BUILD, assemble, digest, load_base
import sys
import check_v114, check_v114_ui, fx114, films10
import check_v101_cut, check_v9_review, check_v9_trim, check_v101_legacy
from probe_storage_budget import decoder, IMAGES
from check_page_model import pages

if not __debug__:
    raise RuntimeError("Enable assertions")
source = sys.argv[1]
fw, sym = assemble(source)
base = load_base(source)
assert (fw, sym) == assemble(source)
IMAGES[digest(fw)] = "11.4"
IMAGES[digest(base)] = "8.2"
assert decoder(fw, True) == decoder(base, True)
import af114
af114.check(fw,sym)
check_v114.check(fw, sym)
check_v114_ui.check(fw, sym)
fx114.check(fw, sym)
check_v9_review.check(fw, sym)
check_v9_trim.check(fw, shutter=True, nav_address=sym["nav"])
import nav114
nav114.check(fw,sym)
check_v101_cut.check(fw)
assert check_v101_legacy.check(fw)["sha256"] == digest(fw)
print(pages(fw), pages(fw, corrupt=True))
for name, data in [("FILMS.BIN", films10.pack()), ("R707-FILM-v11.4-TEST.fwi", fw)]:
    path = BUILD / name
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data
    print(name, len(data), digest(data))

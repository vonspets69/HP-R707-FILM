"""Build test firmware and recipes. Never access a physical SD card."""

from build_v100 import BUILD, assemble, digest, load_base
import sys
import check_v100, check_v100_ui, fx10, films10
import check_v9_cut, check_v9_review, check_v9_trim, check_v9_legacy
from probe_storage_budget import decoder, IMAGES
from check_page_model import pages

if not __debug__:
    raise RuntimeError("Enable assertions")
source = sys.argv[1]
fw, sym = assemble(source)
base = load_base(source)
assert (fw, sym) == assemble(source)
IMAGES[digest(fw)] = "10.0"
IMAGES[digest(base)] = "8.2"
assert decoder(fw, True) == decoder(base, True)
check_v100.check(fw, sym)
check_v100_ui.check(fw, sym)
fx10.check(fw, sym)
check_v9_review.check(fw, sym)
check_v9_trim.check(fw, shutter=True)
check_v9_cut.check(fw)
assert check_v9_legacy.check(fw)["sha256"] == digest(fw)
print(pages(fw), pages(fw, corrupt=True))
for name, data in [("FILMS.BIN", films10.pack()), ("R707-FILM-v10.0-TEST.fwi", fw)]:
    path = BUILD / name
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data
    print(name, len(data), digest(data))

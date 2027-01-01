"""Build test firmware and recipes. Never access a physical SD card."""

from build_v121 import BUILD, assemble, digest, load_base
import sys
import check_v121, check_v121_ui, fx121, films118
import check_v101_cut, check_v9_review, check_v9_trim, check_v101_legacy
from probe_storage_budget import decoder, IMAGES
from check_page_model import pages

if not __debug__:
    raise RuntimeError("Enable assertions")
source = sys.argv[1]
fw, sym = assemble(source)
base = load_base(source)
assert (fw, sym) == assemble(source)
IMAGES[digest(fw)] = "12.1"
IMAGES[digest(base)] = "8.2"
assert decoder(fw, True) == decoder(base, True)
import zlib
assert decoder(fw,False)==zlib.decompress(fw[0x481bc:0x4cdf0])
from probe_af_ae import machine, start, put, get, E, R, LR, PC, OBJ, RESULT, UC_HOOK_CODE
u=machine(fw)
def nv(cpu,addr,*args):
    if addr==E+0x1c420:
        if value is not None:put(cpu,cpu.reg_read(R+2),"H",value)
        cpu.reg_write(R,int(value is None))
    else:
        cpu.reg_write(R,0)
    cpu.reg_write(PC,cpu.reg_read(LR))
for offset in (0x1c420,0x1c4bc):
    u.hook_add(UC_HOOK_CODE,nv,begin=E+offset,end=E+offset)
for value,want in [(None,1),(3,1),(0,0),(1,1),(2,2)]:
    start(u,0x197e8,OBJ,RESULT)
    assert get(u,RESULT,"I")==want
print("HP volume missing/invalid Low and saved 0/1/2 OK")
import af121
af121.check(fw,sym)
import trace121
trace121.check(fw,sym)
import speed121
speed121.check(fw,sym)
check_v121.check(fw, sym)
check_v121_ui.check(fw, sym)
fx121.check(fw, sym)
check_v9_review.check(fw, sym)
check_v9_trim.check(fw, shutter=True, nav_address=sym["nav"])
import nav121
nav121.check(fw,sym)
check_v101_cut.check(fw,analog_first=True)
from demo.boot_logo import to_uyvy
import numpy as np
from PIL import Image
with Image.open("demo/v121/fuji.png") as im:
    expected=bytes(x&248 for x in to_uyvy(np.asarray(im)))
assert check_v101_legacy.check(fw,expected)["sha256"] == digest(fw)
print(pages(fw), pages(fw, corrupt=True))
for name, data in [("FILMS.BIN", films118.pack()), ("R707-FILM-v12.1-TEST.fwi", fw)]:
    path = BUILD / name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data
    print(name, len(data), digest(data))

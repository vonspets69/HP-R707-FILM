"""Build test firmware and recipes. Never access a physical SD card."""

from build_v129 import BUILD, assemble, digest, load_base
import sys
import check_v129, check_v129_ui, fx129, films118
import check_v101_cut, check_v9_review, trim129, check_v101_legacy
from probe_storage_budget import decoder, IMAGES
from check_page_model import pages

if not __debug__:
    raise RuntimeError("Enable assertions")
source = sys.argv[1]
fw, sym = assemble(source)
assert 'diag' in sym
base = load_base(source)
assert (fw, sym) == assemble(source)
IMAGES[digest(fw)] = "12.9"
IMAGES[digest(base)] = "8.2"
from build_v129 import play139
assert decoder(fw, True)==play139()!=decoder(base, True)
import flash153
flash153.check(fw,sym)
import flash152
flash152.check(fw)
import usb151
usb151.check(fw,sym)
import lvprobe140
lvprobe140.check(fw,sym)
from io import BytesIO
from xml.etree import ElementTree
from PIL import Image
import struct
assert fw[0x348a10:0x3c3438]==base[0x348a10:0x3c3438]
assert fw[0x3f9810:]==base[0x3f9810:]
pos=0x3c3438
entries={}
for _ in range(2):
    name,size=struct.unpack_from(">20sI",fw,pos)
    pos+=24
    entries[name.rstrip(b"\0").decode()]=fw[pos:pos+size]
    pos+=size
assert not any(fw[pos:0x3f9810])
slides=ElementTree.fromstring(entries["demo.xml"])
assert len(slides)==1 and slides[0].attrib["jpg"]=="01intro.img"
with Image.open(BytesIO(entries["01intro.img"])) as title:
    assert title.size==(320,240) and title.mode=="RGB"
    assert title.convert("L").point(lambda x:255 if x>127 else 0).getbbox()==(55,106,267,134)
    assert all(lo<5 and hi>250 for lo,hi in title.getextrema())
print("Play and demo titles, original resource boundaries OK",hex(pos))
import zlib
assert decoder(fw,False)==zlib.decompress(fw[0x481bc:0x4cdf0])
from probe_af_ae import machine, start, put, get, E, R, LR, PC, OBJ, RESULT, UC_HOOK_CODE
u=machine(fw)
u.mem_map(0x108000,4096)
src=bytes((17*i+9)%256 for i in range(192))
u.mem_write(OBJ,src)
u.mem_write(0x108b78,b"X"*392)
u.reg_write(R,OBJ)
u.emu_start(E+0x2199dc,E+0x219a10,count=2000)
import struct
assert u.reg_read(PC)==E+0x219a10
assert bytes(u.mem_read(0x108b78,392))==b"XXXX"+struct.pack("<192H",*src)+b"XXXX"
print("DM310 quantizer transfer exact, bounds OK")
def lut_run(image):
    cpu=machine(image)
    cpu.mem_map(0x108000,4096)
    table=get(cpu,E+0x20de48,'I')
    assert table==0x8136fd8
    cpu.mem_write(table,struct.pack("<256H",*(k*191 for k in range(256))))
    result=[]
    steps=[]
    cpu.hook_add(UC_HOOK_CODE,lambda cpu,pc,*args:steps.append(pc))
    for n in [0,1,2,3,4,5,7,8,19,1024]:
        steps.clear()
        buf=0x108004
        cpu.mem_write(buf-4,b"TEST"+struct.pack("<%dH"%n,*(i%256 for i in range(n)))+b"TAIL")
        cpu.reg_write(R,buf)
        cpu.reg_write(R+3,buf+2*n)
        cpu.emu_start(E+0x20daac,E+0x20dad0,count=9000)
        assert cpu.reg_read(PC)==E+0x20dad0
        result.append((cpu.mem_read(buf-4,2*n+8),[cpu.reg_read(R+j) for j in (0,2,3,12)]))
    return result,len(steps)
old,a=lut_run(base)
new,b=lut_run(fw)
assert new==old and b<a
print("Image LUT exact, guards, tails, instructions for 1024 values",a,b)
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
for value,want in [(None,2),(4,2),(0,0),(1,1),(2,2),(3,3)]:
    start(u,0x19bc8,OBJ,RESULT)
    assert get(u,RESULT,"I")==want
    put(u,OBJ+0x41c,"I",want)
    put(u,OBJ+0x84,"I",0)
    assert start(u,0x1d2c4,OBJ)==want
print("Display brightness NV fallback and saved values OK")
from probe_af_ae import SP,STACK
for value in (None,0,1,2,3,4):
    u.reg_write(SP,STACK)
    u.reg_write(R+4,OBJ)
    u.reg_write(R+5,RESULT)
    u.reg_write(R+1,STACK+0x24)
    u.emu_start(E+0x18470,E+0x184a0,count=500)
    assert u.reg_read(PC)==E+0x184a0
    assert get(u,OBJ+0x328,"I")==1 and get(u,OBJ+0x41c,"I")==2
    put(u,OBJ+0x84,"I",0)
    assert start(u,0x1d2c4,OBJ)==2
for a,field,want in [(0x1cdb4,0x328,1),(0x1d0c8,0x41c,2)]:
    put(u,OBJ+field,"I",0)
    u.reg_write(R+4,OBJ)
    u.emu_start(E+a,E+a+12,count=3)
    assert get(u,OBJ+field,"I")==want
print("Startup and init with pre-existing settings: volume Low, brightness High OK")
u.hook_add(UC_HOOK_CODE,nv,begin=E+0x1c5b4,end=E+0x1c5b4)
for mode in (0,1):
 for value in (None,0,1,2,3,4,5,6):
    start(u,0x1aae4,OBJ,mode,RESULT)
    assert get(u,RESULT,"I")== (value if value is not None and value<6 else 5)
 for addr,default in [(0x1ac64,3),(0x1aba4,0)]:
    for value in (None,0,1,2,3,4):
        start(u,addr,OBJ,mode,RESULT)
        assert get(u,RESULT,"I")== (value if value is not None and value<4 else default)
print("Image quality Custom 5 MP four stars on missing/invalid and saved values OK")
from probe_af_ae import SP,STACK,STOP
u.mem_protect(sym['roll']&~4095,4096,7)
for active in (0,1):
 put(u,sym['roll']+6,'B',active)
 for base,width in [(0x15f3b8,17),(0x1612a8,11)]:
  for i in range(-1,7):
   d=E+base+16*i
   if 0<=i<6:assert struct.unpack_from('<3H',fw,d-E)==(0x811,width,28)
   u.reg_write(SP,STACK)
   u.reg_write(LR,STOP)
   u.reg_write(R+3,d)
   u.emu_start(E+0x22e660,STOP if 0<=i<6 else E+0x22e664,count=200)
   assert u.reg_read(PC)==(STOP if 0<=i<6 else E+0x22e664)
# Direct and copied glyphs at the two virtual bitmap dispatch sites.
for active in (0,1):
 put(u,sym['roll']+6,'B',active)
 for base in (0x15f3b8,0x1612a8):
  for i in range(-1,7):
   d=base+16*i
   u.mem_write(OBJ,fw[d:d+16])
   for site in (0x273090,0x238e20,0x22e660):
    for desc in (E+d,OBJ):
     u.reg_write(SP,STACK)
     put(u,STACK,'I',0)
     u.reg_write(R+3,desc)
     u.reg_write(R+12,E+0x22e664)
     u.reg_write(LR,STOP)
     stop=(STOP if site==0x22e660 else E+site+4) if 0<=i<6 else E+0x22e664
     u.emu_start(E+site,stop,count=200)
     assert u.reg_read(PC)==stop and u.reg_read(SP)==STACK
     assert u.reg_read(R+3)==desc
put(u,STACK,'I',2)
u.reg_write(R+3,4)
u.reg_write(R+12,E+0x22e664)
u.emu_start(E+0x238e20,E+0x22e664,count=30)
assert u.reg_read(PC)==E+0x22e664
print("AF three render routes, copied descriptors, non-bitmap fallback OK")
print("AF filter 12 descriptors, adjacent graphics and HP fallback OK")
from probe_af_ae import run
put(u,OBJ+0x364,"I",5)
put(u,OBJ+0x358,"II",3,0)
u.reg_write(R+1,OBJ)
run(u,E+0x1c2630,E+0x1c275c)
assert (u.reg_read(R),u.reg_read(R+1))==(3,0)
import print129
print129.check(fw,sym)
import eye147
eye147.focus_path(fw,sym)
assert eye147.bench(fw,sym)==([4]*7,12,0)
import eye138
eye138.check(fw,sym)
import capacity137
capacity137.check(fw)
import movie132
movie132.check(fw,sym)
import pipeline129
pipeline129.check(fw,sym)
import af129
af129.check(fw,sym)
import trace129
trace129.check(fw,sym)
import burst129
burst129.check(fw,sym)
import speed129
speed129.check(fw,sym)
import triple131
triple131.check(fw,sym)
check_v129.check(fw, sym)
check_v129_ui.check(fw, sym)
fx129.check(fw, sym)
import verify_speed129
verify_speed129.test(fw,sym)
check_v9_review.check(fw, sym)
trim129.check(fw, shutter=True, nav_address=sym["nav"])
import nav129
nav129.check(fw,sym)
check_v101_cut.check(fw,analog_first=True)
from demo.boot_logo import to_uyvy
import numpy as np
from PIL import Image
with Image.open("demo/v129/fuji.png") as im:
    expected=bytes(x&(224) for i,x in enumerate(to_uyvy(np.asarray(im))))
assert check_v101_legacy.check(fw,expected)["sha256"] == digest(fw)
print(pages(fw), pages(fw, corrupt=True))
for name, data in [("FILMS.BIN", films118.pack()), ("R707-FILM-v15.5-EYE-AF-TEST.fwi", fw)]:
    path = BUILD / name
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert path.read_bytes() == data
    print(name, len(data), digest(data))

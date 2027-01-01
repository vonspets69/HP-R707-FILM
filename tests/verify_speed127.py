from build_v127 import BUILD,digest
from probe_storage_budget import IMAGES
import json,numpy as np,check_v8 as v,speed127
def test(fw,sym):
 speed127.overlap(fw,sym,True)
 u=v.boot(fw)
 y=0x1200100;n=2592*1952;cb=y+n;cr=cb+2592
 u.mem_map(y-256,0xf00000)
 desc=0x42500;cfg=0x43000
 v.words(u,cfg+4,0x44000)
 v.words(u,desc,y,cb,cr,2592+(5184<<16),5184,2592,1952)
 u.mem_write(sym['roll'],bytes([6,0,0,0,0,0,1]))
 u.mem_write(sym['opt']+4,bytes([1]))
 rng=np.random.default_rng(125)
 for chrome in (0,1):
  raw=rng.integers(0,256,(1952,2592),dtype=np.uint8)
  chroma=rng.integers(0,256,(1952,5184),dtype=np.uint8)
  u.mem_write(y-16,b"A"*16+raw.tobytes()+chroma.tobytes()+b"B"*16)
  u.mem_write(sym["film"]+9,bytes([chrome,1-chrome,0]))
  v.regs(u,r4=desc,r5=cfg)
  v.run(u,0x219170,0x219174,180000000)
  if chrome:
   a=chroma[:,:2592].astype(np.int32)-128;b=chroma[:,2592:].astype(np.int32)-128
   raw-=np.where(a*a+b*b>1600,raw>>3,0).astype(np.uint8)
  else:
   red=chroma[:,2592:]
   yy,xx=np.mgrid[-12:13,-12:13]
   z=np.maximum(0,144-xx*xx-yy*yy)
   for j,i in np.argwhere(raw[16:1936:8,16:2576:8]>236)*8+16:
    if min(raw[j,i-8],raw[j,i+8],raw[j-8,i],raw[j+8,i])>236:continue
    ix=np.s_[j-12:j+13,i-12:i+13]
    red[ix]+=np.where(raw[ix]<220,((255-red[ix])*z)>>11,0).astype(np.uint8)
  assert u.mem_read(y-16,3*n+32)==b"A"*16+raw.tobytes()+chroma.tobytes()+b"B"*16
  print("Full planar output and guard bytes OK", "Chrome" if chrome else "Halation")
if __name__=="__main__":
 fw=next(BUILD.glob("*.fwi")).read_bytes()
 IMAGES[digest(fw)]="12.7"
 test(fw,json.loads((BUILD/"symbols.json").read_text()))

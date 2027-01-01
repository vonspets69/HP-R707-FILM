"""Dry run only. FWI offsets are pinned to the v13.2 release."""
from probe_af_ae import *
from pathlib import Path
fw=Path("build/film-v13-2-counter/R707-FILM-v13.2-SPEED-TEST.fwi").read_bytes()
sha="a9a8cef2ca077c043299f63d7cdcad444141c6d3f462b2566309ff4c0ea5d106"
assert hashlib.sha256(fw).hexdigest()==sha
IMAGES[sha]="13.2"
for af in (0,1):
 for ae in (0,1):
  u=machine(fw)
  base,focus,expo,conf,desc,dev,vt=range(0x10000,0x17000,4096)
  put(u,base+4,'II',expo,focus)
  put(u,base+24,'I',dev);put(u,dev+4,'I',vt)
  put(u,conf,'I',desc);put(u,desc+16,'II',0x28000,0x20000)
  put(u,focus+8,'B',af);put(u,expo+37,'B',ae)
  seen=[]
  def hook(cpu,pc,*_):
   off=pc-E
   if off in (0x2cb778,0x2d1dcc):
    if off==0x2d1dcc:seen.append('AE')
    cpu.reg_write(PC,STOP)
   if off in (0x2cb3c4,0x2cb460,0x2d709c,0x2e91f4):
    if off==0x2e91f4:
     assert [cpu.reg_read(R+j) for j in range(4)]==[focus,0x20000,0x8000,0]
     seen.append('AF')
    cpu.reg_write(R,0)
    cpu.reg_write(PC,cpu.reg_read(LR) if off in (0x2e91f4,0x2d709c) else pc+4)
  u.hook_add(UC_HOOK_CODE,hook)
  u.reg_write(SP,STACK)
  for n,a in enumerate((base,conf,0x20000),4):u.reg_write(R+n,a)
  run(u,E+0x2cb388,STOP)
  assert seen==['AF']*af+['AE']*ae,seen
  print(af,ae,seen)

# Exercise the real producer with OS and device calls stubbed.
u=machine(fw)
base,focus,expo,conf=0x10000,0x11000,0x12000,0x15000
put(u,base+4,'II',expo,focus)
put(u,base+0x7c,'I',1)
put(u,base+0x94,'I',6)
put(u,focus+0x10c,'II',2,3)
put(u,expo+0x14b0,'II',4,5)
ops=[]
def os_mock(cpu,pc,*_):
 off=pc-E
 if off in (0x41a8,0x423c,0x47e0,0x2ccc60):
  a,b=cpu.reg_read(R),cpu.reg_read(R+1)
  if off==0x47e0:ops.append((a,get(cpu,b,'I'),get(cpu,b+8,'I')))
  elif off!=0x2ccc60:ops.append(a)
  cpu.reg_write(R,0);cpu.reg_write(PC,cpu.reg_read(LR))
u.hook_add(UC_HOOK_CODE,os_mock)
start(u,0x2cac3c,base,conf)
assert ops==[1,2,3,4,5,(6,4,conf)],ops
ops.clear()
start(u,0x2cacc0,base)
assert ops==[2,4,(6,5,0)],ops
print("Message 4 touches both AF and AE synchronization before dispatch. Message 5 signals both.")
for msg,old,target in [(4,1,0x2cb23c),(4,2,0x2ca414),(5,2,0x2ca76c),(5,1,0x2ca414)]:
 u=machine(fw)
 put(u,base+0x53,'B',old)
 put(u,conf,'III',msg,0,0x19000)
 put(u,base+0x1c,'I',0x1b000);put(u,0x1b050,'I',0x1c000)
 u.reg_write(R+4,base);u.reg_write(R+5,conf);u.reg_write(SP,STACK)
 def gate(cpu,pc,*_):
  if pc-E in (0x2ca620,0x2ca640,0x2ca65c):
   cpu.reg_write(R,0);cpu.reg_write(PC,pc+4)
 u.hook_add(UC_HOOK_CODE,gate)
 run(u,E+0x2ca470,E+target)
 if target==0x2cb23c:assert u.reg_read(R+1)==0x19000
 print(msg,old,hex(target))

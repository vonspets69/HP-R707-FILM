"""Run HP's ARM focus parameter setup only. No DSP, motor or camera I/O."""
from probe_af_ae import *
fw=Path('build/film-v13-4-speed/R707-FILM-v13.4-SPEED-TEST.fwi').read_bytes()
sha='770e01c86fffbf903d13a714494b9e0d799b4e9782ae281949f450b12d066967'
assert hashlib.sha256(fw).hexdigest()==sha
IMAGES[sha]='13.4'
u=machine(fw)
u.mem_map(0x108000,4096)
def hook(cpu,pc,*args):
 if pc==E+0x2ee210:cpu.reg_write(PC,STOP)
 if pc-E in (0x2b08f4,0x2b07b0,0x2b0990):
  cpu.reg_write(R,0)
  cpu.reg_write(PC,cpu.reg_read(LR))
u.hook_add(UC_HOOK_CODE,hook)
for mode in (0,1):
 for x,y,w,h in [(0,0,320,240),(136,96,48,48),(202,90,16,16)]:
  put(u,OBJ+0x24,'I',mode)
  start(u,0x2edf98,OBJ,0,640,0,x,y,w,h,4)
  header=struct.unpack('<6H',u.mem_read(0x108010,12))
  assert header==(16,640,x,y,w,h)
  cols,rows=struct.unpack('<2H',u.mem_read(0x1082bc,4))
  assert (cols,rows)==(3,2 if mode else 3)
  for addr,idx in [(0x10801c,2),(0x1080e4,cols*(rows-1))]:
   coeff=struct.unpack('<100h',u.mem_read(addr,200))
   assert [(k,v) for k,v in enumerate(coeff) if v]==[(0,1),(idx,-1)]
  print(header,cols,rows,'horizontal and vertical difference OK')

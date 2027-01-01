"""Run a synthetic sequence on standalone ARM9 code, never on a camera."""
from build_v129 import BUILD
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0 as R,UC_ARM_REG_SP as SP,UC_ARM_REG_LR as LR,UC_ARM_REG_PC as PC
import numpy as np,subprocess,os,struct
BUILD.mkdir(exist_ok=True,parents=True)
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str((BUILD/'zg').resolve()),ZIG_LOCAL_CACHE_DIR=str((BUILD/'zl').resolve()),TMP=str(BUILD.resolve()),TEMP=str(BUILD.resolve()))
obj=BUILD/'joint134.o'
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c','tests/joint134.c','-o',str(obj)],env=env,check=True)
elfpath=BUILD/'joint134.elf'
subprocess.run(['zig','ld.lld','-Ttext=0x10000','-e','joint134',str(obj),'-o',str(elfpath)],env=env,check=True)
with elfpath.open('rb') as f:
 elf=ELFFile(f)
 code=elf.get_section_by_name('.text').data()
 entry=elf.header['e_entry']
u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
u.mem_map(0x10000,0x10000);u.mem_map(0x30000,0x26000)
u.mem_write(0x10000,code)
j,i=np.mgrid[:240,:320]
def reset():
 global t
 t=0;u.mem_write(0x12000,bytes(512))
def step(x=140,contrast=100,mode=1,result=0,center=False,dt=48,hide=0,tilt=0,spacing=60):
 global t
 t+=dt
 a=np.full((240,320),135,dtype='int32')
 if center:a+=((i//3+j//3)%2*2-1)*contrast//2
 elif x:
  for cx in (x,x+spacing):
   if cx==hide:continue
   cy=90 if cx==x else 90+tilt
   a[(i-cx)**2+4*(j-cy)**2<63]+=80*contrast//100
   a[(i-cx)**2+(j-cy)**2<13]=135-81*contrast//100
   a[cy-1,cx+1]=230
 packed=np.full((240,320,2),128,dtype='uint8')
 packed[:,:,1]=a
 u.mem_write(0x30000,packed.tobytes())
 for k,v in enumerate([0x12000,0x30000,t,mode]):u.reg_write(R+k,v)
 u.mem_write(0x1e000,struct.pack('<I',result))
 u.reg_write(SP,0x1e000);u.reg_write(LR,0x18000)
 u.emu_start(entry,0x18000,count=12000000)
 assert u.reg_read(PC)==0x18000
 return {0:0,1:1,0xffffffff:-1}[u.reg_read(R)]
def state():return struct.unpack('<17I',u.mem_read(0x12000,68))
for reason in ['shutter','loss','success']:
 reset()
 for x in range(130,141,2):
  assert step(x)==0
  if x==130:assert not state()[2]
  else:assert state()[0:3]==(x,90,1),state()
 seq=[step(140,55) for _ in range(4)]
 assert seq==[0,0,0,1],(seq,state())
 if reason=='success':
  assert step(result=1)==0
  assert not any(step() for _ in range(3))
  assert state()[13:16]==(0,0,0)
 else:
  assert (step(mode=0) if reason=='shutter' else step(0))==-1
  assert not state()[2]
  assert not any(step(0) for _ in range(5))
  assert not step(140) and not state()[2]
  assert not step(140) and state()[2]==1
 print(reason,'OK')
reset()
assert not any(step(center=True) for _ in range(5))
assert not state()[2]
assert [step(center=True,contrast=50) for _ in range(4)]==[0,0,0,1]
print('Center fallback OK. Linked ARM bytes',len(code))

reset()
assert step(130)==0 and step(170)==0 and not state()[2]
assert not step(0) and not state()[2]
assert not any(step(130) for _ in range(6))
assert state()[2]
assert not any(step(x,55) for x in range(135,166,5))
assert state()[2] and state()[0]==165
assert [step(165,55) for _ in range(4)]==[0,0,0,1]
print("Transient pair, subject switch, fast motion and reacquisition OK")

reset()
assert step(130)==0 and step(130,dt=0)==0 and not state()[2]
assert step(130)==0 and state()[2]
before=state()
assert step(0,dt=0)==0 and state()==before
assert step(mode=0,dt=0)==0 and not state()[2]
print('Repeated samples ignored, immediate priority override OK')

reset()
assert not any(step(130) for _ in range(6))
for x in [135,144,153,162,171,166]:
 assert not step(x,55)
 assert state()[0:3]==(x,90,1),state()
assert step(166,dt=145)==0 and not state()[2]
assert not step(166) and not state()[2]
assert not step(166) and state()[2]
print('Predictive 9 px steps, reversal, stale frame and fresh pair reacquisition OK')

reset()
assert not any(step(140) for _ in range(6))
assert not step(0) and state()[3]==0
assert not step(142) and state()[:3]==(142,90,1)
for _ in range(2):
 assert not step(142,hide=142) and state()[0]==142
assert not step(142,hide=142) and state()[:3]==(202,90,1)
assert not state()[5] and not state()[14]
assert not any(step(142) for _ in range(4))
assert state()[0]==202
assert not step(0) and not step(0) and not state()[2]
reset()
assert not any(step(100) for _ in range(5))
assert state()[0]==160
assert not any(step(100,hide=160) for _ in range(3))
assert state()[:3]==(100,90,1)
print('Blink, confirmed switch both directions, no oscillation and total loss OK')
# One alternate-eye hit must never steal a returning primary.
reset()
assert not any(step(140) for _ in range(6))
assert not step(140,hide=140) and not step(140,hide=140)
assert not step(141) and state()[:3]==(141,90,1)
assert not step(141,hide=141)
assert not step(mode=0,dt=0) and not state()[2]
print('Primary returns before handoff and shutter overrides blink OK')

for slope in (-8,8):
 reset()
 assert not any(step(140,tilt=slope) for _ in range(6))
 assert state()[:3]==(140,90,1),state()
 assert not any(step(140,hide=140,tilt=slope) for _ in range(3))
 assert state()[:3]==(200,90+slope,1),state()
print('Tilted eye handoff OK')

# Follow a moving subject that turns and changes distance after acquisition.
for direction in (-1,1):
 reset()
 assert not any(step(140) for _ in range(3))
 for k in range(1,6):
  x=140+3*k
  assert not step(x,tilt=direction*2*k,spacing=60+2*k)
  assert state()[:3]==(x,90,1),state()
 for n in range(3):
  assert not step(x,hide=x,tilt=direction*10,spacing=70)
  target=(x,90,1) if n<2 else (x+70,90+direction*10,1)
  assert state()[:3]==target,(n,state(),target)
print('Moving subject with changing scale and tilt, confirmed handoff OK')

for direction in (-1,1):
 reset()
 for i0 in range(4):
  assert not step(140+direction*6*i0)
 assert state()[2]
 last=state()[:3]
 assert not step(0) and state()[:3]==last and not state()[3]
 x=140+direction*30
 assert not step(x) and state()[:3]==(x,90,1),state()
print('One missed moving frame recovered in both directions OK')

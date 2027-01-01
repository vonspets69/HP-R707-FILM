"""Run a synthetic sequence on standalone ARM9 code, never on a camera."""
from build_v129 import BUILD
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0 as R,UC_ARM_REG_SP as SP,UC_ARM_REG_LR as LR,UC_ARM_REG_PC as PC
import numpy as np,subprocess,os,struct
BUILD.mkdir(exist_ok=True,parents=True)
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str((BUILD/'zg').resolve()),ZIG_LOCAL_CACHE_DIR=str((BUILD/'zl').resolve()),TMP=str(BUILD.resolve()),TEMP=str(BUILD.resolve()))
obj=BUILD/'pre133.o'
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c','tests/pre133.c','-o',str(obj)],env=env,check=True)
with obj.open('rb') as f:
 elf=ELFFile(f)
 code=elf.get_section_by_name('.text').data()
 entry=elf.get_section_by_name('.symtab').get_symbol_by_name('pre133')[0]['st_value']
 assert not elf.get_section_by_name('.rel.text')
u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
u.mem_map(0x10000,0x10000);u.mem_map(0x30000,0x26000)
u.mem_write(0x10000,code)
j,i=np.mgrid[:240,:320]
pat=((j//3+i//3)%2)*2-1
def reset():
 global t
 t=0;u.mem_write(0x12000,bytes(256))
def step(contrast=60,light=0,mode=1,result=0,dt=48):
 global t
 t=(t+dt)&0xffffffff
 data=np.full((240,320,2),128,dtype='uint8')
 data[:,:,1]=128+light+pat*contrast
 u.mem_write(0x30000,data.tobytes())
 for k,v in enumerate([0x12000,0x30000,t,mode]):u.reg_write(R+k,v)
 u.mem_write(0x1e000,struct.pack('<I',result))
 u.reg_write(SP,0x1e000);u.reg_write(LR,0x18000)
 u.emu_start(0x10000+entry,0x18000,count=300000)
 assert u.reg_read(PC)==0x18000
 return {0:0,1:1,0xffffffff:-1}[u.reg_read(R)]
def state():return struct.unpack('<13I',u.mem_read(0x12000,52))
def start():
 reset()
 assert not any(step() for _ in range(6))
 assert [step(25) for _ in range(4)]==[0,0,0,1]
start()
assert step(mode=0)==-1 and not any(step(25,mode=0) for _ in range(10))
start()
assert step(result=1)==0
assert not any(step(55) for _ in range(3)) and state()[9]==0 and not state()[11]
assert not any(step(25) for _ in range(5))
assert step(25)==1
assert step(25,result=1)==0
assert not any(step(25) for _ in range(3)) and state()[9]==1
assert not any(step(25) for _ in range(5))
assert step(25)==1
assert step(result=2)==0 and state()[9]==2
assert not any(step(25) for _ in range(30))
start()
assert step(dt=720)==-1
reset()
assert not any(step(v) for v in [60]*5+[20]+[60]*5)
assert not any(step(20,light=(-1)**k*20) for k in range(20))
reset()
assert not any(step(0) for _ in range(30))
reset()
t=0xffffff00
assert not any(step() for _ in range(6))
assert [step(25) for _ in range(4)]==[0,0,0,1]
print(len(code),'bytes ARM. Median, motion, settle, cooldown, verified gain, failure cap, timeout, priority, flat field and clock wrap OK')

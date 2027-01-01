"""Compile standalone ARM9 code and test without flashing or reading photos."""
import os,struct,subprocess
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0 as R,UC_ARM_REG_SP as SP,UC_ARM_REG_LR as LR,UC_ARM_REG_PC as PC
from elftools.elf.elffile import ELFFile
from build_v129 import BUILD
import numpy as np
from eye130 import patch,track

BUILD.mkdir(exist_ok=True,parents=True)
obj=BUILD/'eye131.o'
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str((BUILD/'zg').resolve()),ZIG_LOCAL_CACHE_DIR=str((BUILD/'zl').resolve()),TMP=str(BUILD.resolve()),TEMP=str(BUILD.resolve()))
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c','tests/eye131.c','-o',str(obj)],env=env,check=True)
with obj.open('rb') as f:
 elf=ELFFile(f)
 assert not elf.get_section_by_name('.rel.text')
 code=elf.get_section_by_name('.text').data()
 offset=elf.get_section_by_name('.symtab').get_symbol_by_name('eye131')[0]['st_value']
u=Uc(UC_ARCH_ARM,UC_MODE_ARM)
u.mem_map(0x10000,0x10000);u.mem_map(0x30000,0x26000)
u.mem_write(0x10000,code)
def frame(x,y):
 j,i=np.mgrid[:240,:320]
 a=np.full((240,320),135,dtype='uint8')
 a[(i-x)**2+4*(j-y)**2<63]=215
 a[(i-x)**2+(j-y)**2<13]=54
 a[y-1,x+1]=230
 return a
seed=patch(frame(160,120),160,120)
def run(a,pos,ref=seed):
 data=np.full((240,320,2),128,dtype='uint8')
 data[:,:,1]=a
 u.mem_write(0x30000,data.tobytes())
 u.mem_write(0x12000,ref.astype('uint8').tobytes())
 u.mem_write(0x13000,struct.pack('<iii',*pos,-1))
 for i,x in enumerate((0x30000,0x12000,0x13000,0x13008)):u.reg_write(R+i,x)
 u.reg_write(SP,0x1f000);u.reg_write(LR,0x18000)
 u.emu_start(0x10000+offset,0x18000,count=3000000)
 assert u.reg_read(PC)==0x18000
 x,y,g=struct.unpack('<iii',u.mem_read(0x13000,12))
 if not u.reg_read(R):
  assert (x,y)==pos and g==0
  return None
 return (x,y),g
pos=(160,120)
for k in range(1,21):
 target=(160+k*4,120-k*2)
 a=frame(*target)+k
 result=run(a,pos)
 assert result==track(a,seed,pos) and result[0]==target
 pos=target
assert run(frame(10,10),(8,8))[0]==(10,10)
assert run(frame(310,230),(312,232))[0]==(310,230)
assert run(frame(100,50),pos) is None
assert run(frame(*pos),pos,np.zeros_like(seed)) is None
assert run(np.zeros_like(a),pos) is None
print('ARM9',len(code),'bytes, 20 shifted frames, focus score, edges, low contrast and lost target OK')

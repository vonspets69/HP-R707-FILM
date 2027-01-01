"""Compare v13.3 and current tracker on identical synthetic inputs."""
import eye131 as eye
from unicorn import UC_HOOK_BLOCK
from elftools.elf.elffile import ELFFile
import numpy as np
import subprocess

base=eye.BUILD/'eye-baseline.c'
base.write_bytes(subprocess.check_output(['git','show','526efda:tests/eye131.c']))
obj=base.with_suffix('.o')
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c',str(base),'-o',str(obj)],env=eye.env,check=True)
with obj.open('rb') as f:
 elf=ELFFile(f)
 old=elf.get_section_by_name('.text').data()
 offset=elf.get_section_by_name('.symtab').get_symbol_by_name('eye131')[0]['st_value']
rng=np.random.default_rng(133)
cases=[]
for x,y in [(160,120),(8,8),(312,232),(8,232),(312,8),(14,120),(306,120)]:
 for dx in [-6,-3,0,3,6]:
  a=eye.frame(x+dx,y)
  cases.append((np.clip(a.astype(int)+rng.integers(-5,6,a.shape),0,255).astype('uint8'),(x,y)))
for k in range(10):
 cases.append((rng.integers(0,256,(240,320),dtype='uint8'),(160,120)))
def bench(code,entry):
 eye.u.mem_write(0x10000,code)
 eye.u.ctl_flush_tb()
 eye.offset=entry
 total=[0]
 def block(cpu,pc,size,user):
  total[0]+=size//4
 hook=eye.u.hook_add(UC_HOOK_BLOCK,block)
 out=[eye.run(*case) for case in cases]
 eye.u.hook_del(hook)
 return out,total[0]
cur,n=bench(eye.code,eye.offset)
prev,m=bench(old,offset)
assert cur==prev
print(len(cur),'identical results,',sum(x is not None for x in cur),'matches. ARM instructions',m,n,round(100*(1-n/m),1),'percent fewer')

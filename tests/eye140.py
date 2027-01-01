'Verify a RAM-only Eye AF candidate in separate emulated RAM.'
from build_v129 import BUILD,digest
from probe_af_ae import *
from elftools.elf.elffile import ELFFile
import os,subprocess
import numpy as np
fw=next(BUILD.glob('*.fwi')).read_bytes()
sha='33a8068727725433548859e8fc2f3a702534dd1a14e7308cf4b84f2b1585007f'
assert digest(fw)==sha
IMAGES[sha]='15.1'
base=0x2000000
end=base+8192
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str((BUILD/'zg').resolve()),ZIG_LOCAL_CACHE_DIR=str((BUILD/'zl').resolve()))
obj=BUILD/'eye140.o'
elf=BUILD/'eye140.elf'
subprocess.run(['zig','cc','-target','arm-freestanding-eabi','-mcpu=arm9tdmi','-marm','-Oz','-ffreestanding','-fno-stack-protector','-c','tests/eye140.c','-o',str(obj)],env=env,check=True)
subprocess.run(['zig','ld.lld','-Ttext='+hex(base),'-e','eye140',str(obj),'-o',str(elf)],env=env,check=True)
with elf.open('rb') as h:
 e=ELFFile(h)
 bridge=e.get_section_by_name(".symtab").get_symbol_by_name("eye145")[0]["st_value"]
 alt=e.get_section_by_name(".symtab").get_symbol_by_name("alternation145")[0]["st_value"]
 lane=e.get_section_by_name('.symtab').get_symbol_by_name('lane143')[0]['st_value']
 entry=e.header['e_entry']
 code=e.get_section_by_name('.text').data()
 assert all(not sec['sh_flags']&2 or sec.name in ('.text','.ARM.exidx') for sec in e.iter_sections())
state=(base+len(code)+31)&~31
assert state+544<=end
u=machine(fw)
u.mem_map(base,end-base)
assert not any(u.mem_read(base,end-base))
u.mem_write(base,code)
u.mem_protect(state&~4095,4096,7)
u.mem_map(0x40000,0x26000)
u.mem_map(0x108000,4096)
def hp(cpu,pc,*args):
 if pc==E+0x2ee210:cpu.reg_write(PC,STOP)
 else:
  cpu.reg_write(R,0);cpu.reg_write(PC,cpu.reg_read(LR))
for a in [0x2ee210,0x2b08f4,0x2b07b0,0x2b0990]:
 u.hook_add(UC_HOOK_CODE,hp,begin=E+a,end=E+a)
j,i=np.mgrid[:240,:320]
def frame(n,x=140,hide=False,old=(0,0,320,240),payload=0x40000,slotword=None,raw=None,**changes):
 a=np.full((240,320,2),128,dtype='uint8')
 y=a[:,:,int(changes.get("fmt")!=0x56595559)];y[:]=135
 for cx in (x,x+60):
  if hide and cx==x:continue
  y[(i-cx)**2+4*(j-90)**2<63]=215
  y[(i-cx)**2+(j-90)**2<13]=54
  y[89,cx+1]=230
 if raw is not None:assert len(raw)==153600
 u.mem_write(payload,a.tobytes() if raw is None else raw)
 args=dict(ptr=payload,size=153600,width=320,height=240,pitch=640,fmt=0x59565955,stamp=n*48,now=n*48,id=n,idle=1,flags=256,kind=1,offset=0)
 args.update(changes)
 put(u,RESULT,'13I',*args.values())
 put(u,LENS,'4I',*old)
 u.reg_write(SP,STACK);u.reg_write(LR,STOP)
 for k,v in enumerate([state,RESULT,LENS]):u.reg_write(R+k,v)
 if slotword is not None:u.reg_write(R+3,slotword)
 u.emu_start(entry if slotword is None else bridge,STOP,count=12000000)
 assert u.reg_read(PC)==STOP
 rect=struct.unpack('<4I',u.mem_read(LENS,16))
 if not u.reg_read(R):
  assert rect==old
  return None
 put(u,OBJ+0x24,'I',1)
 start(u,0x2edf98,OBJ,0,640,0,*rect,4)
 assert struct.unpack('<6H',u.mem_read(0x108010,12))==(16,640,*rect)
 return rect
assert frame(1)==None and frame(2)==(128,78,24,24)
assert not frame(3,id=2)
assert frame(4,144)==(132,78,24,24)
assert not frame(5,144,True) and not frame(6,144,True)
assert frame(7,144,True)==(192,78,24,24)
assert not frame(8,idle=0)
assert not frame(9) and frame(10)
assert not frame(14) and frame(15)
for bad in [dict(pitch=320),dict(size=153599),dict(fmt=0),dict(width=640),dict(height=480),dict(now=10000),dict(idle=0),dict(flags=0),dict(kind=2),dict(offset=4),dict(size=153693)]:
 assert not frame(16,ptr=0xdead0000,**bad)
assert not frame(17,ptr=0xdead0001)
assert not frame(17,ptr=0xffff0000)
assert not frame(18,ptr=0)
assert not frame(19,stamp=0xffffffe0,now=0xffffffe1)
assert frame(20,stamp=16,now=17)
print('ARM bytes',len(code),'reserved state 544, spare',end-state-544,'ROI, handoff, invalid frames, clock wrap and HP focus header OK')

for n,rect in enumerate([(4,6,128,100),(0,0,0,0),(0,0,321,240),(0xffffffff,0,320,240),(130,78,24,24)],21):
 assert not frame(n,old=rect)
assert frame(26,old=(128,78,24,24))==(128,78,24,24)
assert frame(27,old=(104,64,80,80))==(128,78,24,24)
print("HP crop containment and unchanged fallback OK")

# v13.9 camera journals 373/374. Only setup site A was observed.
# Header fields are not proof of the pixel format or byte count.
put(u,OBJ+0x24,'I',1)
start(u,0x2edf98,OBJ,0,688,0,0,0,688,22,4)
head=struct.unpack('<6H',u.mem_read(0x108010,12))
assert head==(16,688,0,0,688,22)
# Locked tracker, intentionally unreadable address. Reject before pixel access.
assert not frame(28,old=head[2:],ptr=0xdead0000,width=688,height=22,pitch=688)
assert not frame(29) and frame(30)
print('Measured 688 x 22 setup preserved; independent full frame reacquisition OK')

# A change of byte order invalidates the previous eye and reference patch.
assert not frame(31,fmt=0x56595559)
assert frame(32,fmt=0x56595559)==(128,78,24,24)
assert frame(33,144,fmt=0x56595559)==(132,78,24,24)
assert not frame(34)
assert frame(35)==(128,78,24,24)
print('UYVY/YUYV change, reacquisition and motion OK')

def vote(seq,slot,even,odd):
 return start(u,lane-E,0x1a000,seq,slot,0x80008000|even|(odd<<16))
# v14.3 camera journals 410 and 411. No reliable format from these two.
assert not vote(1519,2,1025,567)
assert not vote(1544,0,915,859)
for n in range(1545,1551):assert not vote(n,1,1025,567)
assert not vote(1550,0,1025,567)
for n in range(1600,1605):assert not vote(n,n%3,8000,100)
assert vote(1605,0,8000,100)==0x56595559
assert not vote(1606,1,859,915)
for n in range(1607,1612):assert not vote(n,n%3,100,8000)
assert vote(1612,1,100,8000)==0x59565955
assert not vote(1613,3,100,8000)
assert not vote(1614,0,0,0)
print('LV43 inconclusive real samples, repeated slots, reversal and both synthetic orders OK')

assert not vote(2034,0,202,252) and not vote(2096,2,519,698)
def check_order(data):
 assert len(data)==153600
 u.mem_write(0x40000,data)
 u.mem_write(0x1a000,bytes(20))
 for n in range(1,7):
  fmt=start(u,alt-E,0x1a000,n,n%3,0x40000)
  if n<6:assert not fmt
 return fmt
for pattern,expected in [(bytes([90,120,165,120]),0x59565955),
                          (bytes([120,90,120,165]),0x56595559),
                          (bytes([128]*4),0),(bytes([20,20,190,190]),0)]:
 assert check_order(pattern*38400)==expected
print('LV44 ambiguous frames, alternating chroma and rejection tests OK')

# v14.5 records 432/433 are the same presentation 3859. Chroma-only UYVY.
assert not frame(3859,slotword=0x801)
assert not frame(3859,slotword=0x801)
assert frame(3860,slotword=0x802)==(128,78,24,24)
for k,word in enumerate((0x900,0,0x803,0xc00,0x1800),3861):
 assert not frame(k,slotword=word,ptr=0xdead0000)
assert not frame(3866,slotword=0x800)
assert frame(3867,slotword=0xa01)==(128,78,24,24)
assert not frame(3868,slotword=0x402,fmt=0x56595559)
assert frame(3869,slotword=0x400,fmt=0x56595559)==(128,78,24,24)
assert not frame(3870,idle=0)  # End simulated session before independent Live View tests.
print("LV45 byte order to tracker, duplicate and conflict rejection OK")

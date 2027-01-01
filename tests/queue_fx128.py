from speed128 import *
from build_v128 import digest
from probe_storage_budget import IMAGES
import json,check_v8 as v
from read_log128 import records
def image(folder,version):
 with (folder/'v9.elf').open('rb') as h:
  sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
 fw=next(folder.glob('*.fwi')).read_bytes()
 IMAGES[digest(fw)]=version
 return fw,sym
def planes(fw,sym):
 u=v.boot(fw)
 y=0x1200100;n=2592*1952;cb=y+n;cr=cb+2592;u.mem_map(y-256,0xf00000);desc=0x42500;cfg=0x43000;v.words(u,cfg+4,0x44000);v.words(u,desc,y,cb,cr,2592+(5184<<16),5184,2592,1952)
 u.mem_write(sym['roll']+6,bytes([1]));u.mem_write(sym['opt']+4,bytes(1));u.mem_write(sym['film']+9,bytes([1,1,7]))
 for a in [0x954,0x980]:v.words(u,0x44000+a,0)
 def test(flags):
  u.mem_write(E+v.STATE,bytes([8,0,0,flags]))
  v.words(u,v.STACK+0xc0,2592,1952);v.regs(u,r5=cfg);v.run(u,0x218ec0,0x218ed8 if flags&15 else 0x219214,500)
  u.mem_write(y,b'\x80'*(2*n));v.regs(u,r4=desc,r5=cfg);v.run(u,0x219170,0x219174,110000000)
  full=u.mem_read(y,n);assert u.mem_read(cb,n)==b'\x80'*n
  u.mem_write(y,b'\x80'*153600);v.words(u,v.STACK+0x18,y,320,240);v.regs(u,r4=cfg,r5=cfg);v.run(u,0x21ef60,0x21ef64,3000000)
  small=u.mem_read(y,153600);print(flags,n-full.count(128),153600-small.count(128));return full,small
 return test
old=planes(*image(Path("build/film-v12-6-speed"),"12.6"))
fw,sym=image(BUILD,"12.8")
new=planes(fw,sym)
for k in (0,1,2,4,5):
 a,b=old(k)
 x,z=new(k)
 assert a==x and z==bytes([128])*153600
print('Full luma identical on gray, preview bypass OK')
c=Camera(fw,sym,{})
c.fire(OFF)
assert c.invoke('roll_load',6,1)
c.start_capture()
c.fire(0x40002040)
assert c.fire(model.PRESS)==0
c.invoke(0x198090,model.GEN,E+0x1C3674)
c.fire(model.RELEASE)
assert c.fire(0x46393139)==model.PRESS
assert c.fire(model.STILL)==model.STILL
assert get(c.u,sym['count'],'I')==2
print('Early tap before registration promoted OK')
c=Camera(fw,sym,{})
c.fire(OFF)
assert c.invoke('roll_load',6,1)
c.start_capture()
timer=0x8348db8
c.u.mem_protect(timer&~4095,4096,3)
for t,k in [(100,0),(113,1),(190,0),(197,2)]:
 put(c.u,timer,'I',t)
 c.invoke('preview127',k)
c.jpeg();c.fire(0x4000c000,TOKEN)
row=records(c.card[rb'B:\R128LOG.BIN'])[0]
assert row['preview_callback_ms']==round(13000/row["ticks_per_sec"],3) and row['optional_980_ms']==round(7000/row["ticks_per_sec"],3)
print('Two preview timers decoded OK')
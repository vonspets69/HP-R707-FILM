from pathlib import Path
import struct,sys
sys.path.insert(0,'tests')
from elftools.elf.elffile import ELFFile
from check_v129 import Camera,OFF,TOKEN,model,get,put,E,PC,LR,R,UC_HOOK_CODE
from build_v129 import BUILD
def overlap(fw,sym,early=False,third=None,probe=None,verify=None):
 from films118 import pack
 import inspect,textwrap
 # Exercise the original JPEG writer, interrupting the Python test harness
 # between SOI and BODY. Each injected key is dispatched by the linked ARM code.
 def make():
  c=Camera(fw,sym,{rb"B:\FILMS.BIN":pack()})
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  c.start_capture()
  c.clock+=12
  c.fire(0x40002040)
  def part(cpu,pc,*args):
   c.clock+=23
   cpu.reg_write(R,0)
   cpu.reg_write(PC,cpu.reg_read(LR))
  c.u.hook_add(UC_HOOK_CODE,part,None,E+0x21926c,E+0x21926c)
  return c
 def interleave(self):
  if not early: assert self.invoke(0x218840,1,2,3,4)==0
  assert not self.invoke("busy129")
  self.clock+=17
  assert self.fire(model.PRESS)==model.PRESS
  assert self.fire(model.SKIP)==model.SKIP
  assert self.fire(model.STILL)==model.STILL
  assert get(self.u,sym["count"],"I")==2
  assert self.invoke("busy129")
  assert self.fire(model.STILL)==0
  self.fire(model.RELEASE)
  self.clock+=50
  self.fire(0x40002040)
  self.invoke(0x198090,model.GEN+0x4000,E+0x1C3674)
  self.clock+=35
  if third:
   assert self.fire(model.PRESS)==0
   self.fire(model.RELEASE)
   if third=='expired':self.clock+=481
   if third=='menu':self.fire(0x10000060)
 ctx=dict(vars(model),interleave=interleave)
 code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
 anchor="assert self.invoke(0x2189C4" if early else "u.mem_write(BLOCK, BODY)"
 exec(code.replace(anchor,"interleave(self)\n    "+anchor),ctx)
 c=make()
 ctx["jpeg"](c)
 if probe:probe(c)
 c.fire(0x4000c000,TOKEN)
 assert c.state()[2:]==(1,1,2),c.state()
 rec=max((c.card[path][-512:] for path in model.SLOTS),key=lambda p:struct.unpack_from('<I',p,4)[0])
 assert struct.unpack_from('<I',rec,248)[0]==1
 assert struct.unpack_from('<I',rec,268)[0]==(0 if early else 23)
 assert struct.unpack_from('<I',rec,244)[0]<struct.unpack_from('<I',rec,100)[0]
 if third:
  replay=0x46393139
  assert sum(e[0]==replay for e in c.queued)==int(third not in ('expired','menu'))
  if third=='late':c.clock+=481
  if third!='ok':
   assert c.fire(replay)==0
   return
  assert c.fire(replay)==model.PRESS
  assert c.fire(model.RELEASE)==model.RELEASE
  assert c.fire(model.SKIP)==model.SKIP
  assert c.fire(model.STILL)==model.STILL
  assert c.fire(replay)==0
  c.fire(0x40002040)
  c.invoke(0x198090,model.GEN+0x8000,E+0x1C3674)
 # Independent generator and FileManager handle for shot two.
 ctx.update(GEN=model.GEN+0x4000,TOKEN=model.TOKEN+0x100)
 code=code.replace("self.invoke(0x198090, GEN, E + 0x1C3674)","pass").replace("u.mem_write(GEN, bytes(0x10000))","pass")
 exec(code,ctx)
 ctx["jpeg"](c)
 c.fire(0x4000c000,TOKEN+0x100)
 if third:
  assert c.state()[2:]==(2,1,2),c.state()
  ctx.update(GEN=model.GEN+0x8000,TOKEN=model.TOKEN+0x200)
  ctx["jpeg"](c)
  c.fire(0x4000c000,TOKEN+0x200)
  assert c.state()[2:]==(3,1,1),c.state()
  if verify:verify(c)
  c.reboot();c.fire(OFF)
  assert c.state()[2:]==(3,1,1)
  return
 assert c.state()[2:]==(2,1,1),c.state()
 c.reboot();c.fire(OFF)
 assert c.state()[2:]==(2,1,1)
 c=make()
 old=bytes(c.u.mem_read(sym['film'],48))
 c.invoke('stage_recipe',1)
 assert bytes(c.u.mem_read(sym['film'],48))==old
 assert bytes(c.u.mem_read(c.invoke('menu_film'),48))==pack()[:48]
 assert c.fire(model.PRESS)==0
 c.jpeg();c.fire(0x4000c000,TOKEN)
 assert bytes(c.u.mem_read(sym['film'],48))==pack()[:48]
 c.reboot();c.fire(OFF)
 assert bytes(c.u.mem_read(sym['film'],48))==pack()[:48]
 print('Two outstanding captures with separate handles, telemetry, staged recipe and reboot OK')

def check(fw,sym):
 for case in ['ok','expired','late','menu']:
  for early in (False,True):overlap(fw,sym,early,case)
 print("Third shot promotion, separate owners, stale/late/menu cancellation OK")
 overlap(fw,sym)
 overlap(fw,sym,True)
 for case in ('one','three','cancel','mode','failure','no','play','busy','late'):
  c=Camera(fw,sym,{})
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  c.start_capture()
  u=c.u
  sleeps=[]
  def stub(cpu,pc,*args):
   if pc-E==0x2ee8:sleeps.append(cpu.reg_read(R))
   c.clock+= {0x21926c:10,0x4880:20,0x2ee8:4}[pc-E]
   cpu.reg_write(R,1)
   cpu.reg_write(PC,cpu.reg_read(LR))
  for addr in [0x21926c,0x4880,0x2ee8]:
   u.hook_add(UC_HOOK_CODE,stub,None,E+addr,E+addr)
  for site in [0x218840,0x218cac,0x2188a0]:
   assert c.invoke(site,10,2,3,4)==1
  assert sleeps==[4]
  if case!='no':
   for j in range(3 if case=='three' else 1):
    assert c.fire(model.PRESS)==0
    assert c.fire(model.RELEASE)==model.RELEASE
  if case=='cancel':c.fire(0x10000060)
  if case=='play':c.fire(0x10000050)
  if case=='mode':c.invoke('toggle_mode')
  c.jpeg()
  c.queued.clear()
  if case=='failure':c.fail='open'
  c.fire(0x4000c000,TOKEN)
  pending=[e for e in c.queued if e[0]==0x46393139]
  assert len(pending)==int(case in ('one','three','late','busy')),(case,c.queued)
  if case=='failure':
   assert c.state()[-1]==model.CHECK
   continue
  rec=max((c.card[path][-512:] for path in model.SLOTS),key=lambda p:struct.unpack_from('<I',p,4)[0])
  data=struct.unpack_from('<9I',rec,200)
  assert data[0]==129 and data[2:6]==(10,1,20,4) and data[6]==2,data
  if pending:
   if case=='late':c.fire(0x10000060)
   if case=='busy':c.fire(model.PRESS)
   assert c.fire(0x46393139)==(0 if case in ('late','busy') else model.PRESS)
   assert c.fire(0x46393139)==0
   if case in ('one','three'):
    assert c.queued[-1][0]==model.RELEASE
    assert c.fire(model.SKIP)==model.SKIP
    assert c.fire(model.STILL)==model.STILL
    c.jpeg()
    c.fire(0x4000c000,TOKEN)
    assert c.state()[2]==2 and c.state()[-1]==1
 print('9 queue, cancel, storage error and timing cases passed')
if __name__=='__main__':
 with (BUILD/'v9.elf').open('rb') as h:
  sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
 check(next(BUILD.glob('*.fwi')).read_bytes(),sym)

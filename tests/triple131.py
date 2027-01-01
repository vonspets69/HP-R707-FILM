"""Synthetic event cadence. Checks bookkeeping, not sensor speed."""
import inspect,textwrap,json
from check_v129 import Camera,OFF,model,get,put,TOKEN,E
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from read_log129 import records

def check(fw,sym):
 for view in ('live','counter','blank'):
  c=Camera(fw,sym,{}); c.tick_rate=240
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  # Exercise wrap-around by starting at each ring index.
  put(c.u,sym['oldest'],'I',('live','counter','blank').index(view))
  c.fire(0x10000020)
  if view!='live':
   c.fire(OFF)
   if view=='blank':
    c.fire(0x28000036);c.fire(0x20000036)
  if view=='counter':
   c.event=c.queued.pop()
   c.invoke(0x1bcf64,model.ROOT,model.EVENT)
   assert get(c.u,sym['show'],'I')
   c.fire(0x28000001);c.fire(OFF);c.fire(0x28000001)
   assert not c.queued
  c.start_capture()
  c.clock+=120
  c.fire(0x40002040)
  def interleave(self):
   for j in (1,2):
    self.clock+=240
    assert self.fire(model.PRESS)==model.PRESS
    assert self.fire(model.STILL)==model.STILL
    self.fire(model.RELEASE)
    self.invoke(0x198090,model.GEN+j*0x4000,E+0x1C3674)
    self.clock+=120
    self.fire(0x40002040)
    if view!='live':
     self.fire(OFF);self.invoke('analog_dark')
     assert not self.queued
   assert get(self.u,sym['count'],'I')==3
   assert self.invoke('busy129')
   for _ in range(5):
    self.clock+=10
    assert self.fire(model.PRESS)==0
    self.fire(model.RELEASE)
   self.clock+=481
  code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
  ctx=dict(vars(model),interleave=interleave)
  exec(code.replace("u.mem_write(BLOCK, BODY)","interleave(self)\n    u.mem_write(BLOCK, BODY)"),ctx)
  ctx['jpeg'](c)
  c.fire(0x4000c000,TOKEN)
  assert not any(e[0]==0x46393139 for e in c.queued)
  code=code.replace("self.invoke(0x198090, GEN, E + 0x1C3674)","pass").replace("u.mem_write(GEN, bytes(0x10000))","pass")
  for j in (1,2):
   ctx.update(GEN=model.GEN+j*0x4000,TOKEN=TOKEN+j*0x100)
   exec(code,ctx)
   ctx['jpeg'](c)
   c.fire(0x4000c000,TOKEN+j*0x100)
   assert sum(e[0]==0x100000bf for e in c.queued)==int(j==2 and view=='counter')
  assert c.state()[2:]==(3,1,1)
  log=records(c.card[rb'B:\R129LOG.BIN'])
  assert [x['depth'] for x in log]==[1,2,3]
  assert all(x['finder']==view for x in log), [x['finder'] for x in log]
  assert log[-1]['coalesced']==4
  print(log[1]['ticks_per_sec'],log[1]['exposure_event_interval_ms'])
  assert all(x['exposure_event_interval_ms']==1500 for x in log[1:])
  c.reboot();c.fire(OFF)
  assert c.state()[2:]==(3,1,1)
  print(view,'3 independent files + expiry + coalescing + reboot OK')
if __name__=='__main__':
 fw=next(BUILD.glob('*.fwi')).read_bytes()
 IMAGES[digest(fw)]='13.1'
 from elftools.elf.elffile import ELFFile
 with (BUILD/'v9.elf').open('rb') as h:
  sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
 check(fw,sym)

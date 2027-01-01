"""Synthetic event cadence. Checks bookkeeping, not sensor speed."""
import inspect,textwrap,json
from check_v129 import Camera,OFF,model,get,put,TOKEN,E
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from read_log129 import records

def check(fw,sym):
 fifo145(fw,sym)
 retry143(fw,sym)
 lost144(fw,sym)
 for depth in (3,4):
  series(fw,sym,depth)

 series(fw,sym,4,True)
 series(fw,sym,4,False,True)

def fifo145(fw,sym):
 # Inject four distinct complete taps while HP is busy, plus one overflow.
 # Preserve the oldest tap, including if its replay is already posted.
 for action in ('drain','cancel','expire'):
  c=Camera(fw,sym,{})
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  c.start_capture()
  first=c.clock+30
  for i in range(5):
   c.clock+=30
   assert c.fire(model.PRESS)==0
   c.fire(model.RELEASE)
  assert get(c.u,sym['tails145'],'I')==3
  assert [get(c.u,sym['later145']+4*i,'I') for i in range(3)]==[first+30,first+60,first+90]
  if action=='cancel':
   c.fire(0x10000060)
   assert not get(c.u,sym['tails145'],'I') and not get(c.u,sym['waiting'],'B')
   continue
  if action=='expire':
   c.clock=first+481
   c.fire(model.RELEASE)
   assert get(c.u,sym['tails145'],'I')==2
   c.clock+=100
   c.fire(model.RELEASE)
   assert not get(c.u,sym['waiting'],'B') and not get(c.u,sym['tails145'],'I')
   continue
  c.invoke(0x198090,model.GEN,E+0x1C3674)
  put(c.u,sym['flights']+12,'I',TOKEN)
  for n in range(3):
   c.fire(0x40002040)
   assert c.queued.pop(0)[0]==0x46393139
   assert c.fire(0x46393139)==model.PRESS
   assert c.queued.pop(0)[0]==model.RELEASE
   assert c.fire(model.STILL)==model.STILL
   c.fire(model.RELEASE)
   c.invoke(0x198090,model.GEN+(n+1)*0x4000,E+0x1C3674)
   assert get(c.u,sym['tails145'],'I')==2-n
   c.clock+=120
  c.fire(0x40002040)
  assert not c.queued and get(c.u,sym['count'],'I')==4
 print('FIFO order, full queue, separate expiry, menu cancel and fourth slot OK')

def lost144(fw,sym):
 # HP accepts a forwarded key at UI level but never issues STILL.
 # Recover only on a distinct physical down after release.
 for replay in (False,True):
  c=Camera(fw,sym,{})
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  c.start_capture()
  if replay:
   assert c.fire(model.PRESS)==0
   c.fire(model.RELEASE)
  c.invoke(0x198090,model.GEN,E+0x1C3674)
  c.fire(0x40002040)
  if replay:
   assert c.queued.pop(0)[0]==0x46393139
   assert c.fire(0x46393139)==model.PRESS
   assert c.queued.pop(0)[0]==model.RELEASE
  else:assert c.fire(model.PRESS)==model.PRESS
  c.fire(model.RELEASE)
  c.clock+=68
  assert c.fire(model.PRESS)==model.PRESS
  assert c.fire(model.STILL)==model.STILL
  assert c.fire(model.STILL)==0
  assert get(c.u,sym['count'],'I')==2
  assert get(c.u,sym['flights']+148+256+24,'I')>>8==1
  assert not c.queued
 print('Unacknowledged direct and replayed S2 recover on new physical tap OK')

def retry143(fw,sym):
 class Congested(Camera):
  def post(self,q,e,*args):
   if get(self.u,e,'I')==0x46393139 and self.blocks:
    self.blocks-=1
    return 1
   return super().post(q,e,*args)
 for expire in (False,True):
  c=Congested(fw,sym,{})
  c.blocks=2
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  c.start_capture()
  assert c.fire(model.PRESS)==0
  c.fire(model.RELEASE)
  c.jpeg()
  c.queued.clear()
  c.fire(0x4000c000,TOKEN)
  assert get(c.u,sym['waiting'],'B')==1 and not c.queued
  c.clock+=481 if expire else 1
  c.fire(model.RELEASE)
  if expire:
   assert not c.queued and not get(c.u,sym['waiting'],'B')
   assert len(records(c.card[rb'B:\R129LOG.BIN']))==1
  else:
   assert c.queued.pop(0)[0]==0x46393139
   assert c.fire(0x46393139)==model.PRESS and c.fire(0x46393139)==0
 print('Full UI queue retry, single replay and expiry with deferred flush OK')

def series(fw,sym,depth,queued=False,fifth=False):
 for view in ('live','counter','blank'):
  c=Camera(fw,sym,{}); c.tick_rate=240
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  # Exercise wrap-around by starting at each ring index.
  put(c.u,sym['oldest'],'I',(('live','counter','blank').index(view)+depth-3)&3)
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
  delay=40 if depth==3 else 120
  c.clock+=delay
  c.fire(0x40002040)
  def interleave(self):
   for j in range(1,depth):
    self.clock+=360-delay
    if queued and j==3:
     assert self.queued.pop(0)[0]==0x46393139
     assert self.fire(0x46393139)==model.PRESS
     assert self.queued.pop(0)[0]==model.RELEASE
    else:
     assert self.fire(model.PRESS)==model.PRESS
    assert self.fire(model.STILL)==model.STILL
    self.fire(model.RELEASE)
    self.invoke(0x198090,model.GEN+j*0x4000,E+0x1C3674)
    if queued and j==2:
     self.clock+=80
     assert self.fire(model.PRESS)==0
     self.fire(model.RELEASE)
     self.clock+=delay-80
    else:self.clock+=delay
    self.fire(0x40002040)
    if view!='live':
     self.fire(OFF);self.invoke('analog_dark')
     assert len(self.queued)==int(queued and j==2)
   assert get(self.u,sym['count'],'I')==depth
   assert self.invoke('busy129')
   for _ in range(5):
    self.clock+=2
    assert self.fire(model.PRESS)==0
    self.fire(model.RELEASE)
   if not fifth:self.clock+=481
  code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
  ctx=dict(vars(model),interleave=interleave)
  exec(code.replace("u.mem_write(BLOCK, BODY)","interleave(self)\n    u.mem_write(BLOCK, BODY)"),ctx)
  ctx['jpeg'](c)
  c.fire(0x4000c000,TOKEN)
  assert not any(e[0]==0x46393139 for e in c.queued)
  code=code.replace("self.invoke(0x198090, GEN, E + 0x1C3674)","pass").replace("u.mem_write(GEN, bytes(0x10000))","pass")
  def promote(self):
   assert self.queued.pop(0)[0]==0x46393139
   assert self.fire(0x46393139)==model.PRESS
   assert self.queued.pop(0)[0]==model.RELEASE
   assert self.fire(model.STILL)==model.STILL
   self.fire(model.RELEASE)
   self.invoke(0x198090,model.GEN,E+0x1C3674)
   self.clock+=120
   self.fire(0x40002040)
   if view!='live':
    self.fire(OFF);self.invoke('analog_dark')
   assert get(self.u,sym['count'],'I')==4
  ctx.update(promote=promote)
  for j in range(1,depth+fifth):
   ctx.update(GEN=model.GEN+(j%4)*0x4000,TOKEN=TOKEN+j*0x100)
   source=code
   if fifth and j==1:
    source=code.replace("u.mem_write(BLOCK, BODY)","self.fire(0x20000002)\n    promote(self)\n    u.mem_write(BLOCK, BODY)")
   exec(source,ctx)
   ctx['jpeg'](c)
   c.fire(0x4000c000,TOKEN+j*0x100)
   assert sum(e[0]==0x100000bf for e in c.queued)==int(j==depth+fifth-1 and view=='counter')
  assert c.state()[2:]==(depth+fifth,1,1)
  log=records(c.card[rb'B:\R129LOG.BIN'])
  assert [x['depth'] for x in log]==list(range(1,depth+1))+[4]*fifth
  assert all(x['finder']==view for x in log), [x['finder'] for x in log]
  assert bool(log[-1]["replayed"])==(queued or fifth)
  assert log[depth-1]['coalesced']==4
  print(log[1]['ticks_per_sec'],log[1]['exposure_event_interval_ms'])
  assert all(x['exposure_event_interval_ms']==1500 for x in log[1:depth])
  c.reboot();c.fire(OFF)
  assert c.state()[2:]==(depth+fifth,1,1)
  print(view,depth+fifth,'queued' if queued or fifth else 'direct','independent files + expiry + coalescing + reboot OK')
if __name__=='__main__':
 fw=next(BUILD.glob('*.fwi')).read_bytes()
 IMAGES[digest(fw)]='13.4'
 from elftools.elf.elffile import ELFFile
 with (BUILD/'v9.elf').open('rb') as h:
  sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
 check(fw,sym)

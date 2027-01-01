from speed128 import *
from read_log128 import records
import inspect,textwrap
def check(fw,sym):
 for burst in (0x10000045,0x10000046):
  c=Camera(fw,sym,{})
  c.fire(OFF)
  assert c.invoke('roll_load',6,1)
  assert c.fire(model.PRESS)==model.PRESS
  assert c.fire(burst,0x1234)==burst
  assert get(c.u,model.EVENT+4,'I')==0x1234
  u=c.u
  gens=[0x10000,0x14000,0x16000,0x18000]
  times=[]
  # HP's unmodified BurstS2 switch must accept the dispatched code.
  u.reg_write(model.SP,model.STACK)
  u.reg_write(R,model.GEN)
  u.reg_write(R+1,model.EVENT)
  u.emu_start(E+0x17a2a4,E+0x17a444,count=42)
  assert u.reg_read(PC)==E+0x17a444
  for i,g in enumerate(gens):
   c.invoke(0x17afd8,g,E+0x1C3674)
   assert get(u,g+0xac4,"I")==E+0x1C3674
   assert get(u,sym['count'],'I')==i+1
   c.clock+=100+i
   c.fire(0x40002040)
   times.append(c.clock)
  assert c.fire(burst)==0
  assert c.fire(model.STILL)==0
  c.fire(model.RELEASE)
  for n in range(3):
   assert c.fire(model.PRESS)==0
   c.fire(model.RELEASE)
  code=textwrap.dedent(inspect.getsource(model.Bench.jpeg))
  code=code.replace("self.invoke(0x198090, GEN, E + 0x1C3674)","pass").replace("u.mem_write(GEN, bytes(0x10000))","pass")
  paths=[]
  for i,g in enumerate(gens):
   path=model.OLD.replace(b'1234',str(1234+i).encode())
   paths.append(path)
   ctx=dict(vars(model),GEN=g,TOKEN=TOKEN+0x100*i,OLD=path)
   exec(code,ctx)
   from unittest.mock import patch
   with patch.object(model,'OLD',path):ctx['jpeg'](c)
   c.fire(0x4000c000,TOKEN+0x100*i)
   assert c.state()[2]==i+1,c.state()
   assert get(u,sym['count'],'I')==3-i
  assert all(c.card[path]==model.SOI+model.BODY for path in paths)
  rows=records(c.card[rb'B:\R128LOG.BIN'])
  assert [r['depth'] for r in rows]==[1,2,3,4]
  assert all(r['native_burst'] for r in rows)
  assert [r['timing_ticks'][2] for r in rows]==times,([r['timing_ticks'][2] for r in rows],times)
  assert [p['route'] for p in rows[-1]['presses']]==['blocked']*3
  c.reboot();c.fire(OFF)
  assert c.state()[2:]==(4,1,1)
 print('Both HP burst dispatches, 4 generators, distinct files, timestamps, press rejection, reboot OK')
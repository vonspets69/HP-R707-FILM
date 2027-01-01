"""Block experimental BurstS2 in Analog only after the v12.8 field crash."""
from speed128 import Camera,OFF,model,get,E
import struct
def check(fw,sym):
 assert 'burst128' not in sym
 assert struct.unpack_from('<I',fw,0x17afd8)[0]==0xeb000000|((0x201c2c-0x17afd8-8)//4)
 for event in (0x10000045,0x10000046):
  c=Camera(fw,sym,{})
  c.fire(OFF)
  assert c.fire(event,0x1234)==event
  assert c.invoke('roll_load',6,1)
  assert c.fire(event,0x1234)==0
  assert get(c.u,sym['count'],'I')==0
  c.start_capture()
  assert c.fire(event,0x1234)==0
  assert get(c.u,sym['count'],'I')==1
  c.jpeg()
  c.fire(0x4000c000,model.TOKEN)
  assert c.state()[2:]==(1,1,1)
 print('HP native registration intact, BurstS2 blocked in Analog, single shot saved OK')

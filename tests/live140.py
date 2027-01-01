from probe_af_ae import R
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from probe_analog_ui import *
fw=next(BUILD.glob('*.fwi')).read_bytes()
assert digest(fw)=='4f75bb98aa7dd39c01b3ced4bfd70b62a2a739db41aeed4f0f473323d6e63155'
IMAGES[digest(fw)]='14.1'
u=machine(fw)
prepare(u)
u.mem_protect((E+0x56c58)&~4095,4096,7)
objs=[0x24000,0x25000,0x26000]
buffers=[0x40000,0x70000,0xa0000]
put(u,0x0834d288,'I',MODE)
put(u,MODE+0x27c,'B',1)
put(u,MODE+0x24c,'3I',*objs)
put(u,MODE+0x258,'3I',2,0,1)
for o,p in zip(objs,buffers):
    put(u,o+12,'2I',p,p+153692)
    put(u,o+32,'I',640)
# R94 records 391/392, measured geometry. Pixel encoding is synthetic. HP copies ROOT+0x1ac descriptor at 0x5fd0.
source=get(u,ROOT+0x1ac,'I')
put(u,source+12,'I',640)
put(u,source+16,'HB',256,1)
put(u,source+20,'2H',320,240)
import eye140 as eye
import struct
for p in buffers[1:]:
    eye.u.mem_map(p,0x26000)
seen=[]
def show(d,on,*args):
    k=len(seen)%3
    assert on==1 and d==objs[k]+0x14
    ptr=get(u,d+4,'I')
    assert ptr==buffers[k]
    assert get(u,MODE+0x258+4*k,'I')==2
    width,height=struct.unpack('<HH',u.mem_read(d+20,4))
    # Separate ARM machine with synthetic UYVY. Never retain a live pointer.
    rect=eye.frame(100+len(seen),payload=ptr,width=width,height=height,
                   pitch=get(u,d+12,'I'),size=get(u,d-4,'I')-ptr)
    seen.append(rect)
    return 0

def handoff(n,present=1):
    k=n%3
    simulate(u,{0x696c:show},lambda:start(u,0x1c31d8,present,buffers[k],1))
    return u.reg_read(R)

for n in range(6):
    assert handoff(n)==buffers[(n+1)%3]
    assert [get(u,MODE+0x258+4*((n+j)%3),'I') for j in range(3)]==[1,2,0]
assert seen==[None]+[(128,78,24,24)]*5
# The HP descriptor can change between frames. Reject an unknown height
# and require two valid observations again after restoring geometry.
put(u,source+22,'H',216)
handoff(6)
put(u,source+22,'H',240)
handoff(7)
handoff(8)
assert seen[-3:]==[None,None,(128,78,24,24)]
handoff(9,0)
assert len(seen)==9 and get(u,E+0x56d58-52,"I")==9
print('HP triple rotation x2, skipped display and synthetic ARM Eye AF OK')

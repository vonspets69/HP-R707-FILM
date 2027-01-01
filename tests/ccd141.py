"""Exercise native CCD geometry and manual-focus list on the released image."""
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from probe_analog_ui import *
from probe_af_ae import R,SP,STOP,STACK,run
import struct
fw=next((BUILD.parent/'film-v13-9-4-review').glob('*.fwi')).read_bytes()
assert digest(fw)=='cb60be76ecae89fd585c55ebf409be84c9e307b408e0806855c9ac098954e65b'
IMAGES[digest(fw)]='13.9.4'
u=machine(fw)
prepare(u)
obj,req,crop,dims=0x23000,0x25000,0x26000,0x26100
def geometry(getter,mode=0):
    start(u,getter,obj,crop,dims,mode)
    return struct.unpack('<4H',u.mem_read(crop,8)),struct.unpack('<3I',u.mem_read(dims,12))
# Run the dimension initializers only. No sensor I/O.
u.reg_write(R+4,obj)
u.reg_write(R+1,0)
run(u,E+0x2d88ac,E+0x2d898c)
assert geometry(0x2d8508)==((0,2608,16,1952),(2608,218,2608))
assert geometry(0x2d85b8)==((0,2608,0,1968),(2608,218,2608))
assert geometry(0x2d860c)==((0,2608,0,1968),(2608,1968,2608))
for mode,height in [(0,66),(2,132),(3,264),(4,528)]:
    put(u,req,'4H',960,688,888,height)
    assert start(u,0x2d80c8,obj,req,mode)==0
    assert geometry(0x2d82bc,mode)==((960,688,888,height),(688,22,688))
print('CCD: four different input windows produce 688 x 22. Physical mode unknown.')
# Construct the actual HP focus list. Replace only allocation and the driver.
nodes=iter(range(0x28000,0x28020,8))
controller=0x27000
put(u,ROOT+0x1b0,'I',controller)
put(u,controller+20,'I',0x27500)
u.reg_write(R+5,ROOT)
u.reg_write(SP,STACK)
simulate(u,{0x2ee50:lambda *_:next(nodes)},lambda:run(u,E+0x1a254c,E+0x1a25c8))
def mode():
    return get(u,get(u,controller+44,'I'),'I')
assert mode()==0
calls=[]
def driver(_,value,*args):
    calls.append(value)
    return 0
def cycle():
    for k in (1,3,4,0):
        assert start(u,0x1c4f84,controller)==mode()==k
    for k in (4,0,2,4):start(u,0x1c5034,controller,k)
simulate(u,{0x2cc8d8:driver},cycle)
assert calls==[1,3,4,0,4,0,4] and mode()==4
print('HP focus list 0,1,3,4. Direct selections 4->0->4 and unsupported 2 rejected.')

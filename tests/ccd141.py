"""Exercise native CCD geometry and manual-focus list on the released image."""
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from probe_analog_ui import *
from probe_af_ae import R,SP,STOP,STACK,run
import struct
fw=next(BUILD.glob('*.fwi')).read_bytes()
assert digest(fw)=='a189ab0e56207efe923f60821588230bfd5b880d53458c0381ea4754664452c6'
IMAGES[digest(fw)]='14.6'
u=machine(fw)
prepare(u)
probe=E+0x56d58
u.mem_protect(probe&~4095,4096,7)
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
assert struct.unpack('<16H',u.mem_read(probe,32))==(688,22,4,0,2608,218,1,0,2608,218,1,0,2608,1968,1,0)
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

# Startup always selects Off even if settings held Auto. Use stock selector.
put(u,ROOT+0x1a4,'I',0x24500)
put(u,controller,'I',0x24500)
put(u,controller+0x1c,'I',0x28000)
put(u,0x28000,'4I',0,0x28008,1,0x28000)
put(u,0x24580,'I',0)
u.reg_write(R+2,ROOT)
u.reg_write(R,0x24500)
u.reg_write(R+4,0x26000)
put(u,0x26000,'I',ROOT)
u.reg_write(SP,STACK)
calls.clear()
def flash():
    run(u,E+0x176620,E+0x17662c)
    assert calls==[1] and get(u,0x24580,'I')==1
    start(u,0x1c4dd0,controller,0)
    assert calls==[1,0] and get(u,0x24580,'I')==0
simulate(u,{0x2cc6b4:driver,0x2cca78:lambda *_:0,0x2cca54:lambda *_:0},flash)
print('Power-on flash Off and subsequent Auto selection OK')

# Replay HP startup with Auto left over from the previous session.
u.reg_write(R+2,ROOT)
u.reg_write(R,0x24500)
u.reg_write(R+4,0x26000)
u.reg_write(SP,STACK)
calls.clear()
simulate(u,{0x2cc6b4:driver,0x2cca78:lambda *_:0,0x2cca54:lambda *_:0},flash)
for addr in (0x1844c,0x1cdc0):
    u.reg_write(R+4,0x24500)
    put(u,0x24500+0x32c,'I',0)
    put(u,STACK+28,'I',0)
    run(u,E+addr,E+addr+12)
    assert get(u,0x24500+0x32c,'I')==1
    u.reg_write(R,ROOT)
    run(u,E+0x1be7e4,E+0x1be804)
    assert u.reg_read(R+1)==1
print('Repeat flash Off and both USB startup paths to HP drive enumeration OK')

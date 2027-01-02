from probe_af_ae import R
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
from probe_analog_ui import *
fw=next(BUILD.glob('*.fwi')).read_bytes()
assert digest(fw)=='c0acfe50c20693d5be50bccf92d7874dee5f3fceaa2b08ced4ac9848f1d98867'
IMAGES[digest(fw)]='15.5'
u=machine(fw)
prepare(u)
u.mem_protect((E+0x56c58)&~4095,4096,7)
import json
sym=json.loads((BUILD/'symbols.json').read_text())
u.mem_protect(sym['lanes144']&~4095,4096,7)
objs=[0x24000,0x25000,0x26000]
buffers=[0x40000,0x70000,0xa0000]
put(u,0x0834d288,'I',MODE)
put(u,MODE+0x27c,'B',1)
put(u,MODE+0x24c,'3I',*objs)
put(u,MODE+0x258,'3I',2,0,1)
for o,p in zip(objs,buffers):
    for page in range(p,p+0x26000,4096):
        if not any(a<=page<=b for a,b,_ in u.mem_regions()):u.mem_map(page,4096)
    # Alternating synthetic lane detail. A flat pair should score zero.
    pattern=[bytes([0,5,0,5,100,5,100,5]),bytes([5,0,5,0,5,100,5,100]),bytes(8)]
    u.mem_write(p,pattern[buffers.index(p)]*19200)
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
scores=[8000,8000<<16,0]
seen=[]
def show(d,on,*args):
    k=expected
    assert on==1 and d==objs[k]+0x14
    ptr=get(u,d+4,'I')
    assert ptr==buffers[k]
    assert get(u,MODE+0x258+4*k,'I')==2
    width,height=struct.unpack('<HH',u.mem_read(d+20,4))
    if len(seen)>=2 and height==240 and get(u,d+18,"B")==1:
        assert get(u,E+0x56d58-8,'I')==0x80008000|scores[k]
    else:assert get(u,E+0x56d58-8,'I')==0
    # Separate ARM machine with synthetic UYVY. Never retain a live pointer.
    rect=eye.frame(100+len(seen),payload=ptr,width=width,height=height,
                   flags=get(u,d+16,"H"),kind=get(u,d+18,"B"),offset=ptr-get(u,d-8,"I"),
                   pitch=get(u,d+12,'I'),size=get(u,d-4,'I')-ptr)
    seen.append(rect)
    return 0

def handoff(n,present=1):
    global expected
    expected=k=n%3
    from probe_af_ae import SP,STACK,LR,STOP,PC
    from unicorn import UC_HOOK_BLOCK
    steps=[0]
    def meter(cpu,pc,size,user):
        steps[0]+=size//4
    hook=u.hook_add(UC_HOOK_BLOCK,meter)
    u.reg_write(SP,STACK)
    u.reg_write(LR,STOP)
    for i,arg in enumerate((present,buffers[k],1)):u.reg_write(R+i,arg)
    try:
        simulate(u,{0x696c:show},lambda:u.emu_start(E+0x1c31d8,STOP,count=120000))
        assert u.reg_read(PC)==STOP and u.reg_read(SP)==STACK
    finally:
        u.hook_del(hook)
    if n>=37:costs.append(steps[0])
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

put(u,source+18,'B',2)
handoff(10)
put(u,source+18,'B',1)
handoff(11)
handoff(12)
assert seen[-3:]==[None,None,(128,78,24,24)]
print('Changed HP descriptor kind resets tracking OK')

# Handoff 12 already contributed one valid even vote in slot zero.
assert struct.unpack('<3I',u.mem_read(sym['lanes144']+8,12))==(1,0,0)
for first,lane in [(13,0),(19,1)]:
    scores=[8000<<(16*lane)]*3
    for p in buffers:u.mem_write(p,pattern[lane]*19200)
    for n in range(first,first+6):
        handoff(n)
        assert (get(u,sym['lvstat140']+4,'I')>>8)&3==(lane+1 if n>=first+4+lane else 0)
print('LV44 two consistent trips through all slots before lane decision OK')

for first,pat,expected_order in [(25,[90,120,165,120],2),(31,[120,90,120,165],1)]:
    scores=[0]*3
    for p in buffers:u.mem_write(p,bytes(pat)*38400)
    for n in range(first,first+6):
        handoff(n)
        assert get(u,sym['lvstat140']+4,'I')>>10==(expected_order if n==first+5 else 0)
print('LV45 chroma votes on three real callback slots, both byte orders OK')

for name in ("roll","count","af122","focus_locked","eye146"):
    u.mem_protect(sym[name]&~4095,4096,7)
put(u,sym["roll"]+6,"BB",1,1)
put(u,sym["af122"],"I",100)
from eye147 import frame as eye_frame
for p in buffers:
    u.mem_write(p,eye_frame([(140,90),(200,98)]))
costs=[]
for n in range(37,54):handoff(n)
assert get(u,sym["eye146"],"I")==128|(78<<16)
put(u,sym["af122"],"I",101)
handoff(54)
assert not get(u,sym["eye146"],"I")
print("ARM callback instructions, block estimate",min(costs),max(costs))
print("Live ARM paired centres, stable box, S1 reset OK")

# Feed fresh display slots without posting any HP status paint.
if 'outline149' in sym:
    put(u,sym["af122"],"I",100)
    raw=bytearray(eye_frame([(140,90),(200,98)]))
    raw[0::4]=bytes([90])*38400
    raw[2::4]=bytes([165])*38400
    expected_pixels=bytearray(raw)
    for y in range(24):
        for x in range(24):
            if (min(y,23-y)<2 and min(x,23-x)<8) or (min(x,23-x)<2 and min(y,23-y)<8):
                idx=(78+y)*640+(128+x)*2
                expected_pixels[idx:idx+2]=bytes([128,235])
    for n in range(55,74):
        p=buffers[n%3]
        u.mem_write(p,bytes(raw)+b'END!')
        handoff(n)
        if n>=69:
            assert bytes(u.mem_read(p,153604))==bytes(expected_pixels)+b'END!'
    n=74
    put(u,sym['goal147'],'I',128|(78<<16))
    put(u,sym['eye146'],'I',0)
    for state,locked,visible in [(101,0,True),(0,0,True),(101,1,False),(102,0,False)]:
        put(u,sym['af122'],'I',state)
        put(u,sym['focus_locked'],'I',locked)
        p=buffers[n%3]
        u.mem_write(p,bytes(raw))
        handoff(n)
        assert bytes(u.mem_read(p,153600))==bytes(expected_pixels if visible else raw)
        n+=1
    put(u,sym['goal147'],'I',0)
    put(u,sym['af122'],'I',100)
    print('Latched eye on S1 and success, suppressed on lock and failure OK')
    if 'trusted155' in sym:
        for pause in range(1,10):
            p=buffers[n%3]
            original=bytes([128,120])*76800
            u.mem_write(p,original)
            handoff(n)
            assert (bytes(u.mem_read(p,153600))!=original)==(pause<=8),pause
            n+=1
    for n,g in enumerate(('locked','inactive','unknown'),n):
        put(u,sym['focus_locked'],'I',int(g=='locked'))
        put(u,sym['roll']+6,'B',int(g!='inactive'))
        p=buffers[n%3]
        original=bytes(raw) if g!='unknown' else eye_frame([(140,90),(200,98)])
        u.mem_write(p,original)
        handoff(n)
        assert bytes(u.mem_read(p,153600))==original
    print('White UYVY corners on fresh HP slots without repaint, missing format and lock fallback OK')

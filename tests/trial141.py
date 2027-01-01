"""Offline trial. No firmware file or device writes."""
import build_v129 as b
from probe_storage_budget import IMAGES
from check_v129 import Camera,OFF,model,put,get,E
from probe_analog_io import simulate
import check_v8 as v
import struct
b.BUILD=b.Path('build/trial141')
fw,s=b.assemble("build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi")
IMAGES[b.digest(fw)]='13.9.4 trial'
c=Camera(fw,s,{})
u=c.u
c.fire(OFF)
assert c.invoke('roll_load',5,1)
lv=0x10000020
c.fire(lv)
ctrl=0x28000
put(u,model.ROOT+0x1b0,'I',ctrl)
put(u,ctrl+20,'I',0x28400)
put(u,ctrl+44,'I',0x28618)
for j,k in enumerate([0,1,3,4]):
    put(u,0x28600+j*8,'2I',k,0x28600+(j+1)%4*8)
calls=[]
def driver(_,value,*args):
    calls.append(value)
    return 0
def mode():return get(u,get(u,ctrl+44,'I'),'I')
def test():
    for result in (0,0,1):
        assert mode()==4
        assert c.fire(0x2800003b)==0x28000001 and mode()==0
        assert not c.fire(0x2800003b)
        c.fire(0x10000030)
        c.clock+=120
        put(u,s['af122'],'I',result)
        assert c.fire(0x2000003b)==0x20000001
        assert c.fire(lv)==lv and mode()==(0 if result else 4)
    assert calls==[0,4,0,4,0],calls
    assert not c.fire(0x2800003b) and not c.fire(0x2000003b)
    assert mode()==0
    for cancel in (0x10000060,0x10000050,0x10000010):
        c.fire(lv)
        c.invoke(0x1c5034,ctrl,4,end=model.STOP-E)
        assert c.fire(0x2800003b)==0x28000001
        put(u,s['af122'],'I',0)
        assert c.fire(0x2000003b)==0x20000001
        c.fire(cancel)
        c.fire(lv)
        assert mode()==0
    print('Manual to Normal, simulated lock and repeat, failed AF stays Normal OK')
simulate(u,{0x2cc8d8:driver},test)
w=v.boot(fw)
w.mem_write(s['opt']+1,bytes([0]))
w.mem_write(s['roll']+6,b'\x01')
w.mem_write(s['roll'],bytes([5]))
for m in (v.IDENTITY,v.CAST):
    for f in (5,6):
        w.mem_write(v.E+v.STATE,bytes([f,0,0,0]))
        rows=[]
        for k in range(4):
            w.mem_write(s['nav']+11,bytes([k]))
            out=[v.draw(w,p,m,v.STACK)[0] for p in ('main','app4','exif')]
            assert out[0]==out[1]==out[2]
            mat,_,curves=out[0]
            if f==5:
                assert mat[:3]==mat[3:6]==mat[6:]
                assert curves[0]==curves[1]==curves[2],(k,[row[:6] for row in curves])
            rows.append(mat[:3])
        if f==5:
            print('ACROS Standard, Yellow, Red, Green',rows)
            assert len(set(rows))==4
            assert rows[2][0]>rows[1][0]>rows[0][0]>rows[3][0]
            assert rows[3][1]>rows[0][1]
            assert max(abs(sum(row)-1024) for row in rows)<=3
        else: assert len(set(rows))==1
import check_v129_ui
check_v129_ui.check(fw,s)

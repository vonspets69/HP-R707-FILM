"""Offline trial. No firmware file or device writes."""
import build_v129 as b
from probe_storage_budget import IMAGES
from check_v129 import Camera,OFF,model,put,get,E
from probe_analog_io import simulate
import check_v8 as v
import struct

fw,s=b.assemble("build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi")
IMAGES[b.digest(fw)]='14.0'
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
    put(u,ctrl+44,'I',0x28600)
    def tap():
        assert not c.fire(0x2800003b)
        assert not c.fire(0x2800003b)
        assert not c.fire(0x2000003b)
    tap()
    assert not calls
    for result,held in [(1,False),(0,True),(0,False)]:
        assert c.fire(0x28000001)==0x28000001
        c.fire(0x10000030)
        put(u,s['af122'],'I',result)
        if held:tap()
        assert c.fire(0x20000001)==0x20000001
        c.fire(lv)
        if not held:tap()
        assert mode()==(0 if result else 4)
        assert get(u,s['focus_locked'],'I')==int(not result)
        if not result:
            c.fire(lv)
            tap()
            assert mode()==0 and not get(u,s['focus_locked'],'I')
    assert calls==[4,0,4,0],calls
    print('Shutter AF, failed focus, Mode lock held/released and unlock OK')
simulate(u,{0x2cc8d8:driver},test)
from read_log129 import records
for index,name in enumerate(("Standard","Yellow","Red","Green")):
    put(u,s['nav']+11,'B',index)
    c.start_capture()
    c.jpeg()
    c.fire(0x4000c000,model.TOKEN)
    row=records(c.card[rb"B:\R129LOG.BIN"])[-1]
    assert row['acros_filter']==name,row['acros_filter']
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
                x=v.Image.Exif()
                x.load(v.exif(w))
                assert x[270]=="Acros "+("Standard","Yellow","Red","Green")[k],x[270]
                from films118 import pack
                w.mem_write(s["film"],pack()[:48])
                w.mem_write(s["nav"]+6,bytes([1,0,11]))
                y=v.Image.Exif()
                y.load(v.exif(w))
                assert y[270]==x[270]+"1 100%",y[270]
                w.mem_write(s["film"],bytes(48))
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

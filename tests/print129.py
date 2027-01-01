"""Local Print key through HP dispatch and FILM's finder state machine."""
from check_v129 import Camera, model, OFF, get, E
from probe_analog_ui import prepare, ROOT, PRESS, RELEASE, put, start, machine, simulate, ok
import struct
def check(fw,sym):
    ptr=struct.unpack_from('<I',fw,0x145908)[0]-E
    assert fw[ptr:ptr+12]==b'Print Button'
    u=machine(fw);prepare(u)
    events=[]
    def post(a,b,*args):
        events.append(get(u,b,"I"))
        return 0
    def keys():
        put(u, ROOT+0x1fc,"B",1)
        put(u, ROOT+0x1b4,"I",0x21000)
        for k in (54,26,6,7,43):
            events.clear()
            for v in (1,0):start(u,0x1b93ec,k,v)
            assert events==([] if k==43 else [PRESS+k,RELEASE+k])
    simulate(u,{0x1c5edc:post,0x1c607c:post,0x1c5e00:post,0x1b92a4:ok},keys)
    live=0x10000020
    c=Camera(fw,sym,{})
    c.fire(OFF)
    def tap(want,up):
        assert c.fire(PRESS+54)==want
        assert c.fire(PRESS+54)==0
        assert c.fire(RELEASE+54)==up
    tap(PRESS+7,RELEASE+7)
    assert c.invoke('roll_load',6,1)
    for i in range(3):
        c.fire(live)
        tap(PRESS+7,RELEASE+7)
        c.fire(OFF)
        assert len(c.queued)==1,c.queued
        c.event=c.queued.pop()
        c.invoke(0x1bcf64,model.ROOT,model.EVENT)
        assert get(c.u,sym['show'],'I')
        tap(0x40002001,0)
        c.fire(OFF)
        c.invoke('analog_dark')
        c.invoke('analog_feedback')
        assert not c.queued and not get(c.u,sym['show'],'I')
        tap(PRESS+7,RELEASE+7)
    c.fire(live);c.fire(OFF)
    stale=c.queued.pop()
    tap(0,0)
    c.event=stale;c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    assert not get(c.u,model.EVENT,'I')
    for menu in (0x10000050,0x10000060):
        c.fire(menu)
        assert c.fire(PRESS+54)==PRESS+54 and c.fire(RELEASE+54)==RELEASE+54
    assert c.invoke('roll_mode',0)
    c.fire(live);tap(PRESS+7,RELEASE+7);c.fire(OFF)
    assert not c.queued
    print("Print key 54: finder cycle, bounce, delayed status, menus, dock and Analog Off OK")

    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    c.fire(live)
    def value():return get(c.u,sym['nav']+9,'B')
    assert not value()
    for setting in (1,0,1):
        assert c.fire(PRESS+7)==0x100000bf
        assert not c.fire(PRESS+7) and not c.fire(RELEASE+7)
        assert value()==setting and c.state()[0]&255==5
        c.clock+=480
        c.event=(0x40002001,get(c.u,sym['show'],'I'),2,0x4639524c)
        c.invoke(0x1bcf64,model.ROOT,model.EVENT)
        assert c.fire(live)==live
    assert c.fire(PRESS+6)==0x10000060
    assert c.fire(PRESS+7)==PRESS+7 and c.fire(RELEASE+7)==RELEASE+7
    assert value()==1
    c.fire(live)
    tap(PRESS+7,RELEASE+7)
    assert value()==1
    c.fire(OFF)
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    assert c.fire(PRESS+7)==0x40002001
    assert not c.fire(RELEASE+7) and not value()
    print('Display toggles once, counter and Live View, Share and Print isolated OK')

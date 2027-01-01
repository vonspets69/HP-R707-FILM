from check_v129 import Camera, model, OFF, get, E
from probe_analog_ui import prepare, ROOT, PRESS, RELEASE, put, start, machine, simulate, ok
from build_v129 import BUILD,digest
from probe_storage_budget import IMAGES
import struct
def check(fw,sym):
    ptr=struct.unpack_from('<I',fw,0x145908-8*4)[0]-E
    assert fw[ptr:ptr+17]==b'Movie Shutter Btn'
    u=machine(fw);prepare(u)
    events=[]
    def post(a,b,*args):
        events.append(get(u,b,"I"))
        return 0
    def keys():
        put(u, ROOT+0x1fc,"B",1)
        put(u, ROOT+0x1b4,"I",0x21000)
        for active in (0,1):
            u.mem_protect(sym['roll']&~4095,4096,7)
            put(u,sym['roll']+6,'B',active)
            for k in (41,43,44,46):
                events.clear()
                for v in (1,0):start(u,0x1b93ec,k,v)
                assert events==([PRESS+k,RELEASE+k] if active and k==46 else []),events
    simulate(u,{0x1c5edc:post,0x1c607c:post,0x1c5e00:post,0x1b92a4:ok},keys)
    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    c.fire(0x10000020)
    def tap():
        r=c.fire(PRESS+46)
        assert not c.fire(PRESS+46)
        assert not c.fire(RELEASE+46)
        return r
    live,status,timeout=0x10000020,0x100000bf,0x40002001
    assert tap()==status and c.state()[0]&255==5
    assert c.fire(live)==status
    c.clock+=480
    c.event=(timeout,get(c.u,sym['show'],'I'),2,0x4639524c)
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    assert get(c.u,model.EVENT,'I')==timeout
    assert c.fire(live)==live and c.invoke('finder131')==1
    assert tap()==status and c.state()[0]&255==5
    for f in [6,3,4,7,8,9,10,11,12,13,14,15,5]:
        c.clock+=479
        assert tap()==timeout
        assert c.fire(live)==status and get(c.u,model.EVENT+4,"I")==live
        assert c.state()[0]&255==f and get(c.u,model.CURRENT,'I')==c.state()[0]
        assert get(c.u,sym['until132'],'I')==c.clock+480
    # A full rotation ends on the original film, no restart needed.
    def close_live():
        c.clock+=480
        c.event=(timeout,get(c.u,sym['show'],'I'),2,0x4639524c)
        c.invoke(0x1bcf64,model.ROOT,model.EVENT)
        return c.fire(live)
    assert close_live()==live
    for target in [6,5]:
        assert tap()==status
        for _ in range(13):
            c.clock+=50
            assert tap()==timeout and c.fire(live)==status
            if c.state()[0]&255==target:break
        assert c.state()[0]&255==target
        assert close_live()==OFF
        assert c.queued.pop()==(live,0,0,0)
        assert c.fire(live)==live and c.invoke('finder131')==1
        assert get(c.u,model.CURRENT,'I')&255==target
    assert c.fire(PRESS+6)==0x10000060
    c.invoke("dial132")
    assert c.fire(live)==OFF and c.queued.pop()==(live,0,0,0)
    assert c.fire(live)==live
    assert c.fire(PRESS+6)==0x10000060
    c.invoke("dial132")
    for _ in range(11):c.invoke("dial132")
    assert c.fire(live)==OFF and c.queued.pop()==(live,0,0,0)
    assert c.fire(live)==live and c.state()[0]&255==5
    assert c.fire(PRESS+6)==0x10000060 and c.fire(live)==live and not c.queued
    print('Acros to Velvia and back via OFF/LIVE OK')
    c.fire(0x10000060)
    tap();assert c.state()[0]&255==5
    c.fire(OFF)
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    assert tap()==0x40002001 and c.state()[0]&255==5
    c.fire(OFF)
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    c.clock+=240
    assert tap()==0x40002001 and c.state()[0]&255==6
    c.fire(OFF)
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    c.fire(PRESS+54);c.fire(RELEASE+54);c.fire(OFF)
    assert c.invoke('finder131')==3
    tap()
    assert c.state()[0]&255==6
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    c.clock+=300
    assert tap()==0x40002001
    c.fire(OFF)
    assert c.state()[0]&255==3
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    c.clock+=480
    c.event=(0x40002001,get(c.u,sym['show'],'I'),2,0x4639524c)
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    c.fire(OFF)
    assert c.invoke('finder131')==3
    c.start_capture()
    tap();assert c.state()[0]&255==3
    print('Movie key 46, 13 film wrap, bounce, menu, saving and dark return OK')
    for first,held in [(PRESS+1,False),(PRESS+2,False),(PRESS+1,True),(PRESS+2,True)]:
        c=Camera(fw,sym,{})
        c.fire(OFF)
        assert c.invoke('roll_load',5,1)
        c.fire(OFF)
        c.event=c.queued.pop()
        c.invoke(0x1bcf64,model.ROOT,model.EVENT)
        assert c.fire(first)==PRESS+1
        if first==PRESS+2: assert c.queued.pop()[0]==PRESS+2
        # Native status exit replays OFF then S1 before the full press.
        c.fire(OFF)
        c.invoke("analog_dark")
        assert not c.queued
        assert c.fire(PRESS+1)==PRESS+1
        if held:
            assert c.fire(model.PRESS)==model.PRESS
            c.fire(model.SKIP)
            c.fire(model.STILL)
        else:
            c.start_capture()
            c.fire(RELEASE+1)
        c.fire(0x40002040)
        c.fire(OFF)
        c.invoke('analog_dark')
        assert not c.queued
        c.jpeg()
        c.fire(0x4000c000,model.TOKEN)
        if held:
            assert all(x[0]!=status for x in c.queued)
            c.fire(RELEASE+2)
            c.fire(RELEASE+1)
        assert [x[0] for x in c.queued].count(0x100000bf)==1,c.queued
        assert c.state()[2:]==(1,1,1)
    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    c.fire(OFF)
    c.event=c.queued.pop()
    c.invoke(0x1bcf64,model.ROOT,model.EVENT)
    assert c.fire(PRESS+8)==0x10000060
    assert tuple(struct.unpack('<4I',c.u.mem_read(model.EVENT,16)))==(0x10000060,176,OFF,0)
    assert not c.queued
    c.fire(OFF)
    assert len(c.queued)==1 and c.queued[0][0]==status
    # Pending S2 must be the only new request when a writer completes.
    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    c.start_capture()
    c.fire(OFF)
    assert c.fire(PRESS+2)==0
    c.fire(RELEASE+2)
    c.jpeg()
    c.fire(0x4000c000,model.TOKEN)
    assert [e[0] for e in c.queued if e[0] in (0x46393139,0x100000bf)]==[0x46393139]
    c.clock+=481
    assert not c.fire(0x46393139)
    assert [e[0] for e in c.queued].count(0x100000bf)==1
    print("Counter exit on first S1 or direct S2, save without STATUS, one counter on completion OK")
if __name__=='__main__':
    from elftools.elf.elffile import ELFFile
    with (BUILD/'v9.elf').open('rb') as h:
        sym={s.name:s['st_value'] for s in ELFFile(h).get_section_by_name('.symtab').iter_symbols() if s.name and not s.name.startswith('$')}
    fw=next(BUILD.glob('*.fwi')).read_bytes()
    IMAGES[digest(fw)]='13.2'
    check(fw,sym)

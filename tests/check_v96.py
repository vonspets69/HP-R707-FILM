"""Test continuous numbering and zero extra card I/O before capture."""
import sys
import check_v9_roll as model
from build_v96 import assemble, digest
from check_v9_roll import Bench, OFF, TOKEN, get, put, E, R, PC, LR, UC_HOOK_CODE
model.SLOTS = tuple(x.replace(b"R93",b"R94") for x in model.SLOTS)
model.LOG = model.LOG.replace(b"R93",b"R96")

class Camera(Bench):
    def reboot(self):
        super().reboot()
        for k in ("queued","draft","digital","failed"): self.u.mem_protect(self.sym[k]&~4095,4096,7)
        def space(u,*args):
            put(u,u.reg_read(R+1),"I",1254*100)
            u.reg_write(R,0)
            u.reg_write(PC,u.reg_read(LR))
        self.u.hook_add(UC_HOOK_CODE,space,None,E+0x1d21ac,E+0x1d21ac)
    def write(self,buf,count):
        if self.stream[0]==model.LOG:
            data=bytes(self.u.mem_read(buf,count))
            assert data.startswith(b"R96 ") and count==48
            self.card[model.LOG]+=data
            return count
        return super().write(buf,count)

def check(fw,sym):
    c=Camera(fw,sym)
    c.fire(OFF)
    def direct():
        u=c.u
        head,node=0x27000,0x27100
        put(u,head+20,"I",node)
        put(u,node,"I",0)
        def advance(cpu,pc,*args):
            n=int(pc==E+0x1c4ad4)
            put(cpu,node,"I",n)
            cpu.reg_write(R,n)
            cpu.reg_write(PC,cpu.reg_read(LR))
        for pc in (0x1c4ad4,0x1c4bd4):
            u.hook_add(UC_HOOK_CODE,advance,None,E+pc,E+pc)
        for key,expected,active in [(0x1745c0,0,1),(0x1745c0,1,0),(0x174604,0,1),(0x174604,0,0),(0x1745c0,0,1)]:
            assert c.invoke(key,head)==expected and c.state()[3]==active
    direct()
    live=0x10000020
    assert c.fire(live)==live
    for key in (0x245584,0x2565b4):
        address=c.invoke(key,10,0,0,0xffffffff)
        assert address==sym["analog_title"]
        assert bytes(c.u.mem_read(address,42)).decode("utf-16le").rstrip(chr(0))=="FUJIFILM Analog Mode"
    c.invoke("analog_feedback")
    assert not c.queued
    assert c.fire(OFF)==OFF
    c.invoke("analog_dark")
    c.invoke("analog_feedback")
    stale=c.queued.pop()
    assert c.fire(live)==live
    c.event=stale
    c.invoke(0x1BCF64, model.ROOT,model.EVENT)
    assert not get(c.u,model.EVENT,"I") and not get(c.u,sym["show"],"I")
    print("Live View survives, stale counter rejected, both mode names verified")
    for n in range(1,258):
        if n==2:
            assert c.fire(live)==live
        history=len(c.history)
        c.start_capture()
        assert len(c.history)==history
        c.clock+=120
        c.fire(0x40002040)
        c.clock+=600
        c.jpeg()
        c.fire(0x4000c000,TOKEN)
        c.fire(0x4000c000,TOKEN)
        line=c.card[model.LOG].splitlines()[-1].split()
        assert line[1]==b"JPEG" and int(line[2],16)==120 and int(line[4],16)==600
        if n==2:
            assert not get(c.u,sym["pending"],"I")
            assert c.fire(live)==live
            assert not get(c.u,sym["show"],"I")
            assert c.fire(OFF)==OFF
        if n in (12,24,255,256):
            c.reboot()
            c.fire(OFF)
        assert get(c.u,sym["roll"]+8,"I")==n, (n,c.state())
        assert get(c.u,sym["remaining"],"I")==100
    assert c.invoke("roll_mode",0) and c.invoke("roll_mode",1)
    c.start_capture()
    c.invoke("toggle_mode")
    assert c.state()[3]
    c.jpeg()
    c.fire(0x4000c000,TOKEN)
    assert not c.state()[3]
    c.invoke("toggle_mode")
    assert c.state()[3] and get(c.u,sym["roll"]+8,"I")==258
    print("257 shots, 4 restarts, free space estimate, no pre-shot SD calls OK")

if __name__=="__main__":
    fw,sym=assemble(sys.argv[1])
    print(digest(fw))
    check(fw,sym)

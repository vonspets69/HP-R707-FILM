"""Run from repository root with PYTHONPATH including tests and project."""
import build_v129 as b
from check_v129 import Camera,model,E,R,PC,LR,get,put,UC_HOOK_CODE
import speed129,trace129
from read_log129 import records,compare,wait_records
from probe_storage_budget import IMAGES

WAIT=rb'B:\R141WAIT.BIN'
LOG=rb'B:\R129LOG.BIN'
class Bench(Camera):
    def reboot(self):
        super().reboot()
        self.u.mem_protect(self.sym['diag']&~4095,8192,7)
    def file_open(self,path,mode,*args):
        name=self.cstr(path)
        if name in (WAIT,LOG):
            assert not get(self.u,self.sym['count'],'I')
        if name==WAIT:
            if mode==0x101:self.card.setdefault(name,b'')
            if name not in self.card:return -1
            self.stream=name,mode
            self.pos=0
            return 12
        return super().file_open(path,mode,*args)
    def write(self,buf,n):
        if self.stream[0]==WAIT:
            assert n==1024
            self.card[WAIT]+=bytes(self.u.mem_read(buf,n))
            return n
        return super().write(buf,n)

def paired(c):
    # Both owners are alive and the writer is still on the first image.
    u,s=c.u,c.sym
    assert get(u,s['count'],'I')==2 and LOG not in c.card and WAIT not in c.card
    timer=0x8348db8
    u.mem_protect(timer&~4095,4096,3)
    def resume(cpu,*args):
        put(cpu,timer,'I',get(cpu,timer,'I')+19)
        cpu.reg_write(R,0)
        cpu.reg_write(PC,cpu.reg_read(LR))
    u.hook_add(UC_HOOK_CODE,resume,None,E+0x348468,E+0x348468)
    put(u,s['event121'],'I',123)
    for i,k in [(0,2),(1,0),(0,3)]:
        trace=s['flights']+532*i+148
        put(u,s['producer125'],'I',trace)
        put(u,s['sample121'],'I',trace+16*k)
        put(u,timer,'I',c.clock)
        c.invoke('wait121',123,10000)
        c.clock+=21
    put(u,s['sample121'],'I',0)
    put(u,s['producer125'],'I',0)

def verify(c):
    rows=records(c.card[LOG])
    assert len(rows)==3
    a,b,_=[x['timing_ticks'][0] for x in rows]
    events=list(wait_records(c.card[WAIT]))
    assert [(e['shot_s2_tick'],e['part']) for e in events]==[(a,2),(b,0),(a,3),(b,None)],events
    assert all(e['end']-e['start']==19 for e in events[:3])
    assert events[3]['reason']=='S2_pending' and events[3]['end']==rows[2]['replayed']
    assert events[3]['start']==rows[1]['queued']
    assert not events[3]['dropped']
    print('Two simultaneous owners, three waits, queued S2 release, deferred writes OK')

if __name__=='__main__':
    b.BUILD=b.Path('build/test-waitdiag')
    b.compile_arm(waitdiag=True)
    fw,s=b.assemble("build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi")
    IMAGES[b.digest(fw)]='waitdiag'
    c=Bench(fw,s,{})
    c.fire(model.OFF)
    assert c.invoke('roll_load',6,1)
    timer=0x8348db8
    c.u.mem_protect(timer&~4095,4096,3)
    put(c.u,timer,'I',c.clock-9)
    c.invoke('wd_input_edge')
    c.start_capture()
    c.jpeg()
    c.fire(0x4000c000,model.TOKEN)
    edge=list(wait_records(c.card[WAIT]))[0]
    assert edge['reason']=='HP_input_to_UI' and edge['end']-edge['start']==9,edge
    assert edge['shot_s2_tick']==records(c.card[LOG])[0]['timing_ticks'][0]
    print('HP input edge paired at UI dequeue OK')
    c=Bench(fw,s,{})
    c.fire(model.OFF)
    assert c.invoke('roll_load',6,1)
    c.start_capture()
    c.u.mem_protect(timer&~4095,4096,3)
    for i in range(40):
        put(c.u,timer,'I',c.clock+i)
        c.invoke('wd_input_edge')
        c.invoke('wd_dequeue',c.clock+i+1)
        if i<32:c.invoke('wd_part',s['flights']+148+16*(i%12),c.clock+i)
    c.jpeg()
    assert WAIT not in c.card
    c.fire(0x4000c000,model.TOKEN)
    events=list(wait_records(c.card[WAIT]))
    assert len(events)==72 and not any(e['dropped'] for e in events)
    assert [e['start'] for e in events[32:]]==list(range(events[32]['start'],events[32]['start']+40))
    print('Two CRC pages with 40 S2 edges and 32 JPEG waits OK')
    trace129.Camera=Bench
    trace129.check(fw,s)
    speed129.Camera=Bench
    speed129.overlap(fw,s,third='ok',probe=paired,verify=verify)

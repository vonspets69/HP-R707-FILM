"""Passive Live View measurements. Read only the existing R94 journals."""
import struct,sys,zlib
from pathlib import Path

def decode(b):
    if len(b)!=512 or b[:4]!=b'R9A2' or zlib.crc32(b[:508])!=struct.unpack_from('<I',b,508)[0]:
        raise ValueError('bad R94 journal')
    if b[276:280] not in (b'LV40',b'LV43',b'LV44',b'LV45',b'LV46'):return None
    slot,mask,offset,align,span,pitch,flags,kind,wh,region,extra,n=struct.unpack_from('<12I',b,280)
    row=dict(frames=n,slot=slot,mask=mask,offset=offset,alignment=align,
        span=span,pitch=pitch,flags=flags,kind=kind,wh=(wh&65535,wh>>16),
        region=(region&65535,region>>16),extra=hex(extra))
    if extra&0x80008000==0x80008000 and b[276:280] in (b'LV43',b'LV44',b'LV45',b'LV46') and span==153692:
        if b[276:280] in (b'LV44',b'LV45',b'LV46'):
            row.update(slot=slot&255,lane_candidate={1:'YUYV',2:'UYVY'} .get((slot>>8)&3))
            if b[276:280] in (b'LV45',b'LV46'):
                row['chroma_candidate']={1:'YUYV',2:'UYVY'}.get((slot>>10)&3)
        row.update(even_detail=extra&32767,odd_detail=(extra>>16)&32767)
    if b[276:280]==b'LV46':
        row.update(mask=mask&255,eye_latched=(mask>>8)&255,focus_calls=(mask>>16)&255,eye_windows=mask>>24,eye_scans=b[365],eye_stable=b[366],eye_paints=b[367])
    if b[456:460]==b'EA18' and not any(b[432:436]):
        x,y,left,width,top,height,state,age=struct.unpack_from('<6H2I',b,436)
        row.update(last_goal=(x+12,y+12),hp_input=(left,width,top,height),af_state=state,age_ticks=age)
    return row

def check(fw,sym):
    from check_v129 import Camera,model,OFF
    from probe_analog_ui import machine,prepare,ROOT,MODE,get,put,simulate,start
    from probe_af_ae import R,E
    u=machine(fw)
    prepare(u)
    u.mem_protect(sym["lanes144"]&~4095,4096,7)
    stats=sym['lvstat140']
    assert sym['lv140']==E+0x56c58 and stats+52==E+0x56d58
    assert not any(fw[stats-E:0x56d58]) and not any(fw[0x5ad80:0x5ade0])
    u.mem_protect(stats&~4095,4096,7)
    objs=[0x24000,0x25000,0x26000]
    # Intentionally unmapped. Even a single pixel read fails the test.
    buffers=[0xdead0000,0xdea90000,0xdea50000]
    put(u,0x0834d288,'I',MODE)
    put(u,MODE+0x27c,'B',1)
    put(u,MODE+0x24c,'3I',*objs)
    put(u,MODE+0x258,'3I',2,0,1)
    for o,p in zip(objs,buffers):
        put(u,o+12,'2I',p,p+153600)
    src=get(u,ROOT+0x1ac,'I')
    put(u,src+12,'I',640)
    put(u,src+16,'HBB',7,4,0)
    put(u,src+20,'4H',320,240,12,16)
    seen=[]
    def show(d,on,*args):
        k=len(seen)%3
        assert d==objs[k]+20 and on==1 and get(u,d+4,'I')==buffers[k]
        seen.append(k)
        return 0
    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    def save():
        c.u.mem_protect(stats&~4095,4096,7)
        c.u.mem_write(stats,bytes(u.mem_read(stats,52)))
        c.u.mem_write(sym['eye_stats147'],bytes([255,12,4]))
        c.start_capture()
        c.jpeg()
        c.fire(0x4000c000,model.TOKEN)
        b=max((c.card[path][-512:] for path in model.SLOTS),key=lambda p:struct.unpack_from('<I',p,4)[0])
        assert b[504:508]==b'CP14'
        assert b[272:276]==b'EY38' and b[360:364]==b'CD14'
        return decode(b)
    assert save() is None
    for i in range(6):
        simulate(u,{0x696c:show},lambda:start(u,0x1c31d8,1,buffers[i%3],1))
        assert u.reg_read(R)==buffers[(i+1)%3]
        assert get(u,stats+48,'I')==i+1
        if i in (1,5):
            row=save()
            assert row==dict(frames=i+1,slot=i%3,mask=3 if i==1 else 7,
                offset=0,alignment=0,span=153600,pitch=640,flags=7,kind=4,
                wh=(320,240),region=(12,16),extra='0x0',eye_latched=0,focus_calls=0,eye_windows=0,eye_scans=255,eye_stable=12,eye_paints=4),row
    simulate(u,{0x696c:show},lambda:start(u,0x1c31d8,0,buffers[0],1))
    assert seen==[0,1,2]*2 and get(u,stats,'I')==6
    put(u,stats,'I',7)
    assert save() is None
    from probe_af_ae import SP,STACK,STOP,LR,PC
    for name in ('roll','af122','focus_locked','count','eye_stats147'):
        u.mem_protect(sym[name]&~4095,4096,7)
    put(u,sym['roll']+6,'BB',1,1)
    put(u,sym['af122'],'I',100)
    buf=0x40000
    for page in range(buf,buf+0x26000,4096):
        if not any(a<=page<=b for a,b,_ in u.mem_regions()):u.mem_map(page,4096)
    u.mem_protect(0x08348000,4096,7)
    for n,(right,visible) in enumerate([(200,False),(200,True),(220,True),(220,False),(220,True),(0,True),(0,False)],1):
        put(u,0x08348db8,"I",(0,0,60,121,122,242,243)[n-1])
        u.mem_write(buf,bytes([90,120,165,120])*38400)
        for x in (140,right):
            if not x:continue
            for dx in (-6,6):put(u,buf+640*90+2*(x+dx)+1,'B',210)
            for dx in (-1,0,1):put(u,buf+640*90+2*(x+dx)+1,'B',20)
        u.reg_write(SP,STACK)
        u.reg_write(LR,STOP)
        for j,v in enumerate((buf,n*4,0,0x59565955)):u.reg_write(R+j,v)
        u.emu_start(sym['detect146'],STOP,count=300000)
        assert u.reg_read(PC)==STOP
        assert get(u,sym['eye146'],'I')==((128|(78<<16)) if visible else 0)
    assert bytes(u.mem_read(sym['eye_stats147'],3))==bytes([7,2,0])
    print('Both eyes stable, changed right eye, reacquisition and missing eye OK')
    print('LV46: two HP rotations, unmapped buffers, no display, torn sample, journal CRC OK')

if __name__=='__main__':
    for name in sys.argv[1:]:
        b=Path(name).read_bytes()[-512:]
        print(name,decode(b))
        if b[360:364]==b'CD14':
            for j,label in enumerate(('crop','line','alternate','full')):
                w,h,n=struct.unpack_from('<HHI',b,328+j*8)
                print(label,w,h,n)
        if b[504:508]==b'CP14':
            for j,label in enumerate(('last S1','last S2')):
                print(label,'CCD counts and tick',struct.unpack_from('<5I',b,464+j*20))

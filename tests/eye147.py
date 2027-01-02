"""Compare linked eye overlays on generated 320x240 UYVY frames, without camera I/O."""
import json
from pathlib import Path
import numpy as np
from probe_af_ae import machine,SP,STACK,STOP,LR,PC,R,get,put
from probe_storage_budget import IMAGES
import build_v129 as b

yy,xx=np.mgrid[:240,:320]
def frame(points,seed=0,mode='eyes'):
    data=np.full((240,320,2),128,dtype=np.uint8)
    y=data[:,:,1]
    y[:]=135
    for x,v in points:
        if mode=='dots':
            y[v,x]=35
            continue
        if mode=='eyes':
            y[(xx-x)**2+4*(yy-v)**2<63]=215
        y[(xx-x)**2+(yy-v)**2<13]=54
        y[v-1,x+1]=230
    if seed:
        noise=np.random.default_rng(seed).integers(-6,7,y.shape)
        y[:]=(y.astype(int)+noise).clip(0,255)
    return data.tobytes()

def bench(fw,s):
    IMAGES[b.digest(fw)]='eye comparison'
    u=machine(fw)
    for k in ('roll','af122','count','focus_locked','eye146','lanes144'):
        u.mem_protect(s[k]&~4095,4096,7)
    put(u,s['roll']+6,'BB',1,1)
    put(u,s['af122'],'I',100)
    buf=0x40000
    u.mem_map(buf,0x26000)
    seq=0
    def run(raw,fmt=0):
        nonlocal seq
        seq+=4
        u.mem_write(buf,raw)
        u.reg_write(SP,STACK)
        u.reg_write(LR,STOP)
        for i,v in enumerate((buf,seq,fmt,0x59565955)):u.reg_write(R+i,v)
        u.emu_start(s['detect146'],STOP,count=350000)
        assert u.reg_read(PC)==STOP
        z=get(u,s['eye146'],'I')
        return ((z&65535)+12,(z>>16)+12) if z else None
    def pair(points,mode='eyes'):
        raw=frame(points,mode=mode)
        assert run(raw,0x56595559) is None
        assert run(raw) is None
        return run(raw)
    hits=[]
    for tilt in (0,-4,4,-8,8,-12,12):
        n=0
        for phase in range(4):
            x=120+phase
            y=90+phase
            pt=pair([(x,y),(x+60,y+tilt)])
            n+=int(bool(pt and abs(pt[0]-x)<=3 and abs(pt[1]-y)<=3))
        hits.append(n)
    assert pair([(24,70),(144,74)])
    assert pair([(72,190),(140,190)]) is None
    assert pair([(96,110),(160,110)])
    # Keep the moving pair despite a second, level high-contrast pair.
    moved=run(frame([(100,110),(164,110),(204,70),(264,70)]))
    assert moved and abs(moved[0]-100)<=3,moved
    for span in (28,92,100,112,124):
        pt=pair([(120,90),(120+span,94)])
        assert pt and abs(pt[0]-120)<=3, (span,pt)
    moving=0
    # A new scene starts beyond the visual coast interval.
    u.mem_protect(0x08348000,4096,7)
    put(u,0x08348db8,'I',121)
    run(frame([]))
    for k in range(13):
        x,y=92+4*k,90+2*k
        pos=run(frame([(x,y),(x+60,y+8)],k+1))
        if k and pos and abs(pos[0]-x)<=3 and abs(pos[1]-y)<=3:moving+=1
    bad=[pair([], 'eyes'),pair([(140,90)]),pair([(140,90),(200,110)]),
         pair([(140,90),(200,90)],'dots'),pair([(140,90),(200,90)],'discs'),
         pair([(140,90),(164,90)]),pair([(140,90),(268,90)])]
    # Identical eye geometry with changed cheek/nose texture must
    # not refresh the shutter deadline. A matched 16 px move may.
    def portrait(x,shade):
        a=np.frombuffer(frame([(x,90),(x+64,90)]),np.uint8).reshape(240,320,2).copy()
        a[104:128,x-4:x+69,1]=shade
        a[104:128,x+27:x+38,1]=shade+40
        return a.tobytes()
    run(frame([]),0x56595559)
    assert run(portrait(96,120)) is None
    assert run(portrait(96,120))==(96,90)
    put(u,0x08348db8,'I',140)
    assert run(portrait(112,120))==(112,90)
    put(u,0x08348db8,'I',160)
    assert run(portrait(116,190))==(112,90)
    assert get(u,s['seen147'],'I')==140
    assert run(portrait(116,120))==(116,90)
    assert get(u,s['seen147'],'I')==160
    print('Face template motion, different texture rejection and reacquisition OK')
    return hits,moving,sum(bool(p) for p in bad)

def focus_path(fw,s):
    """Actual linked detector, S1 path, Focus.cpp, CCD setter and readback."""
    from check_v129 import Camera,OFF,model,E
    from lvprobe140 import decode
    import struct
    c=Camera(fw,s,{})
    u=c.u
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    c.fire(0x10000020)
    ctrl,focus,capture,ccd,rect=0x28000,0x24000,0x25000,0x26000,0x27000
    put(u,model.ROOT+0x1b0,'I',ctrl)
    put(u,ctrl+20,'I',0x28400)
    put(u,ctrl+44,'I',0x28600)
    put(u,focus+0x2cc,'I',capture)
    put(u,capture+4,'I',E+0x170a28)
    put(u,capture+0xc0,'I',ccd)
    put(u,ccd+0x14,'I',E+0x17056c)
    u.mem_protect(s['ccd_stats']&~4095,4096,7)
    timer=0x8348db8
    u.mem_protect(timer&~4095,4096,3)
    put(u,timer,'I',500)
    buf=0x40000
    u.mem_map(buf,0x26000)
    eyes=frame([(140,90),(200,98)])
    for i,raw in enumerate([eyes,eyes,frame([]),eyes],1):
        u.mem_write(buf,raw)
        c.invoke('detect146',buf,4*i,0,0x59565955)
        assert bool(get(u,s['eye146'],'I'))==(i>=2)
    box=get(u,s['eye146'],'I')
    assert box==128|(78<<16)
    # ACROS may have no chroma vote. Reject conflicting or absent votes.
    uy,yu=0x59565955,0x56595559
    for fmt,alt,draw in [(uy,0,True),(0,uy,True),(uy,uy,True),
                         (yu,uy,False),(uy,yu,False),(0,0,False),(yu,0,False)]:
        u.mem_write(buf,eyes+b'END!')
        c.invoke('outline149',buf,fmt,alt)
        actual=bytes(u.mem_read(buf,len(eyes)+4))
        assert actual[-4:]==b'END!'
        if draw:
            assert actual[78*640+256:78*640+260]==bytes([128,235])*2
        else:
            assert actual[:-4]==eyes
    print('ACROS luma-only corners, conflicting votes and bounds OK')
    def window(source,expected,mode=2):
        put(u,rect,'4H',*source)
        u.reg_write(R+4,rect)
        u.reg_write(R+5,focus)
        u.reg_write(SP,STACK)
        put(u,STACK+20,'I',mode)
        u.emu_start(E+0x2edcc0,E+0x2edcf8,count=3000)
        assert u.reg_read(PC)==E+0x2edcf8 and u.reg_read(SP)==STACK
        for address in (rect,ccd+0xb0,capture+0x24):
            got=struct.unpack('<4H',u.mem_read(address,8))
            assert got==expected,(hex(address),got,expected)
    base=(960,688,870,228)
    window(base,base)
    c.fire(0x28000001)
    assert get(u,s['goal147'],'I')==box
    window(base,(800,688,630,228))
    put(u,s['goal147'],'I',12|(78<<16))
    window(base,(0,688,630,228))
    put(u,s['goal147'],'I',box)
    window(base,(800,688,630,228))
    assert get(u,capture+0x4c,'I')==688 and get(u,capture+0x50,'I')==38
    # Feed the actual completion hook with HP success/failure codes.
    # Check every pixel, including the absence of a second frame.
    from unicorn import UC_HOOK_CODE
    def callback(cpu,pc,*_):
        cpu.reg_write(PC,cpu.reg_read(LR))
    hook=u.hook_add(UC_HOOK_CODE,callback,None,E+0x2caf70,E+0x2caf70)
    def draw154(expected,centre=False):
        before=bytearray(eyes+b'END!')
        u.mem_write(buf,bytes(before))
        c.invoke('outline149',buf,uy,0)
        if expected:
            left,top,n=(138,98,44) if centre else (128,78,24)
            for y in range(n):
                for x in range(n):
                    a=min(x,n-1-x)
                    b=min(y,n-1-y)
                    if min(a,b)<2 and max(a,b)<8:
                        off=640*(top+y)+2*(left+x)
                        before[off:off+2]=expected[(x%2)*2:(x%2)*2+2]
        assert bytes(u.mem_read(buf,len(before)))==bytes(before)
    white=bytes([128,235])*2
    green=bytes([54,145,34,145])
    assert get(u,s['aimed154'],'I')==box
    draw154(white)
    c.invoke(0x2cb85c,1,2,3,0,999)
    draw154(green)
    for name in ('waiting','count'):
        put(u,s[name],'I' if name=='count' else 'B',1)
        draw154(None)
        put(u,s[name],'I' if name=='count' else 'B',0)
    put(u,s['roll']+7,'B',2)
    draw154(None)
    put(u,s['roll']+7,'B',1)
    c.invoke(0x2cb85c,1,2,3,6,999)
    draw154(bytes([240,81,90,81]))
    u.hook_del(hook)
    put(u,s['goal147'],'I',0)
    put(u,s['af122'],'I',100)
    draw154(white,True)
    c.invoke('af_key122',0x28000001)
    assert not get(u,s['aimed154'],'I')
    put(u,s['goal147'],'I',box)
    put(u,s['af122'],'I',0)
    draw154(white)
    put(u,s['af122'],'I',101)
    print("S1 eye, HP success green, busy suppressed, failure red, centre return, stale success rejected")
    # Measured HP request before 16-pixel alignment. Read back through HP.
    put(u,s['goal147'],'I',140|(106<<16))
    put(u,timer,'I',535)
    window((966,678,870,228),(896,688,854,228))
    assert get(u,capture+0x4c,'I')==688 and get(u,capture+0x50,'I')==38
    print('Camera sample (152,118), age 35: 966/678 to 896/688, y=854 OK')
    put(u,s['goal147'],'I',box)
    for custom in [(800,688,870,228),(960,688,860,228),(976,656,870,228)]:
        window(custom,custom)
    # A measured 675 ms search must not fall back to the central area.
    for age in (121,162,480):
        put(u,timer,'I',500+age)
        window(base,(800,688,630,228))
    put(u,timer,'I',981)
    window(base,base)
    for mode,age in [(0,61),(4,1),(3,1),(1,1)]:
        c.fire(0x20000001)
        put(u,s['eye146'],'I',box)
        put(u,0x28600,'I',mode)
        put(u,timer,'I',500+age)
        c.fire(0x28000001)
        assert not get(u,s['goal147'],'I')
        window(base,base)
    c.fire(0x20000001)
    assert get(u,s['applied147'],'I')==7
    put(u,0x28600,'I',0)
    u.mem_protect(s['lvstat140']&~4095,4096,7)
    put(u,s['lvstat140'],'I',16)
    put(u,s['lvstat140']+48,'I',16)
    c.start_capture()
    c.jpeg()
    c.fire(0x4000c000,model.TOKEN)
    row=max((c.card[p][-512:] for p in model.SLOTS),key=lambda p:struct.unpack_from('<I',p,4)[0])
    from read_log129 import records
    shot=records(c.card[rb'B:\R129LOG.BIN'])[-1]
    assert shot['eye_windows_at_start_mod128']==7
    log=decode(row)
    if 'trace148' in s:
        assert (log['last_goal'],log['hp_input'],log['af_state'],log['age_ticks'])==((140,90),base,101,481),log
    assert (log['eye_latched'],log['focus_calls'],log['eye_windows'])==(1,16,7),log
    print('Blink, S1, HP AF and CCD readback 960,870 to 800,630, 688x38, fallbacks and journal OK')

if __name__=='__main__':
    old=Path('build/film-v14-6-speed')
    if (old/'symbols.json').exists() and list(old.glob('*.fwi')):
        fw=next(old.glob('*.fwi')).read_bytes()
        assert b.digest(fw)=='a189ab0e56207efe923f60821588230bfd5b880d53458c0381ea4754664452c6'
        print('v14.6',bench(fw,json.loads((old/'symbols.json').read_text())))
    b.BUILD=Path('build/eye147-dev')
    b.compile_arm(waitdiag=True)
    fw,s=b.assemble('build/film-next/R707-FILM-v8.2-EXPERIMENTAL.fwi')
    focus_path(fw,s)
    result=bench(fw,s)
    print('development',result)
    assert result==([4]*7,12,0),result

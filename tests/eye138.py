"""Decode HP focus setup snapshots. Never write to the card."""
import sys,struct,zlib
from pathlib import Path
sites=(0x2e91b8,0x2ec204,0x2f7ebc)
def decode(b):
    if len(b)!=512 or b[:4]!=b'R9A2' or zlib.crc32(b[:508])!=struct.unpack_from('<I',b,508)[0]:
        raise ValueError("Invalid journal size, identity or CRC")
    if b[272:276]!=b'EY38':
        raise ValueError("Valid journal but no AF snapshot")
    for i,site in enumerate(sites):
        n,stride,xy,wh,kind,alignment,pc,end=struct.unpack_from('<8I',b,368+32*i)
        if not n or n!=end or pc!=0x8000000-0x2984+site+4:continue
        yield dict(site=hex(site),calls=n,pitch=stride,x=xy&65535,y=xy>>16,
                   width=wh&65535,height=wh>>16,mode=kind,buffer=bool(alignment&32),alignment=alignment&31)
def check(fw,sym):
    from check_v129 import Camera,model,OFF
    from probe_af_ae import R,SP,LR,E,STACK
    c=Camera(fw,sym,{})
    c.fire(OFF)
    assert c.invoke('roll_load',5,1)
    u=c.u
    for i,site in enumerate(sites):
        for k in range(i+1):
            regs=(0x10000,0xDEAD0020,640,123,4,5,6,7,8,9,10,11)
            for j,r in enumerate(regs):u.reg_write(R+j,r)
            u.reg_write(SP,STACK)
            params=struct.pack('<5I',2,4,320,240,4)
            u.mem_write(STACK,params)
            u.emu_start(E+site,E+0x2edf98,count=64)
            assert u.reg_read(model.PC)==E+0x2edf98 and u.reg_read(LR)==E+site+4
            assert tuple(u.reg_read(R+j) for j in range(12))==regs
            assert u.reg_read(SP)==STACK and u.mem_read(STACK,20)==params
    c.start_capture()
    c.jpeg()
    c.fire(0x4000c000,model.TOKEN)
    b=max((c.card[path][-512:] for path in model.SLOTS),key=lambda p:struct.unpack_from('<I',p,4)[0])
    rows=list(decode(b))
    assert [r['calls'] for r in rows]==[1,2,3],rows
    assert all(list(r.values())[2:]==[640,2,4,320,240,4,True,0] for r in rows)
    print("Three HP focus calls preserved, alignment, geometry and journal CRC OK")
if __name__=="__main__":
    logs=[]
    for p in sys.argv[1:]:
        b=Path(p).read_bytes()[-512:]
        try:
            rows=list(decode(b))
            logs.append((struct.unpack_from("<3I",b)[1:],rows))
            result=rows or "AF snapshot present, no complete observations"
        except ValueError as exc:
            result=str(exc)
        print(p,struct.unpack_from('<I',b,4)[0] if len(b)==512 else None,result)

    logs.sort()
    for ((seq,card),before),((nextseq,other),after) in zip(logs,logs[1:]):
        if nextseq!=seq+1 or card!=other:continue
        for a in before:
            for b in after:
                if a['site']==b['site'] and b['calls']>=a['calls']:
                    print('If same boot, setup count change',seq,nextseq,a['site'],b['calls']-a['calls'])

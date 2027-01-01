'''Exercise HP Disk Drive setup and the actual four-byte SCSI INQUIRY copy.'''
from probe_analog_ui import machine,prepare,simulate,put,get,E
from probe_af_ae import R,SP,STACK,run

def check(fw,s):
    u=machine(fw)
    prepare(u)
    rev=s['rev151']
    u.mem_protect(rev&~4095,4096,7)
    assert get(u,E+0x301b98,'I')==rev
    assert bytes(u.mem_read(rev,4))==b'A001'
    for status,switch,expected in [(0,0,b'G151'),(0,1,b'A001'),(0,0,b'G151'),
                                    (1,0,b'A001'),(0,2,b'A001'),(0,None,b'A001')]:
        calls=[]
        def key(k,out,*_):
            assert k==23
            if switch is not None:put(u,out,'I',switch)
            return status
        def media(handle,out,*_):
            assert (handle,out)==(0x23000,STACK)
            calls.append(1)
            return 2
        u.reg_write(SP,STACK)
        u.reg_write(R,0x23000)
        u.reg_write(R+1,STACK)
        simulate(u,{0x110ac:key,0x1d24e8:media},lambda:run(u,E+0x1be814,E+0x1be818))
        assert calls==[1] and u.reg_read(SP)==STACK and u.reg_read(R)==2
        out=0x27000
        u.reg_write(R+5,out)
        def copy(dst,src,n,*_):
            assert dst==out+32 and n==4
            u.mem_write(dst,bytes(u.mem_read(src,n)))
            return dst
        simulate(u,{0x3255c:copy},lambda:run(u,E+0x301124,E+0x301134))
        assert bytes(u.mem_read(out+32,4))==expected
    print('USB drive INQUIRY direct, dock, reconnect, failed, unknown and missing switch OK')

"""Exercise native flash dispatch including HP automatic requests."""
def check(fw,s):
    from probe_analog_ui import machine,prepare,simulate,put,get,E,start
    from probe_af_ae import R,SP,STACK,run
    u=machine(fw)
    prepare(u)
    flag=s['flash_user153']
    u.mem_protect(flag&~4095,4096,7)
    driver,strobe=0x27000,0x28000
    put(u,driver+12,'I',strobe)
    def value(mode):
        seen=[]
        def record(obj,val,*args):
            assert obj==strobe
            seen.append(val)
            return 0
        simulate(u,{0x2f1830:record},lambda:start(u,0x2cc6b4,driver,mode))
        return seen,get(u,driver+0xb8,'I')
    assert get(u,flag,'I')==0
    for mode in (0,1,2,0):assert value(mode)==([0],1)
    assert value(3)==([2],3)
    u.reg_write(SP,STACK)
    u.reg_write(R,driver)
    def key(obj,*args):
        assert obj==driver
        return 6
    simulate(u,{0x1c4ce4:key},lambda:run(u,E+0x17451c,E+0x174520))
    assert get(u,flag,'I')==1 and u.reg_read(R)==6
    assert value(0)==([1],0) and value(2)==([1],2) and value(1)==([0],1)
    print("HP automatic flash requests blocked until flash key, manual choices intact")

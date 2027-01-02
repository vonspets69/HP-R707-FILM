def check(fw):
    from probe_analog_ui import machine,prepare,simulate,put,get,E,ROOT,start
    from probe_af_ae import R,SP,STACK,run
    u=machine(fw)
    prepare(u)
    controller=0x27000
    put(u,ROOT+0x1b0,'I',controller)
    put(u,ROOT+0x1a4,'I',0x24500)
    put(u,controller,'I',0x24500)
    put(u,controller+20,'I',0x27500)
    put(u,controller+0x3c,'I',0x27600)
    put(u,0x27600,'I',0)
    put(u,0x27504,'H',0)
    nodes=iter(range(0x28000,0x28028,8))
    u.reg_write(R+5,ROOT)
    u.reg_write(SP,STACK)
    simulate(u,{0x2ee50:lambda *_:next(nodes)},lambda:run(u,E+0x1a24b4,E+0x1a254c))
    def selected(offset):
        return get(u,get(u,controller+offset,'I'),'I')
    assert selected(28)==selected(36)==1
    calls=[]
    def driver(_,value,*args):
        calls.append(value)
        return 0
    def exercise():
        for i in range(2):
            put(u,0x24580,'I',0)
            u.reg_write(R+2,ROOT)
            u.reg_write(R,0x24500)
            u.reg_write(R+4,0x26000)
            put(u,0x26000,'I',ROOT)
            u.reg_write(SP,STACK)
            run(u,E+0x176620,E+0x176660)
            assert calls[-1]==selected(28)==get(u,0x24580,'I')==1
            for value in (6,0,2,3,1):
                start(u,0x1c4ce4,controller)
                assert calls[-1]==selected(28)==get(u,0x24580,'I')==value
            start(u,0x1c4dd0,controller,0)
            assert calls[-1]==selected(28)==0 and selected(36)==1
    simulate(u,{0x2cc6b4:driver,0x2cca78:lambda *_:0,0x2cca54:lambda *_:0},exercise)
    print("Both HP flash defaults Off, startup, native button cycle, manual Auto and restart OK")

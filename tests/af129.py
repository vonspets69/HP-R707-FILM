from probe_af_ae import machine,rank,fit,OBJ,RESULT,E,R,STACK,SP,put,get,start,run,check_af,check_ae

def check(fw,sym):
    u=machine(fw)
    check_af(u)
    check_ae(u)
    for k in ("roll","bins","opt","goal147"):
        u.mem_protect(sym[k]&~4095,4096,7)
    put(u,sym["roll"]+6,"B",1)
    for enabled in (0,1):
        put(u,sym["opt"]+2,"BB",enabled,enabled)
        for value in (8200,9000,9100,9200):
            u.reg_write(SP,STACK)
            u.reg_write(R,9000)
            u.reg_write(R+6,10)
            u.reg_write(R+8,value)
            put(u,STACK+0x90,"I",value)
            put(u,STACK+0x20,"H",9)
            run(u,E+0x2eabcc,E+0x2eabe8)
            assert get(u,STACK+0x20,"H")==9+int(value>=(9140 if enabled else 9000))
        for hi in (9,18):
            samples=[20000-200*(i-10)**2 if i%3==0 and abs(i-10)<=9 else 0 for i in range(24)]
            assert fit(u,samples,3)==(1,10,20000)
            rank(u,samples,1,3)
            put(u,OBJ+31,"B",1)
            put(u,OBJ+72,"H",sum(v>0 for v in samples))
            put(u,OBJ+0x6a,"hh",0,hi)
            put(u,RESULT,"hxxI",9,19800)
            ok=start(u,sym["recover_fit"]-E,OBJ,RESULT,RESULT+4)
            assert ok==int(not enabled or hi>=10),(hi,enabled,ok)
            assert get(u,RESULT,"h")==9+ok
    for mode in range(5):
        put(u,sym["opt"]+2,"B",mode)
        for val in (7900,9000,9500,9700,9800):
            u.reg_write(SP,STACK)
            u.reg_write(R+9,0)
            u.reg_write(R,8000)
            u.reg_write(R+1,val)
            u.reg_write(R+3,10000)
            put(u,STACK+0x94,"I",0)
            run(u,E+0x2eac18+12,E+0x2eac30)
            assert get(u,STACK+0x94,"I")==int(val<(9688 if mode==2 else 8000))
        for val in (9100,9200,9400):
            u.reg_write(SP,STACK)
            u.reg_write(R,9000)
            u.reg_write(R+6,10)
            u.reg_write(R+8,val)
            put(u,STACK+0x90,"I",val)
            put(u,STACK+0x20,"H",9)
            run(u,E+0x2eabcc,E+0x2eabe8)
            threshold={1:9140,4:9281}.get(mode,9000)
            assert get(u,STACK+0x20,"H")==9+int(val>=threshold)
        if mode==3:
            assert start(u,sym["recover_fit"]-E,OBJ,RESULT,RESULT+4)==0
    # Execute HP's actual decline logic and both peak updates. An eye
    # search must cross the weaker valley to reach the sharper peak.
    for target,expected in [(0,9),(128|(78<<16),12),(0,9)]:
        put(u,sym["goal147"],"I",target)
        put(u,sym["opt"]+2,"B",2)
        u.reg_write(SP,STACK)
        put(u,STACK+0x20,"H",9)
        put(u,STACK+0x70,"I",10000)
        put(u,STACK+0x7c,"I",9800)
        put(u,STACK+0x84,"I",3)
        put(u,STACK+0x88,"I",10000)
        put(u,STACK+0x94,"I",0)
        for pos,val in [(11,9400),(12,12500)]:
            u.reg_write(R,get(u,STACK+0x70,"I"))
            u.reg_write(R+6,pos)
            u.reg_write(R+8,val)
            put(u,STACK+0x90,"I",val)
            run(u,E+0x2eabcc,E+0x2eac30)
            if get(u,STACK+0x94,"I"):break
        assert get(u,STACK+0x20,"H")==expected
    print("Eye scan passes local peak, chooses sharper sample, Fast restored on release")
    put(u,sym["opt"]+1,"B",1)
    ptr=0x1100000
    u.mem_map(ptr,0x26000)
    u.mem_write(ptr,bytes([128,0])*38400+bytes([128,255])*38400)
    u.reg_write(SP,STACK)
    u.reg_write(R+4,OBJ)
    put(u,STACK+24,"III",ptr,320,240)
    u.emu_start(E+0x21ef60,E+0x21ef64,count=3000000)
    assert get(u,sym["bins"],"H")==9600 and get(u,sym["bins"]+62,"H")==9600
    print("AF Gate, fit recovery and UYVY sampling OK")

    import probe_af_ae as ae

    u=ae.machine(fw)
    for k in ["roll","opt"]: u.mem_protect(sym[k]&~4095,4096,7)
    u.mem_write(sym["roll"]+6,b"\1")
    ret=0x2cb4ac
    def capture(cpu,off,*args):
     cpu.reg_write(ae.SP,ae.STACK)
     cpu.reg_write(ae.LR,E+ret)
     for i,val in enumerate(args[:4]):cpu.reg_write(ae.R+i,val&0xffffffff)
     ae.put(cpu,ae.STACK,'I',args[4])
     ae.run(cpu,E+off,E+ret)
    old=ae.start
    ae.start=capture
    try:
     changed=0
     for z in range(7):
      for bv in range(-512,2049,64):
       for iso in [0,100,200,400]:
        u.mem_write(sym["opt"]+5,bytes([0]))
        ref=ae.exposure(u,z,bv,iso)
        u.mem_write(sym["opt"]+5,bytes([1]))
        actual=ae.exposure(u,z,bv,iso)
        if actual!=ref:
         assert not iso and actual[0]<ref[0] and ref[3]<actual[3]<=400
         changed+=1
     assert changed
     for ret in [0x2cb4ac,0x2cc8d4,0x2d2f38,0x2d5108,0x2f5560]:
      assert ae.exposure(u,0,-256)[3]==400
      assert ae.exposure(u,0,-256,100)[3]==100
     print("Auto ISO+ actual ARM",changed,"shorter / 287, 861 manual unchanged")
    finally:ae.start=old

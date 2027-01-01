def check(fw,sym):
    from check_v127 import Camera,OFF,put,get
    c=Camera(fw,sym,{})
    c.fire(OFF)
    w=0x26000;t=w+512;arr=t+128;row=arr+256
    def simulate():
     u=c.u
     put(u,t,"I",arr);put(u,t+32,"I",16)
     for i in range(16):put(u,arr+4*i,"I",row+i*8);put(u,row+i*8,"I",0)
     return u
    u=simulate()
    for tab in range(4):
     put(u,w+252,"II",tab,tab+5);put(u,w+264+tab*4,"I",t)
     c.invoke('nav_save',w)
     assert c.invoke('nav_row',t,tab)==tab+5
     put(u,row+(tab+5)*8,'B',1)
     assert c.invoke('nav_row',t,tab)==0xffffffff
     put(u,row+(tab+5)*8,'B',0)
    ids=[0x40,0x43,0x45,0x47,0x4b,0x67,0x68,0x69,0x6a,0x6d,0x6e,0x6f,*range(0x72,0x79)]
    for i,id in enumerate(ids):
     put(u,w+32,"H",id);put(u,w+126,"H",6)
     c.invoke("nav_choice",w,1+i%6)
    assert c.invoke("roll_load",0x40000005,1)
    c.reboot();c.fire(OFF);u=simulate()
    for tab in range(4):assert c.invoke('nav_row',t,tab)==tab+5
    for i,id in enumerate(ids):
     put(u,w+32,"H",id);put(u,w+124,"H",0)
     c.invoke('nav_list',w,arr)
     assert get(u,w+124,"H")==1+i%6
     put(u,w+124,"H",0);put(u,arr+4,"I",0)
     c.invoke('nav_list',w,arr)
     assert not get(u,w+124,"H")
     put(u,arr+4,"I",row+8)
    print(len(ids),"lists, four tabs, disabled, shortened, restart OK")

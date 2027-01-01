from probe_analog_ui import CONFIG,ROOT,prepare,put,get,start,simulate,ok,machine
def check(fw):
    u=machine(fw)
    prepare(u)
    def space(addr,*args):
        put(u,addr,'I',free)
        return 2
    for used,free,quality,expected in [(34,194379776,1217766,159),(35,193162010,1217766,158),(34,194379776,2000000,96),(34,400000,1217766,0)]:
        services={0x1c214c:space,0x1c2618:lambda *_:quality,0x1bcba4:ok,
                  0x2cab04:lambda *_:1024,0x1c2410:ok,0x1d3654:ok,
                  0x1d1df0:lambda *_:used}
        simulate(u,services,lambda:start(u,0x1c2290))
        pair=(get(u,CONFIG+0x34,'I'),get(u,CONFIG+0x88,'I'))
        assert pair==(used,expected),pair
    print('HP native card count and quality-based capacity, including full media OK')

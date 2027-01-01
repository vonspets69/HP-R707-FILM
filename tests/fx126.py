import check_v8 as v
from check_v126 import Camera, OFF
from films118 import pack, films
import struct


def check(fw, sym):
    path = rb"B:\FILMS.BIN"
    c = Camera(fw, sym, {path: pack()})
    c.fire(OFF)
    for i in range(8):
        assert c.invoke("load_card", i)
        assert bytes(c.u.mem_read(sym["film"], 48)) == pack()[48 * i : 48 * i + 48]
    c.card[path] = bytes(48)
    assert not c.invoke("load_card", 0)
    c.invoke("roll_load", 0x40000008, 1)
    c.reboot()
    c.fire(OFF)
    assert bytes(c.u.mem_read(sym["film"], 48)) == pack()[-48:]
    u = v.boot(fw)
    u.mem_write(sym["opt"]+1,bytes([0]))
    u.mem_write(sym["roll"] + 6, bytes([1]))
    for i, (name, base, strength, *fx) in enumerate(films):
        u.mem_write(v.E + v.STATE, bytes([base, strength, 0, 64]))
        u.mem_write(sym["film"], pack()[i * 48 : i * 48 + 48])
        results = [v.draw(u, p, v.CAST, v.STACK)[0] for p in ("main", "app4", "exif")]
        assert results[0] == results[1] == results[2]
        for curve in results[0][2]:
            assert min(curve) >= 0 and max(curve) <= 4095
        x = v.Image.Exif()
        x.load(v.exif(u))
        from check_analog_lcd import profiles
        assert x[270] == (profiles()[base][:7]+"/"+name)[:15]+" 50%", (x[270],base)
    for level in range(11):
        u.mem_write(sym["nav"]+8,bytes([1+level]))
        x=v.Image.Exif()
        x.load(v.exif(u))
        assert x[270].endswith(" "+str(10*level)+"%"),x[270]
    u.mem_write(sym["roll"],bytes([5]))
    u.mem_write(v.E+v.STATE,bytes([5,0,0,0]))
    for i in range(8):
        u.mem_write(sym["film"],pack()[i*48:i*48+48])
        for level in range(1,12):
            u.mem_write(sym["nav"]+8,bytes([level]))
            matrix,_,curves=v.draw(u,"main",v.CAST,v.STACK)[0]
            assert matrix[:3]==matrix[3:6]==matrix[6:]
            assert curves[0]==curves[1]==curves[2]
            if level==1:
                if i==0: neutral=curves
                assert neutral==curves
            if level==11:assert neutral!=curves
    u.mem_write(sym["nav"]+8,bytes([0]))
    u.mem_write(sym["roll"],bytes([6]))
    print("Acros neutral at all 88 recipe strengths")
    print("8 profiles, CRC failure, reboot, EXIF name and 3 tone paths OK")
    y = 0x1200100
    n = 2592 * 1952
    cb = y + n
    cr = cb + 2592
    u.mem_map(y - 256, 0xF00000)
    u.mem_write(y - 16, b"A" * 16 + bytes([128]) * (n * 3) + b"B" * 16)
    desc = 0x42500
    cfg = 0x43000
    v.words(u, cfg + 4, 0x44000)
    v.words(u, desc, y, cb, cr, 2592 + (5184 << 16), 5184, 2592, 1952)
    u.mem_write(sym["film"] + 9, bytes([1, 1, 1]))
    v.regs(u,r4=desc,r5=cfg)
    v.run(u,0x219170,0x219174,100000)
    assert u.mem_read(y,n*3)==bytes([128])*(n*3)
    u.mem_write(sym["opt"]+4,b"\x01")
    u.mem_write(y + 80 * 2592 + 80, bytes([250]))
    u.mem_write(cb + 100 * 5184 + 100, bytes([200]))
    v.regs(u, r4=desc, r5=cfg)
    v.run(u, 0x219170, 0x219174, 400000000)
    assert u.mem_read(y, 1)[0] == 16
    assert u.mem_read(y + 100 * 2592 + 100, 1)[0] == 112
    assert u.mem_read(cr + 80 * 5184 + 81, 1)[0] > 128
    assert (
        u.mem_read(y - 16, 16) == b"A" * 16 and u.mem_read(y + n * 3, 16) == b"B" * 16
    )
    u.mem_write(sym["film"]+9,bytes([0,0,6]))
    u.mem_write(y+1000*2592+1500,bytes([180]))
    v.regs(u,r4=desc,r5=cfg)
    v.run(u,0x219170,0x219174,500000000)
    assert u.mem_read(y+1000*2592+1500,1)[0]>180
    assert u.mem_read(y+1000*2592+100,1)[0]>128
    assert u.mem_read(cr+1000*5184+100,1)[0]>128
    assert u.mem_read(y-16,16)==b"A"*16 and u.mem_read(y+n*3,16)==b"B"*16
    import random
    raw=random.Random(707).randbytes(n)
    u.mem_write(y,raw)
    u.mem_write(cb,bytes([128])*(2*n))
    u.mem_write(sym["film"]+9,bytes([0,0,2]))
    v.regs(u,r4=desc,r5=cfg)
    v.run(u,0x219170,0x219174,40000000)
    expected=bytearray(raw)
    chroma=bytearray([128])*(2*n)
    for x in range(512):
        f=(512-x)**2>>12
        for row in range(1952):
            i=row*2592+x
            expected[i]+=((255-expected[i])*f)>>7
            chroma[row*5184+2592+x]+=(127*f)>>8
    assert u.mem_read(y,n)==expected and u.mem_read(cb,n*2)==chroma
    print("Light Leak all three planes bit exact under 40M instructions")
    u.mem_write(y,raw)
    u.mem_write(sym["film"]+9,bytes([0,0,4]))
    u.mem_write(sym["opt"]+1,bytes([1]))
    v.regs(u,r4=desc,r5=cfg)
    v.run(u,0x219170,0x219174,100000000)
    assert sum(struct.unpack("<32H",u.mem_read(sym["bins"],64)))==len(raw[::263])
    expected=bytearray(raw)
    for row in range(13,1939):
        for i in range(row*2592+13,row*2592+2579):
            avg=(expected[i-12]+expected[i+12]+expected[i-31104]+expected[i+31104])>>2
            t=expected[i]+((expected[i]-avg)>>2)
            expected[i]=max(0,min(255,t))
    assert u.mem_read(y,n)==expected
    print("Full luma histogram and clarity match all 5059584 pixels")
    print("Light leak and clarity OK")
    print("5MP border, chrome, red halo and guard bytes OK")

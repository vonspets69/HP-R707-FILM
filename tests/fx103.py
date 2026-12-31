import check_v8 as v
from check_v103 import Camera, OFF
from films10 import pack, films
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
        assert x[270] == name, (x[270], name)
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
    print("Light leak and clarity OK")
    print("5MP border, chrome, red halo and guard bytes OK")

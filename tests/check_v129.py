"""Test continuous numbering and zero extra card I/O before capture."""

import sys
import check_v9_roll as model
from build_v129 import assemble, digest
from check_v9_roll import Bench, OFF, TOKEN, get, put, E, R, PC, LR, UC_HOOK_CODE

model.SLOTS = tuple(x.replace(b"R93", b"R94") for x in model.SLOTS)
model.LOG = model.LOG.replace(b"R93", b"R96")


class Camera(Bench):
    def reboot(self):
        self.sym=dict(self.sym,jpg=self.sym["flights"],token=self.sym["flights"],final=self.sym["flights"])
        super().reboot()
        if 'diag' in self.sym:
            self.u.mem_protect(self.sym['diag']&~4095,8192,7)
        self.u.mem_protect(0x8048000,0x3000,7)
        for k in ("flights","bank","waiting","apply_sd","nav","remember_cursor","queued", "draft", "digital", "failed", "film", "quick_request","shooting","opt","bins"):
            self.u.mem_protect(self.sym[k] & ~4095, 4096, 7)

        def space(u, *args):
            put(u, u.reg_read(R + 1), "I", 1254 * 100)
            u.reg_write(R, 0)
            u.reg_write(PC, u.reg_read(LR))

        self.u.hook_add(UC_HOOK_CODE, space, None, E + 0x1D21AC, E + 0x1D21AC)

    def file_open(self, path, mode, *args):
        name = self.cstr(path)
        if name in (rb"B:\R129LOG.BIN",rb"B:\R141WAIT.BIN"):
            if self.fail=="telemetry":return -1
            if mode==0x101:self.card.setdefault(name,b"")
            if name not in self.card:return -1
            self.stream=name,mode
            self.pos=0
            return 12
        if name in (rb"B:\FILMS.BIN",rb"B:\FAV6.TXT"):
            assert mode == 0
            if name not in self.card:
                return -1
            self.stream = name, 0
            self.pos = 0
            return 12
        return super().file_open(path, mode, *args)

    def write(self, buf, count):
        if self.stream[0]==rb"B:\R141WAIT.BIN":
            assert count==1024
            path=self.stream[0]
            raw=bytes(self.u.mem_read(buf,count))
            self.card[path]=self.card[path][:self.pos]+raw+self.card[path][self.pos+count:]
            return count
        if self.stream[0]==rb"B:\R129LOG.BIN":
            import zlib,struct
            path=self.stream[0]
            raw=bytes(self.u.mem_read(buf,count))
            assert count==512 and raw[:4]==b'R129' and zlib.crc32(raw[:508])==struct.unpack_from('<I',raw,508)[0]
            self.card[path]=self.card[path][:self.pos]+raw+self.card[path][self.pos+512:]
            return count
        if self.stream[0] == model.LOG:
            data = bytes(self.u.mem_read(buf, count))
            assert data.startswith(b"R96 ") and count == 48
            self.card[model.LOG] += data
            return count
        return super().write(buf, count)


def check(fw, sym):
    c = Camera(fw, sym)
    c.fire(OFF)

    def direct():
        u = c.u
        head, node = 0x27000, 0x27100
        put(u, head + 20, "I", node)
        put(u, node, "I", 0)

        def advance(cpu, pc, *args):
            n = int(pc == E + 0x1C4AD4)
            put(cpu, node, "I", n)
            cpu.reg_write(R, n)
            cpu.reg_write(PC, cpu.reg_read(LR))

        for pc in (0x1C4AD4, 0x1C4BD4):
            u.hook_add(UC_HOOK_CODE, advance, None, E + pc, E + pc)
        import struct
        offset=struct.unpack_from("<I",fw,0x14591c)[0]-E
        assert fw[offset:offset+16]==b"Camera Mode Btn\0"
        for key in (0x2800003b,0x2000003b):
            assert c.fire(key)==key
        assert c.invoke(0x1745C0,head)==0 and c.state()[3]
        before=c.state()
        for key in (0x2800003b,0x2800003b,0x2000003b):
            assert not c.fire(key)
        for key in (0x1745C0,0x174604):
            assert c.invoke(key,head)==0 and c.state()==before
        assert c.invoke("roll_mode",0)
        put(u,node,"I",1)
        assert c.invoke(0x174604,head)==0 and c.state()[3]

    direct()
    favorites=rb"B:\FAV6.TXT"
    for src,want in [(b"010203040505",bytes(6)),(b"010203040529",bytes(6)),(b"01020304051!",bytes(6)),(b"020115161718",bytes([1,0,13,14,15,16]))]:
        c.card[favorites]=src
        c.u.mem_write(0x27080,bytes(6))
        c.invoke("read_favorites",0x27080)
        assert c.u.mem_read(0x27080,6)==want
    del c.card[favorites]
    print("Favorites, duplicate, malformed and out-of-range controls OK")
    assert c.fire(0x10000050,0x10000010)==0x10000050
    assert get(c.u,model.EVENT+4,"I")==0x10000010
    assert not get(c.u,sym["pending"],"I")
    live = 0x10000020
    assert c.fire(live) == live
    for key in (0x245584, 0x2565B4):
        address = c.invoke(key, 10, 0, 0, 0xFFFFFFFF)
        assert address == sym["analog_title"]
        assert (
            bytes(c.u.mem_read(address, 42)).decode("utf-16le").rstrip(chr(0))
            == "FUJIFILM Analog Mode"
        )
    c.invoke("analog_feedback")
    assert not c.queued
    assert c.fire(OFF) == OFF
    c.invoke("analog_dark")
    c.invoke("analog_feedback")
    stale = c.queued.pop()
    assert c.fire(live) == live
    c.event = stale
    c.invoke(0x1BCF64, model.ROOT, model.EVENT)
    assert not get(c.u, model.EVENT, "I") and not get(c.u, sym["show"], "I")
    print("Live View survives, stale counter rejected, both mode names verified")
    for early in (0,1):
        c.fire(live)
        c.queued.clear()
        if early:c.invoke("analog_dark")
        assert not c.queued
        c.fire(OFF)
        if not early:c.invoke("analog_dark")
        assert len(c.queued)==1
        c.event=c.queued.pop()
        c.invoke(0x1BCF64, model.ROOT, model.EVENT)
        assert get(c.u,sym["show"],"I")
        c.fire(OFF)
        c.invoke("analog_dark")
        assert c.fire(0x28000006)==0x10000060
        assert get(c.u,model.EVENT+4,"I")==0xb3
        c.fire(0x20000006)
        assert len(c.queued)==1 and c.queued.pop()[0]==0x100000bf
    c.fire(live)
    print("Counter auto and Share in both OFF/dark orders OK")
    # No dark callback. Re-enter OFF from each normal UI location.
    for source in (live,0x10000050,0x10000060):
        c.fire(source)
        c.queued.clear()
        c.fire(OFF)
        c.fire(OFF)
        assert len(c.queued)==1
        c.event=c.queued.pop()
        c.invoke(0x1BCF64, model.ROOT, model.EVENT)
        assert get(c.u,sym["show"],"I")
        c.fire(source)
        assert not get(c.u,sym["show"],"I")
    c.fire(OFF)
    stale=c.queued.pop()
    assert c.invoke("roll_mode",0)
    c.event=stale
    c.invoke(0x1BCF64, model.ROOT, model.EVENT)
    assert not get(c.u,model.EVENT,"I")
    c.fire(OFF)
    c.invoke("analog_dark")
    c.invoke("analog_feedback")
    assert not c.queued and not get(c.u,sym["show"],"I")
    assert c.invoke("roll_mode",1)
    c.fire(live)
    print("Counter gating, duplicate OFF and queued Mode Off cancellation OK")
    for n in range(1, 258):
        if n == 2:
            assert c.fire(live) == live
        history = len(c.history)
        c.start_capture()
        assert len(c.history) == history
        c.clock += 120
        c.fire(0x40002040)
        c.clock += 600
        c.jpeg()
        c.fire(0x4000C000, TOKEN)
        c.fire(0x4000C000, TOKEN)
        import struct
        log=c.card[rb"B:\R129LOG.BIN"]
        assert len(log)==512*min(n,32)
        assert sorted(struct.unpack_from('<I',log,i+8)[0] for i in range(0,len(log),512))==list(range(max(1,n-31),n+1))
        assert model.LOG not in c.card
        import struct

        last = max(
            (c.card[path][-512:] for path in model.SLOTS),
            key=lambda p: struct.unpack_from("<I", p, 4)[0],
        )
        hz, s2, start, image, paint, writer, close, end = struct.unpack_from(
            "<8I", last, 76
        )
        assert (
            hz == 1000
            and image - s2 == 120
            and end - image == 600
            and writer == close == end
        )
        if n == 2:
            assert not get(c.u, sym["pending"], "I")
            assert c.fire(live) == live
            assert not get(c.u, sym["show"], "I")
            assert c.fire(OFF) == OFF
        if n in (12, 24, 255, 256):
            c.reboot()
            c.fire(OFF)
        assert get(c.u, sym["roll"] + 8, "I") == n, (n, c.state())
        assert get(c.u, sym["roll"]+12, "I") == 1254
    assert c.invoke("roll_mode", 0) and c.invoke("roll_mode", 1)
    c.start_capture()
    c.invoke("toggle_mode")
    assert c.state()[3]
    c.jpeg()
    c.fire(0x4000C000, TOKEN)
    assert not c.state()[3]
    c.invoke("toggle_mode")
    assert c.state()[3] and get(c.u, sym["roll"] + 8, "I") == 258
    c.start_capture()
    original=c.photo_write
    calls=[]
    def delay(cpu,pc,*args):
        c.clock+=7
        calls.append(pc)
    c.u.hook_add(UC_HOOK_CODE,delay,None,E+0x1d53a4,E+0x1d53a4)
    c.jpeg()
    c.fire(0x4000C000,TOKEN)
    rec=max((c.card[path][-512:] for path in model.SLOTS),key=lambda p:struct.unpack_from("<I",p,4)[0])
    assert calls and struct.unpack_from("<II",rec,116)==(7*len(calls),1254),(len(calls),struct.unpack_from("<II",rec,116))
    first,last,closing=struct.unpack_from("<3I",rec,188)
    assert first and last-first==7*len(calls) and closing>=last,(first,last,closing)
    print("Measured FileManager writes, first/last, close and JPEG bytes OK")
    print("257 shots, 4 restarts, JPEG average, no pre-shot SD calls OK")


if __name__ == "__main__":
    fw, sym = assemble(sys.argv[1])
    print(digest(fw))
    check(fw, sym)

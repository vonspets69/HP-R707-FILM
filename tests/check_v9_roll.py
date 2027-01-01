"""Exercise the actual ARM hooks against an in-memory SD model.

The HP JPEG writer close path, FileManager, rename and lookup, callback and
roll overlay are original ARM code. The operating system, card, event dequeue,
and CSI/DSP are stubs. No physical SD access or application startup is tested.
"""

import struct
import sys
from zlib import crc32

from probe_af_ae import LR, PC, SP, STACK, STOP, E, R, get, put
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from v9_roll import HOOKS

SLOTS = (rb"B:\R93FILMA.DAT", rb"B:\R93FILMB.DAT")
LOG = rb"B:\R93LOG.TXT"
OLD = rb"B:\DCIM\100HP707\HPIM1234.JPG"
NEW = rb"B:\DCIM\100HP707\H1231234.JPG"
SOI = b"\xff\xd8"
BODY = bytes(range(250)) * 5 + b"\xff\xd9"
CURRENT, GEN, WRITER, BLOCK, MANAGER = 0x809CD28, 0x10000, 0x12000, 0x1B000, 0x1C000
TOKEN, DETAIL, NUM, ROOT, EVENT, STREAM = (
    0x1D000,
    0x1E000,
    0x1F000,
    0x20000,
    0x21000,
    0x22000,
)
EMPTY, READY, SAVING, END, CHECK = range(5)
OFF, PRESS, RELEASE, STILL, SKIP = (
    0x10000010,
    0x28000002,
    0x20000002,
    0x10000040,
    0x10000042,
)


class Bench:
    def __init__(self, fw, sym, card=None):
        self.sym = sym
        self.card = {} if card is None else card
        self.history = []
        self.stream = None
        self.fail = None
        self.append = "at_open"
        self.event = None
        self.clock = 1001
        self.queued = []
        self.fw = fw
        self.reboot()

    def reboot(self):
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.mem_map(0x8000000, 0x370000, 5)
        u.mem_write(0x8000000, self.fw[0x2838:0x560EC] + self.fw[0x56238:0x348A10])
        u.mem_map(0x10000, 0x21000, 3)
        u.mem_protect(0x834A000, 0x1D000, 3)
        u.mem_protect(CURRENT & ~4095, 4096, 3)
        u.mem_protect((E + 0x142518) & ~4095, 4096, 3)
        # Overlay state and code can share the same 4 KiB RAM page.
        for key in [
            "opened",
            "head",
            "jpg",
            "token",
            "roll",
            "final",
            "pending",
            "show",
            "epoch",
        ]:
            u.mem_protect(self.sym[key] & ~4095, 4096, 7)
        put(u, 0x834D274, "I", ROOT)
        put(u, 0x834D288, "I", ROOT)
        stubs = {
            0x33464: self.open,
            0x32EC0: self.close,
            0x1B70D8: self.read,
            0x15E64: self.file_read,
            0x15F34: self.file_seek,
            0x1BD420: self.dequeue,
            0x28200: lambda *_: getattr(self, "tick_rate", 1000),
            0x2F1C: lambda *_: self.clock,
            0x1C5E00: self.post,
            0x1C5EDC: self.post,
            0x15ECC: self.photo_write,
            0x16008: self.photo_close,
            0x160A8: self.rename,
            0x15DCC: self.file_open,
            0x15FA0: self.query,
            0x32ADC: lambda *_: 12345678,
            0x15924: lambda *_: NUM + 4,
        }
        for off in [
            0x43F8,
            0x4430,
            0x1D396C,
            0x1AACD0,
            0x1BCAFC,
            0x1BCA3C,
            0x2EDD8,
            0x1D0CB8,
            0x1D4628,
        ]:
            stubs[off] = lambda *_: 0

        def intercept(cpu, pc, n, callback):
            res = callback(*[cpu.reg_read(R + i) for i in range(4)])
            cpu.reg_write(R, res & 0xFFFFFFFF)
            cpu.reg_write(PC, cpu.reg_read(LR))

        for off, callback in stubs.items():
            u.hook_add(UC_HOOK_CODE, intercept, callback, E + off, E + off)

    def invoke(self, entry, *args, end=None):
        u = self.u
        u.reg_write(SP, STACK)
        u.reg_write(LR, STOP)
        u.mem_write(STACK, bytes(96))
        for i, v in enumerate(args):
            if i < 4:
                u.reg_write(R + i, v)
            else:
                put(u, STACK + (i - 4) * 4, "I", v)
        if isinstance(entry, str):
            begin = self.sym[entry]
            stop = STOP
        else:
            begin = E + entry
            stop = E + (entry + 4 if end is None else end)
        try:
            u.emu_start(begin, stop, count=2_000_000)
            assert u.reg_read(PC) == stop and u.reg_read(SP) == STACK
        except Exception:
            print(entry, "PC/LR", hex(u.reg_read(PC) - E), hex(u.reg_read(LR) - E))
            raise
        return u.reg_read(R)

    def cstr(self, ptr):
        return bytes(self.u.mem_read(ptr, 48)).split(b"\0", 1)[0]

    def open(self, path, mode, *_):
        assert self.stream is None
        name, access = self.cstr(path), self.cstr(mode)
        self.history.append((name, access))
        assert access == b"rb" and name not in SLOTS
        if name not in self.card:
            return 0
        self.stream = name, access
        self.pos = 0
        put(self.u, STREAM, "4I", 0, 0, 0, 0x20000007)
        return STREAM

    def read(self, buf, stride, count, stream):
        assert stream == STREAM and stride == 1
        name, access = self.stream
        assert access == b"rb"
        data = self.card[name][self.pos : self.pos + count]
        if not data:
            fail = self.fail == "read" and name not in SLOTS
            put(self.u, STREAM + 12, "I", 0x08000000 if fail else 0x04000000)
        else:
            self.u.mem_write(buf, data)
        self.pos += len(data)
        return len(data)

    def file_open(self, path, mode, _, unused):
        name = self.cstr(path)
        if name not in (*SLOTS, LOG):
            return 7
        assert self.stream is None and mode in (0, 1, 0x101)
        self.history.append((name, mode))
        if name == LOG and self.fail == "log_open":
            return -1
        if name != LOG and mode and self.fail == "open":
            return -1
        if mode == 0x101:
            assert name not in self.card
            self.card[name] = b""
        if name not in self.card:
            return -1
        self.stream = name, mode
        self.pos = len(self.card[name]) if mode and self.append else 0
        return 12

    def file_seek(self, fd, offset, whence, _):
        assert fd == 12 and whence in (0, 1, 2)
        name, mode = self.stream
        if self.fail == "seek" and name != LOG and mode == 1:
            return -1
        self.pos = (0, self.pos, len(self.card[name]))[whence] + offset
        return self.pos

    def file_read(self, fd, buf, count, _):
        assert fd == 12 and self.stream[1] == 0
        if self.fail == "verify" and self.stream[0] != LOG and self.card:
            return -1
        data = self.card[self.stream[0]][self.pos : self.pos + count]
        if data:
            self.u.mem_write(buf, data)
        self.pos += len(data)
        return len(data)

    def write(self, buf, count):
        name, access = self.stream
        assert access in (1, 0x101)
        data = bytes(self.u.mem_read(buf, count))
        if name == LOG:
            assert self.pos == len(self.card[name]) and count == 48
            assert data.startswith(b"R93 ") and data.endswith(b"\r\n")
            self.card[name] += data
            return count
        assert count == 512 and name in SLOTS and self.pos >= 0
        assert data[:4] == b"R9A2"
        assert crc32(data[:-4]) == struct.unpack_from("<I", data, 508)[0]
        if self.fail == "short":
            self.card[name] = data[:10] + self.card[name][10:]
            return 10
        if self.fail == "commit" and data[19] == READY:
            return 0
        pos = len(self.card[name]) if self.append == "forced" else self.pos
        self.card[name] = self.card[name][:pos] + data + self.card[name][pos + count :]
        return count

    def close(self, stream, *_):
        assert stream == STREAM
        name, _ = self.stream
        self.stream = None
        return -1 if self.fail == "read_close" and name not in SLOTS else 0

    def photo_write(self, fd, ptr, n, *_):
        if fd == 12:
            return self.write(ptr, n)
        assert fd == 9
        self.card[OLD] += bytes(self.u.mem_read(ptr, n))
        return n

    def photo_close(self, fd, *_):
        if fd == 12:
            name, access = self.stream
            self.stream = None
            return -1 if name != LOG and access and self.fail == "sector_close" else 0
        assert fd in (7, 9)
        return -1 if fd == 9 and self.fail == "close" else 0

    def rename(self, old, new, *_):
        assert (self.cstr(old), self.cstr(new)) == (OLD, NEW)
        if self.fail == "rename":
            return -1
        self.card[NEW] = self.card.pop(OLD)
        return 0

    def query(self, fd, op, buf, *_):
        assert fd == 7 and op == 0xF11E2004
        name = b"B:" + self.cstr(get(self.u, buf, "I"))
        if name not in self.card or self.fail == "lookup":
            return -1
        n = len(self.card[name]) + (self.fail == "size")
        put(self.u, buf + 4, "8I", 0x20, n, 2026, 1, 2, 3, 4, 5)
        return 0

    def post(self, queue, event, *_):
        assert queue == ROOT + 0x144
        self.queued.append(struct.unpack("<4I", self.u.mem_read(event, 16)))
        return 0

    def dequeue(self, app, event, *_):
        assert app == ROOT
        put(self.u, event, "4I", *self.event)
        return 0

    def fire(self, code, param=0):
        self.event = code, param, 0, 0
        self.invoke(0x1BCF64, ROOT, EVENT)
        return get(self.u, EVENT, "I")

    def state(self):
        return struct.unpack("<I4B", self.u.mem_read(self.sym["roll"], 8))

    def start_capture(self):
        assert self.fire(PRESS) == PRESS and self.fire(SKIP) == SKIP
        assert self.fire(STILL) == STILL
        assert self.fire(PRESS) == self.fire(STILL) == 0
        assert self.fire(RELEASE) == RELEASE
        assert self.state()[-1] == SAVING

    def jpeg(self, rename=False):
        u = self.u
        self.queued.clear()
        self.card[OLD] = b""
        u.mem_write(GEN, bytes(0x10000))
        put(u, GEN + 0xA9C, "I", TOKEN)
        put(u, WRITER + 8, "I", 0xFFFFFFFF)
        put(u, 0x834D6E0, "4I", 1, 0, 9, TOKEN)
        put(u, 0x834D57C, "I", 1)
        put(u, TOKEN, "4I", 0x48506870, 0, DETAIL, 1)
        u.mem_write(TOKEN + 0x14, OLD + b"\0")
        put(u, DETAIL + 4, "I", 1234)
        if rename:
            put(u, DETAIL + 0x28, "I", NUM)
            put(u, NUM, "H", 123)
        self.invoke(0x198090, GEN, E + 0x1C3674)
        assert get(u, GEN + 0xAC4, "I") == E + 0x1C3674
        assert self.invoke(0x2189C4, WRITER, MANAGER, GEN + 0xA9C, 0, 0, 0) == 0
        u.mem_write(BLOCK, SOI)
        assert self.invoke(0x1F3544, MANAGER, TOKEN, BLOCK, 2) == 0
        u.mem_write(BLOCK, BODY)
        for i, v in enumerate([GEN, WRITER, 0, 0, 0, 0, STACK + 0x20], start=4):
            u.reg_write(R + i, v)
        u.mem_write(STACK, bytes(96))
        u.reg_write(SP, STACK)
        put(u, STACK + 0x20, "IIB", len(BODY), BLOCK, 1)
        u.emu_start(E + 0x218CC4, E + 0x218D64, count=2_000_000)
        assert u.reg_read(PC) == E + 0x218D64
        assert self.queued == [(0x4000C000, TOKEN, 0, 0)]
        return NEW if rename else OLD


def check(fw, sym):
    for pc, (_, name) in HOOKS.items():
        op = struct.unpack_from("<I", fw, pc)[0]
        assert op >> 24 == 0xEB
        assert E + pc + 8 + (((op & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4 == sym[name]
    d = Bench(fw, sym)
    assert d.fire(OFF) == OFF and d.state()[-1] == EMPTY
    for bad in (0, 2, 16, 0x20000006, 0x00030006, 0x0C000006):
        assert not d.invoke("roll_load", bad, 12)
    assert not d.invoke("roll_load", 6, 18)
    for length in (12, 24):
        recipe = 0x41010106
        assert d.invoke("roll_load", recipe, length)
        assert not d.invoke("roll_load", recipe, length)
        for i in range(length):
            assert d.invoke("roll_mode", 0)
            assert d.fire(STILL) == STILL and d.state()[-1] == READY
            d.reboot()
            assert d.fire(OFF) == OFF
            assert d.state() == (recipe, length, i, 0, READY)
            assert d.invoke("roll_mode", 1)
            assert get(d.u, CURRENT, "I") == recipe
            for mode in (0x41, 0x45, 0x46, 0x47, 0x48, 0x49):
                assert d.fire(0x10000000 + mode) == 0
            d.start_capture()
            assert not d.invoke("roll_rewind")
            assert not d.invoke("roll_mode", 0)
            name = d.jpeg(bool(i & 1))
            assert d.card[name] == SOI + BODY
            d.fire(0x4000C000, TOKEN + 4)
            assert d.state()[-1] == SAVING
            d.fire(0x4000C000, TOKEN)
            d.fire(0x4000C000, TOKEN)
            assert (name, b"rb") not in d.history
            expect = recipe, length, i + 1, 1, (END if i + 1 == length else READY)
            assert d.state() == expect, (d.state(), expect)
            d.reboot()
            d.fire(OFF)
            assert d.state() == expect
        assert d.fire(PRESS) == d.fire(STILL) == d.fire(SKIP) == 0
        assert d.fire(RELEASE) == RELEASE
        assert d.invoke("roll_rewind")
        assert d.state()[-1] == EMPTY
    assert d.invoke("roll_load", 6, 12)
    saved = d.card.copy()
    d.start_capture()
    d.reboot()
    d.fire(OFF)
    assert d.state()[-1] == CHECK and d.fire(PRESS) == 0
    assert d.invoke("roll_rewind")
    failures = [
        "close",
        "rename",
        "lookup",
        "size",
        "read",
        "read_close",
        "changed",
        "truncated",
        "surplus",
        "swap",
        "commit",
    ]
    for fault in failures:
        d = Bench(fw, sym, saved.copy())
        d.fire(OFF)
        d.start_capture()
        d.fail = fault
        path = d.jpeg(rename=True)
        recovery = fault in ("read", "read_close", "changed", "truncated", "surplus")
        if recovery:
            d.fail = "commit"
            d.fire(0x4000C000, TOKEN)
            assert d.state()[-1] == CHECK
            d.reboot()
            d.fail = fault
        if fault == "changed":
            d.card[path] = b"!" + d.card[path][1:]
        if fault == "truncated":
            d.card[path] = d.card[path][:-1]
        if fault == "surplus":
            d.card[path] += b"!"
        if fault == "swap":
            d.card.pop(SLOTS[0])
        d.fire(OFF if recovery else 0x4000C000, TOKEN)
        assert d.state()[-1] == CHECK and d.fire(STILL) == 0, (fault, d.state())
        if fault == "commit":
            d.fail = None
            d.reboot()
            d.fire(OFF)
            assert d.state() == (6, 12, 1, 1, READY)
            d.reboot()
            d.fire(OFF)
            assert d.state() == (6, 12, 1, 1, READY)
    for fault in ("sector_close", "short"):
        d = Bench(fw, sym, saved.copy())
        d.fire(OFF)
        d.fail = fault
        assert d.fire(STILL) == 0 and d.state()[-1] == CHECK
    for fault, code in (
        ("open", 1),
        ("short", 2),
        ("sector_close", 3),
        ("verify", 4),
        ("commit", 2),
    ):
        d = Bench(fw, sym)
        d.fire(OFF)
        previous = get(d.u, CURRENT, "I")
        d.fail = fault
        assert not d.invoke("roll_load", 0x40000006, 24)
        assert d.state() == (0, 0, 0, 0, EMPTY), (fault, d.state())
        assert get(d.u, CURRENT, "I") == previous and d.fire(PRESS) == PRESS
        assert get(d.u, sym["roll_error"], "B") == code
        if fault in ("open", "commit", "sector_close", "verify"):
            d.fail = None
            assert d.invoke("roll_load", 0x40000006, 24), fault
    # A previous build can leave an intact, active, zero-shot 24-frame
    # roll. Loading v9.1 must not adopt or modify those records.
    old = {}
    for seq, name in enumerate((rb"B:\R9FILMA.DAT", rb"B:\R9FILMB.DAT")):
        body = struct.pack(
            "<4sIII4B", b"R9A2", seq, 123, 0x40000006, 24, 0, 1, 1
        ).ljust(508, b"\0")
        old[name] = body + struct.pack("<I", crc32(body))
    d = Bench(fw, sym, old.copy())
    d.fire(OFF)
    assert d.state()[-1] == EMPTY
    assert d.invoke("roll_load", 0x40000006, 24)
    assert d.invoke("roll_rewind")
    d.reboot()
    d.fire(OFF)
    assert d.state()[-1] == EMPTY
    assert all(d.card[k] == v for k, v in old.items())
    for mode in (False, "at_open", "forced"):
        d = Bench(fw, sym)
        d.append = mode
        d.fire(OFF)
        assert d.invoke("roll_load", 0x40000006, 12)
        assert len(d.card[SLOTS[0]]) == (1024 if mode == "forced" else 512)
        assert len(d.card[SLOTS[1]]) == 512
        d.invoke("roll_menu_trace")
        d.reboot()
        d.fire(OFF)
        assert d.state() == (0x40000006, 12, 0, 1, READY)
        d.start_capture()
        d.jpeg()
        d.fire(0x4000C000, TOKEN)
        d.reboot()
        d.fire(OFF)
        assert d.state() == (0x40000006, 12, 1, 1, READY)
        assert [x.split()[1] for x in d.card[LOG].splitlines()] == [
            b"MODE",
            b"SHOT",
            b"JPEG",
        ]
        d.card[SLOTS[0]] += b"partial"
        d.reboot()
        assert not d.invoke("roll_open")
        assert d.state()[-1] == EMPTY
        d.invoke("roll_menu_trace")
        assert d.card[LOG].splitlines()[-1].split()[1] == b"PAIR"
    d = Bench(fw, sym)
    d.append = "forced"
    assert d.invoke("roll_load", 0x40000006, 12)
    # A has a valid initial record and a broken second record. No fallback.
    d.card[SLOTS[0]] = d.card[SLOTS[0]][:-1] + bytes([d.card[SLOTS[0]][-1] ^ 1])
    d.reboot()
    assert not d.invoke("roll_open") and d.state()[-1] == EMPTY
    for error, tag in (
        ("open", b"OPEN"),
        ("short", b"WRIT"),
        ("sector_close", b"CLOS"),
        ("verify", b"VRFY"),
        ("seek", b"SEEK"),
    ):
        d = Bench(fw, sym)
        d.fail = error
        assert not d.invoke("roll_load", 6, 12)
        d.invoke("roll_menu_trace")
        assert d.card[LOG].split()[1] == tag, (error, d.card[LOG])
        assert d.card[LOG].split()[4] == (
            b"0000000A" if error == "short" else b"FFFFFFFF"
        )
    for other in (b"unrelated", b"R93 " + bytes(49148)):
        d = Bench(fw, sym, {LOG: other})
        assert d.invoke("roll_load", 6, 12)
        d.invoke("roll_menu_trace")
        assert d.card[LOG] == other
    d = Bench(fw, sym)
    d.fail = "log_open"
    assert d.invoke("roll_load", 6, 12)
    d.invoke("roll_menu_trace")
    assert LOG not in d.card and d.state()[-1] == READY
    d.start_capture()
    d.jpeg()
    d.fire(0x4000C000, TOKEN)
    assert LOG not in d.card and d.state() == (6, 12, 1, 1, READY)
    print(
        "Record overwrite, append-on-open, forced append, restart, torn tail and bounded log OK"
    )
    d = Bench(fw, sym, {SLOTS[0]: b"unrelated"})
    assert not d.invoke("roll_load", 6, 12)
    assert d.card == {SLOTS[0]: b"unrelated"}
    print(
        "ARM journal: both rolls, 36 verified writes, resume after each frame, "
        "rename, duplicate/wrong token, end lock, reset and recovery, 13 capture and 5 load fault cases OK"
    )
    return {
        "frames": 36,
        "rolls": [12, 24],
        "faults": len(failures) + 2,
        "load_faults": 5,
        "journal_position": ["overwrite", "append_on_open", "forced_append"],
        "diagnostics": [
            "OPEN",
            "WRIT",
            "CLOS",
            "VRFY",
            "PAIR",
            "SEEK",
            "MODE",
            "SHOW",
            "SHOT",
            "JPEG",
        ],
    }


if __name__ == "__main__":
    from build_v9 import assemble

    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Supply FILM v8.2 and compile the v9 overlay first.")
    check(*assemble(sys.argv[1]))

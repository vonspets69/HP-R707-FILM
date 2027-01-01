"""Exercise HP's actual UI queue and review paths. No firmware or device writes."""

from probe_af_ae import SP, STACK, E, R, get, machine, put, run, start
from probe_analog_display import words
from probe_analog_io import ok, simulate
from probe_analog_ui import (
    ERROR,
    EVENT,
    OFF,
    OFF_ID,
    OSD,
    PRESS,
    RELEASE,
    ROOT,
    STATE,
    STATUS,
    STATUS_ID,
    prepare,
)

STILL, REVIEW = 0x197128, 0x1981E8
S1, S2, IR = 0x10000030, 0x10000042, 0x1000004F
IMAGE, TIMEOUT, DONE = 0x40002040, 0x40003040, 0x40006000
FLAGS, ACTIVE = 0x834AA88, 0x834D27C
CAP, REGION, SRC, META, BUF, COPY, QDATA = (
    0x20000,
    0x21000,
    0x22000,
    0x23000,
    0x29000,
    0x2A000,
    0x27000,
)
Q = ROOT + 0x144


def check(fw, sym):
    from hashlib import sha256

    from probe_af_ae import IMAGES

    IMAGES[sha256(fw).hexdigest()] = "v9 linked review"
    u = machine(fw)
    prepare(u)
    for name in ["roll", "pending", "show", "epoch", "display_off"]:
        u.mem_protect(sym[name] & ~4095, 4096, 7)

    for name in ("quick_request","shooting"):
        if name in sym: u.mem_protect(sym[name]&~4095,4096,7)
    log = []

    def record(name, n=1, ret=0):
        def fn(*args):
            log.append((name, *args[:n]))
            return ret

        return fn

    now = 1000
    table = 0x24000
    services = dict.fromkeys(
        [
            0x181858,
            0x1817C8,
            0x1A82E4,
            0x4564,
            0x43F8,
            0x4430,
            0x45A8,
            0x1C2290,
            0x1C2044,
            0x2CACC0,
            0x47E0,
            0x41A8,
            0x201A30,
            0x2CCC40,
            0x423C,
            0x1BFC88,
            0x1CB1A8,
            0x1BE9D4,
            0x2F1AF8,
        ],
        ok,
    )
    services.update(
        {
            0x2CCF98: lambda *_: 2,
            0x1BE240: lambda *_: 1,
            0x2F1C: lambda *_: now,
            0x28200: lambda *_: 100,
            0x1C2764: ok,
            0x1B86D0: ok,
            0x1B87B0: record("free", 2),
            0x1BCAA4: record("cleanup"),
            0x1C0FA0: record("video", 2),
            0x1C6BD8: record("show", 2),
            0x1C6C84: record("hide", 2),
        }
    )

    def reset(flags=0x25):
        nonlocal now
        now = 1000
        u.mem_write(table, bytes(0x100))
        log.clear()
        u.mem_write(STATE, bytes(64))
        put(u, Q, "6I", 16, 16, 0, 0, 0, QDATA)
        put(u, CAP + 0x20, "5I", REGION, META, 0x28000, 0, 0)
        put(u, REGION + 12, "II", SRC, SRC + 512)
        put(u, META + 0x90C, "I", 0x1234)
        put(u, BUF + 12, "II", COPY, COPY + 512)
        put(u, STATE + 8, "I", CAP)
        put(u, STATE + 0xC, "B", 1)
        put(u, FLAGS, "I", flags)
        put(u, ACTIVE, "I", 0)

    def fire(entry, *data):
        put(u, EVENT, "4I", *data, *([0] * (4 - len(data))))
        if entry == REVIEW and data[0] == IR:
            start(u, sym["analog_ui_event"] - E, EVENT)
        start(u, entry, STATE, EVENT)
        return get(u, EVENT, "I")

    def drain():
        out = []
        while get(u, Q + 8, "I"):
            assert len(out) < 16
            start(u, 0x1C61A4, Q, EVENT, 0)
            out.append(words(u, EVENT, "4I"))
        return out

    services[0x1B92A4] = services[0x2CB008] = ok

    def keys():
        # HP filters complete press/release cycles if dispatch falls behind.
        put(u, ROOT + 0x1FC, "B", 1)
        cycle = (1, 2, -2, -1)
        held = (1, 2, -2, 2, -2, -1)
        for sends, want in [(cycle, cycle), (cycle * 2, cycle), (held, held)]:
            reset()
            for key in sends:
                start(u, 0x1C3720, abs(key), int(key > 0))
            assert [x[0] for x in drain()] == [
                (PRESS if k > 0 else RELEASE) + abs(k) for k in want
            ]
        print(
            "Undrained HP queue: two complete taps collapse, both S2 presses with S1 held survive"
        )
        reset(0x10)
        fire(STATUS, STATUS_ID, OFF_ID, 0)
        put(u, EVENT, "4I", PRESS + 2, 0, 0, 0)
        start(u, 0x1C5E00, Q, EVENT, 25)
        fire(STATUS, PRESS + 1)
        assert drain() == [(x, 0, 0, 0) for x in (OFF_ID, PRESS + 1, PRESS + 2)]
        assert fire(STATUS, PRESS + 2) == PRESS + 2 and not drain()
        fire(OFF, PRESS + 2)
        assert drain() == [(S2, 0, 0, 0)]
        reset(0x6016)
        fire(REVIEW, IR, 0, CAP, 0)
        assert drain() == [(PRESS + 2, 0, 0, 0), (RELEASE + 2, 0, 0, 0)]
        assert get(u, FLAGS, "I") == 0x16
        reset()
        for code in (RELEASE + 2, PRESS + 2, TIMEOUT):
            fire(STILL, code)
        assert get(u, FLAGS, "I") == 0x15 and drain() == [(DONE, 0, 0, 0)]
        reset()
        for code in (RELEASE + 2, RELEASE + 1, PRESS + 1, PRESS + 2, DONE):
            fire(STILL, code)
        assert drain() == [(S1, 0, 0, 0)] and get(u, FLAGS, "I") == 0x2000
        print("HP queue order, direct S2, replay and early timeout OK")

    def preview(early, path, hidden):
        nonlocal now
        reset()
        services[0x1B86D0] = record("alloc", 1, 0 if path == "direct" else BUF)
        services[0x1C2764] = record("copy", 4, int(path == "copy"))
        if path == "empty":
            put(u, BUF + 12, "I", 0)
        if early:
            fire(STILL, IMAGE, SRC)
        for code in (RELEASE + 2, RELEASE + 1, DONE):
            fire(STILL, code)
        (req,) = drain()
        assert req == (IR, 0, CAP, int(early))
        fire(REVIEW, *req)
        if not early:
            fire(REVIEW, IMAGE, SRC)
        assert get(u, ACTIVE, "B") == int(not hidden)
        assert get(u, STATE + 11, "B") == 1
        if hidden:
            assert log == []
        else:
            assert log[-2:] == [
                ("video", 1, COPY if path == "copy" else SRC),
                ("show", OSD, 1),
            ]
            copies = [x for x in log if x[0] == "copy"]
            assert copies == (
                [("copy", SRC, COPY, 512, 1)] if path in ("copy", "failed") else []
            )
        assert words(u, table + 0x80, "2I") == (
            (1001, 1100) if hidden else (1100, 1400)
        ), (words(u, table + 0x80, "2I"), early, hidden, path)
        assert (get(u, table, "I"), get(u, table + 16, "I")) == (
            (TIMEOUT, 0x40004040) if hidden else (0x40004040, TIMEOUT)
        )
        # Model an idle review exit. Preserve a completely unrelated HP timer.
        put(u, EVENT, "4I", 0x4FFFF000, 0, 0, 0)
        assert start(u, 0x1BF7A4, table, EVENT, 120000)
        for code in (TIMEOUT, 0x40004040):
            put(u, EVENT, "4I", code, 0, 0, 0)
            start(u, 0x1BF920, table, EVENT)
        fire(REVIEW, TIMEOUT)
        assert drain() == [(OFF_ID, 0, 0, 0)]
        assert log.count(("free", BUF, 3)) == int(not hidden and path != "direct")
        assert log.count(("cleanup", CAP)) == 1 and not get(u, CAP + 0x30, "I")
        assert not get(u, ACTIVE, "B")
        now = 1500
        assert not start(u, 0x1BF9CC, table) and not drain()
        assert get(u, table, "I") == 0x4FFFF000

    def repeat():
        nonlocal now
        for seq in [(PRESS + 2,), (PRESS + 2,) * 3, (PRESS + 2, RELEASE + 2), ()]:
            reset()
            fire(STILL, IMAGE, SRC)
            fire(STILL, RELEASE + 2)
            for code in seq:
                fire(STILL, code)
            fire(STILL, DONE)
            (req,) = drain()
            if not seq:
                assert req == (IR, 0, CAP, 1)
                fire(REVIEW, *req)
                fire(REVIEW, PRESS + 2)
                (req,) = drain()
            assert req == (S2, 0x1234, 0, 0) and log == [("cleanup", CAP)]
            assert words(u, table + 0x80, "2I") == (1100 if seq else 1001, 1400)
            # Follow S2SkipS1 only through HP's timer cleanup and stage check.
            put(u, EVENT, "4I", *req)
            u.reg_write(SP, STACK)
            u.reg_write(R, STATE)
            u.reg_write(R + 1, EVENT)
            run(u, E + 0x199408, E + 0x199668)
            assert not get(u, table, "I")
            now = 1500
            assert not start(u, 0x1BF9CC, table) and not drain()
        reset()
        for code in (RELEASE + 2, DONE):
            fire(STILL, code)
        fire(REVIEW, *drain()[0])
        fire(REVIEW, IMAGE, SRC)
        now = 1001
        assert start(u, 0x1BF9CC, table) == 1
        fire(REVIEW, *drain()[0])
        assert drain() == [(S1, 0x1234, 0, 0)] and log == [("cleanup", CAP)]
        print("Held S1, repeated S2, release before completion, S2SkipS1 timers OK")

    def exercise():
        keys()

        for hidden in [False, True]:
            put(u, sym["roll"] + 6, "B", int(hidden))
            for early in (True, False):
                for path in ("direct", "empty", "failed", "copy"):
                    preview(early, path, hidden)
        if "auto_key" in sym:
            put(u,sym["roll"]+6,"B",1)
            for value in (1,0):
                put(u,sym["nav"]+9,"B",value)
                for early in (True,False):
                    for path in ("direct","empty","failed","copy"):
                        preview(early,path,not value)
            print("Analog Auto Play On/Off, HP timers, cleanup and four buffer paths OK")
        repeat()
        reset()
        fire(ERROR, 0x100000F3, OFF_ID, 0x2F, 0)
        assert log[-2:] == [("video", 1, 0), ("show", OSD, 1)]
        print(
            "Linked review branches: 2 modes x 2 paths x 4 buffer cases, cleanup and alert OK"
        )

    simulate(u, services, exercise)

"""Run linked FILM menu, timer, display and journal together. No card or camera."""

from build_v129 import BUILD
from check_v129 import Camera as Bench
from check_analog_lcd import profiles
from check_v9_roll import CURRENT, EMPTY, EVENT, LOG, OFF, READY, ROOT, TOKEN
from PIL import Image
from probe_af_ae import STOP, E, get, put, start
from probe_analog_display import (
    ALPHA,
    BASE,
    CONFIG,
    DEV,
    OSD,
    PAL,
    REGIONS,
    ROWS,
    UI,
    WIN,
    call,
    initialize,
    method,
    words,
)
from probe_analog_io import ok, simulate


def save(u, name):
    def rgb(i):
        y, b, r = words(u, 0x80592F4 + 3 * i, "3B")
        b -= 128
        r -= 128
        return [
            max(0, min(255, round(v)))
            for v in (y + 1.402 * r, y - 0.344136 * b - 0.714136 * r, y + 1.772 * b)
        ]

    im = Image.frombytes("P", (358, 240), bytes(u.mem_read(UI, 358 * 240)))
    im.putpalette([v for i in range(256) for v in rgb(i)])
    im.convert("RGB").save(BUILD / name)
    return im


def check_tab_pixels(u, sym):
    """Test the actual RLE bytes in all four icon states. Keep the arrow."""
    for i, (w, h) in enumerate([(50, 25), (50, 25), (54, 33), (50, 23)]):
        desc = get(u, sym["v9_glyphs"] + 4 * i, "I")
        tag, width, height, flags, key, p = words(u, desc, "4HII")
        assert (tag, width, height, flags, key) == (0x811, w, h, 0, 255)
        plane = []
        for _ in range(h):
            line = []
            while len(line) < w:
                token, value = words(u, p, "2B")
                assert token < 128
                p += 2
                line.extend([value] * (1 + token))
            assert len(line) == w
            plane.append(line)
        top = 3 if h == 23 else 5
        left = w // 2 - 12
        for y in range(18):
            line = plane[top + y]
            row = "".join("#" if c == 140 else "." for c in line[left : left + 24])
            if y in (1, 2, 15, 16):
                assert row == "###" + "..##" * 4 + "..###"
            elif 4 <= y < 14:
                assert row == "###" + "." * 18 + "###"
            else:
                assert row == "#" * 24
    assert get(u, sym["v9_glyphs"] + 16, "I") == 0x815E344
    print(
        "Film frame: four tab states, five perforation pairs, navigation arrow unchanged"
    )


def check(fw, sym):
    b = Bench(fw, sym)
    u = b.u
    check_tab_pixels(u, sym)
    for name in [
        "digital",
        "queued",
        "draft",
        "failed",
        "display_off",
        "pending",
        "show",
        "epoch", "eye146",
    ]:
        u.mem_protect(sym[name] & ~4095, 4096, 7)
    assert b.fire(OFF) == OFF
    calls = []
    heap = 0x24000
    pool = [
        (0xB8, OSD),
        (384 * 262 + 32, BASE),
        (1024, PAL),
        (384 * 262 + 32, ALPHA - 32),
        (0x804, DEV),
        (384, REGIONS),
        (262 * 4, ROWS),
    ]
    extra = {}

    def alloc(size, *_):
        nonlocal heap
        if pool:
            n, p = pool.pop(0)
            assert n == size
            return p
        p = heap
        extra[p] = size
        heap += (size + 3) & ~3
        assert heap < 0x2D000
        return p

    def release(p, *_):
        if p:
            extra.pop(p)
        return 0

    def send(_, msg, *args):
        calls.append(msg)
        return 0

    services = {
        0x400C: ok,
        0x2EE50: alloc,
        0xFF34: alloc,
        0x2ED90: alloc,
        0x2ED40: release,
        0x41A8: ok,
        0x423C: ok,
        0x22BD84: ok,
        0x228868: send,
        0x2514A0: ok,
        0x251D14: ok,
        0x252090: ok,
        0x25197C: ok,
    }

    def graphics():
        initialize(u)
        put(u, WIN + 0x14, "4h", 0, 0, 357, 239)
        put(u, WIN + 0x22, "H", 0x8001)
        put(u, WIN + 0x38, "I", WIN + 0x14)
        put(u, WIN + 0x3C, "I", 0x8160850)

    def exercise():
        graphics()
        t = start(u, 0x260BBC, 0, 2, CONFIG)
        assert get(u, t + 32, "I") == 30
        rows = words(u, get(u, t, "I"), "30I")
        put(u, WIN + 0x110, "I", t)
        put(u, WIN + 0xFC, "3i", 2, -1, 0)

        def label(i):
            return (
                bytes(u.mem_read(get(u, rows[i] + 28, "I"), 64))
                .decode("utf-16le")
                .split("\0")[0]
            )

        def key(k):
            put(u, EVENT, "HH", 0x20, k)
            put(u, EVENT + 16, "I", CONFIG)
            # The first Mode OK verifies two seed records and one activation.
            b.invoke(0x263DA0, WIN, EVENT, end=STOP - E)

        def at(i):
            put(u, WIN + 0x100, "i", i)

        start(u, 0x262C90, t, CONFIG)
        assert label(1)=="ACROS    Standard" and label(2)=="Recipe    Off"
        assert all("Stamp" not in label(i) for i in range(30))
        assert label(7).startswith("Live Preview")
        assert label(0) == "Film    Acros"
        assert bytes(u.mem_read(sym["opt"],6))==bytes([0,1,2,1,0,1])
        assert get(u,sym["draft"],"I")==0x10000005
        # Run the existing Velvia navigation fixture after checking the new defaults.
        put(u,sym["draft"],"I",6)
        start(u,0x262C90,t,CONFIG)
        assert label(0) == "Film    Velvia 100" and label(12) == "Fast Save    On"
        assert label(28) == "Mode    Off" and label(29) == "EXIT"
        assert words(u, t + 28, "2I") == (0x41, 30)
        start(u, 0x22D9E0, DEV, WIN + 12)
        start(u, method(u, 0x14), DEV, WIN)
        call(u, method(u, 0x16C), DEV, 0, 357, 0, 16, 240)
        for i in (0, 1, 3):
            p = 0x815E264 + i * 0x50
            put(u, 0x20400, "7I", 0, i, p + 16, p + 32, p + 48, p, p + 64)
            call(u, 0x26217C, 0x20400, WIN, WIN + 12, 2, 0, 0, 0)
        call(u, 0x26217C, t, WIN, WIN + 12, 2, 0, 0, 0)
        call(u, method(u, 0x24), DEV)
        save(u, "menu.png")

        def keys():
            for i in range(30):
                key(0x25F)
                assert get(u, WIN + 0x100, "i") == i
            key(0x25F)
            assert get(u, WIN + 0x100, "i") == -1
            key(0x25F)
            assert words(u,WIN+0x100,"2i")== (0,0)
            at(25)
            key(0x25F)
            assert get(u,sym["opt"]+6,"B")==27
            start(u,0x263a30,WIN,CONFIG,2,-1,0)
            assert words(u,WIN+0x100,"2i")== (26,24), words(u,WIN+0x100,"2i")
            at(-1)
            key(0x25F)
            assert get(u, WIN+0x100,"I")==26
            print("Full menu restores AF Recovery at row 26")
            digital = get(u, CURRENT, "I")
            at(0)
            for expected in [5,15,14,13,12,11,10,9,8,7,4,3,6]:
                key(0x260)
                assert get(u,sym["draft"],"B")==expected
            for expected in [3,4,7,8,9,10,11,12,13,14,15,5,6]:
                key(0x261)
                assert get(u,sym["draft"],"B")==expected
            if "acros141" in sym:
                key(0x260)
                at(1)
                for name in ("Standard","Yellow","Red","Green","Standard"):
                    assert label(1)=="ACROS    "+name,label(1)
                    key(0x261)
                key(0x260)
                at(0)
                key(0x261)
                assert label(15).startswith("Color    ")
            print("Acros, Velvia 100 first, all film IDs in both directions OK")
            seen = set()
            for i in range(13):
                seen.add(label(0).replace("Film    ", ""))
                key(0x261)
            assert seen == set(profiles().values()), seen
            key(0x260)
            key(13)
            assert label(0).endswith("Velvia 100")
            for i, n in [(2, 11), (3, 3), (4, 3), (5, 3), (6, 2), (7, 2)]:
                at(i)
                vals = set()
                for _ in range(n):
                    vals.add(label(i))
                    key(13)
                assert len(vals) == n, (i, vals)
                if i==2: assert vals=={f"Strength    {k}%" for k in range(0,101,10)}
            for i in [8, 10]:
                at(i)
                key(13)
                at(0)
                key(13)
                at(i + 1)
                key(13)
                assert label(0).endswith("Velvia 100")
            assert get(u, CURRENT, "I") == digital and not b.card
            from films118 import pack, films

            path = rb"B:\FILMS.BIN"
            b.card[path] = pack()
            at(1)
            for _ in range(13):
                base_label=label(0)
                sdrow=2 if base_label.endswith("Acros") else 1
                at(sdrow)
                for name, _, strength, *fx in films:
                    key(0x261)
                    assert label(sdrow).endswith(name) and label(0)==base_label
                    assert (get(u,sym["draft"],"I")>>8)&255==strength
                    assert bytes(u.mem_read(sym["film"]+4,8))==bytes(v&255 for v in fx)
                key(0x261)
                assert label(sdrow).endswith("Off") and label(sdrow+1).endswith("50%")
                at(0)
                key(0x261)
                at(1)
            print("13 films x 8 independent SD settings OK")
            for name, *_ in films:
                key(0x261)
                assert label(1).endswith(name), label(1)
            key(0x261)
            assert label(1).endswith("Off")
            del b.card[path]
            at(0)
            for _ in range(13):
                key(0x261)
            assert label(0).endswith("Velvia 100"), label(0)
            at(12)
            assert all(get(u,r,"B") for r in rows[18:23])
            key(0x261)
            assert label(12)=="Fast Save    Off"
            for i in range(13, 28):
                at(i)
                old = label(i)
                key(0x261)
                assert label(i) != old, (i, label(i))
                key(0x260)
                assert label(i) == old
            at(23)
            assert label(23)=="Grid    Off"
            key(0x261)
            assert label(23)=="Grid    On"
            key(0x261)
            assert label(23)=="Grid    Off"
            at(28)
            key(0x261)
            assert not b.card and not b.state()[3]
            b.fail = "open"
            key(13)
            assert b.state()[-1] == EMPTY and label(28).endswith("SD error")
            assert all(get(u, r, "B") == 0 for i, r in enumerate(rows[:12]))
            assert get(u, CURRENT, "I") == digital
            b.fail = None
            at(28)
            key(13)
            assert b.state()[3] and label(28).endswith("On")
            assert all(get(u,row,"B")==0 for i,row in enumerate(rows))
            at(0)
            put(u,sym["roll"]+7,"B",2)
            start(u,0x262C90,t,CONFIG)
            assert all(get(u,r,"B")==0 for r in rows)
            old=label(0)
            key(0x261)
            assert label(0)==old and b.state()[0]==6
            at(1)
            saved=bytes(u.mem_read(sym["film"],48))
            key(0x261)
            assert label(1).endswith("Sunlit 100") and bytes(u.mem_read(sym["film"],48))==saved
            key(0x260)
            assert label(1).endswith("Off")
            put(u,sym["staged"],"I",0)
            at(0)
            put(u,sym["roll"]+7,"B",READY)
            key(0x261)
            assert label(0)!=old and b.state()[0]!=6
            key(0x260)
            assert b.state()[0]==6
            print("Menu opened during save editable on first key after READY")
            for i in [0,2,3,4,5,6,7,*range(12,28)]:
                at(i)
                old=label(i)
                key(0x261)
                assert label(i)!=old and b.state()[3]
                assert get(u,CURRENT,"I")==b.state()[0]
                key(0x260)
                assert label(i)==old
            b.card[path]=pack()
            at(1)
            key(0x261)
            assert label(1).endswith("Sunlit 100") and b.state()[0]==6
            at(0)
            for _ in range(13):
                key(0x261)
                assert label(2 if b.state()[0]&255==5 else 1).endswith("Sunlit 100")
            at(1)
            key(0x260)
            del b.card[path]
            at(0)
            assert b.state()[0]==6
            at(28)
            key(13)
            assert not b.state()[3] and label(28).endswith("Off")
            assert get(u, CURRENT, "I") == digital and all(
                get(u, r, "B") == 0 for i, r in enumerate(rows[:12])
            )
            key(13)
            assert b.state()[3]
            at(29)
            key(13)
            assert calls[-1] == 0x3B

        simulate(u, {0x263C68: ok, 0x56138: ok}, keys)
        start(u, 0x261EDC, t, 3)
        assert b.fire(0x10000020)==0x10000020
        for button,expected in [(6,30),(6,7)]:
            assert b.fire(0x28000000+button)==0x10000060
            assert words(u,EVENT,"4I")==(0x10000060,0xb3,0x10000020,0)
            b.fire(0x20000000+button)
            if expected==7: put(u,sym["quick_request"],"I",1)  # legacy renderer fixture
            t=start(u,0x260BBC,0,2,CONFIG)
            assert get(u,t+32,"I")==expected
            rows=words(u,get(u,t,"I"),str(expected)+"I")
            put(u,WIN+0x110,"I",t)
            if expected==7:
                assert [label(i).split()[0] for i in range(7)]==["Film","Recipe","Strength","WB","Grain","Color","EXIT"]
                def edit_quick():
                    put(u,WIN+0x104,"I",0)
                    at(4)
                    key(0x25F)
                    assert get(u,sym["opt"]+7,"B")==5
                    start(u,0x263a30,WIN,CONFIG,2,-1,0)
                    assert words(u,WIN+0x100,"2i")== (5,3)
                    key(0x261)
                    assert label(5).endswith("+1")
                    key(0x260)
                    at(6)
                    key(13)
                    assert calls[-1]==0x3B
                simulate(u,{0x263C68:ok,0x56138:ok},edit_quick)
            start(u,0x261EDC,t,3)
            b.fire(0x10000020)
        print("Share full menu, legacy renderer, six rows, Color arrows and Exit OK")
        b.fire(OFF)
        b.invoke("analog_feedback")
        assert not any(n > 52 for n in extra.values())
        print(
            "Green tab, scroll, 13 films, settings, C1/C2, unlimited, edit while On, Off/On and EXIT passed"
        )

    simulate(u, services, exercise)
    # EXIT on a newly loaded roll should display the first frame number
    # before the first shutter press. No frame has been consumed.
    assert b.fire(OFF) == OFF
    b.invoke("analog_dark")
    assert b.queued[-1] == (0x100000BF, OFF, 0, 0x4639524C)
    b.event = b.queued.pop()
    b.invoke(0x1BCF64, ROOT, EVENT)
    assert get(u, sym["show"], "I") and b.state()[2] == 0

    def capacity(used,left):
        put(u,ROOT+0x1a4,"I",0x29800)
        put(u,0x29834,"I",used)
        put(u,0x29888,"I",left)
    def first_frame():
        capacity(0,100)
        put(u, WIN + 0x3C, "I", 0x815F77C)
        call(u, sym["analog_paint"] - E, WIN)
        first = save(u, "first.png")
        put(u, sym["roll"] + 7, "B", 2)
        call(u, sym["analog_paint"] - E, WIN)
        busy = save(u, "saving.png")
        assert busy.tobytes()==first.tobytes()
        put(u, sym["roll"] + 7, "B", READY)
        for flag,fmt in [("leaving132","I"),("waiting","B")]:
            put(u,sym[flag],fmt,1)
            call(u,sym["analog_paint"]-E,WIN)
            assert save(u,flag+".png").tobytes()==first.tobytes()
            put(u,sym[flag],fmt,0)
        assert get(u,sym["painted"],"I")==0
        put(u, sym["roll"] + 7, "B", READY)
        assert first.crop((0, 79, 358, 199)).histogram()[140] > 1500

    simulate(u, services, first_frame)
    print("Successful Mode and EXIT: initial 00 / unknown status without a capture")
    assert b.fire(OFF) == OFF
    assert b.fire(0x28000001) == 0x28000001
    b.start_capture()
    b.jpeg()
    assert b.fire(0x4000C000, TOKEN) == 0x4000C000
    assert b.state() == (6, 1, 1, 1, READY), b.state()
    assert b.fire(OFF) == OFF
    b.invoke("analog_dark")
    assert b.queued[-1] == (0x100000BF, OFF, 0, 0x4639524C), b.queued
    b.event = b.queued[-1]
    b.invoke(0x1BCF64, ROOT, EVENT)
    assert get(u, sym["show"], "I") != 0
    # The JPEG test uses the same synthetic low memory as the LCD model.
    # Start a new graphics instance, with the exact committed roll.
    c = Bench(fw, sym, b.card)
    u = c.u
    assert c.fire(OFF) == OFF and c.state() == b.state()
    c.invoke("analog_dark")
    c.invoke("analog_feedback")
    c.event = c.queued[-1]
    c.invoke(0x1BCF64, ROOT, EVENT)
    pool[:] = [
        (0xB8, OSD),
        (384 * 262 + 32, BASE),
        (1024, PAL),
        (384 * 262 + 32, ALPHA - 32),
        (0x804, DEV),
        (384, REGIONS),
        (262 * 4, ROWS),
    ]

    def screen():
        graphics()
        capacity(1,99)
        put(u, WIN + 0x3C, "I", 0x815F77C)
        n = len(extra)
        assert get(u, 0x815F77C + 0x1C, "I") == sym["analog_paint"]
        call(u, sym["analog_paint"] - E, WIN)
        put(u,sym["opt"]+1,"B",1)
        # Exercise the actual preview sampler before drawing the counter.
        buf=0x1100000
        u.mem_map(buf,0x26000)
        u.mem_write(buf,b"".join(bytes((128,i*8))*((i+1)*144) for i in range(32))+bytes((128,255))*768)
        c.invoke("sample_y",buf,320,240)
        call(u,sym["analog_paint"]-E,WIN)
        im = save(u, "counter.png")
        assert im.getpixel((12,233))==140 and im.getpixel((99,235))==140 and im.getpixel((136,210))==140
        assert len(extra) == n, (extra, n)
        assert im.crop((0, 1, 358, 26)).histogram()[140] > 100
        assert set(im.getdata()) == {140, 16}
        assert im.crop((0, 79, 358, 199)).histogram()[140] > 4000
        assert im.crop((0, 26, 358, 52)).histogram()[140] > 100
        print(
            "After verified JPEG and restart, 01 / 100 rendered on HP LCD plane and label memory released"
        )
        def render(used,left):
            capacity(used,left)
            call(u,sym["analog_paint"]-E,WIN)
            return bytes(u.mem_read(UI,358*240))
        card=render(34,159)
        save(u,"card34.png")
        def halves(buf):
            return tuple(b"".join(buf[y*358+x:y*358+x+150] for y in range(70,206)) for x in (4,201))
        a,both=halves(card)
        b,same=halves(render(35,158))
        assert a!=b and both==same
        c1,larger=halves(render(34,309))
        assert c1==a and larger!=both
        assert halves(render(34,0))[0]==a
        capacity(1,99)
        put(u, ROOT + 0x218, "I", 0x28000)
        before=bytes(u.mem_read(0x28000,160))
        c.invoke("analog_timed")
        assert bytes(u.mem_read(0x28000,160))==before
        assert get(u,sym["show"],"I")
        put(u,sym["roll"]+7,"B",2)
        c.invoke("analog_timed")
        assert bytes(u.mem_read(0x28000,160))==before
        put(u,sym["roll"]+7,"B",READY)
        put(u,sym["peek132"],"I",1)
        put(u,sym["until132"],"I",c.clock+480)
        c.invoke("analog_timed")
        assert words(u,0x28000,"4I")==(0x40002001,get(u,sym["show"],"I"),2,0x4639524C)
        assert get(u,0x28080,"I")==c.clock+200
        put(u,sym["peek132"],"I",0)
        print("No counter timer during save, dark preview timeout OK")
        put(u,sym["until132"],"I",c.clock+480)
        u.mem_write(UI,bytes([16])*(384*240))
        put(u,sym["live"],"I",1)
        call(u,sym["analog_paint"]-E,WIN)
        put(u,sym["live"],"I",0)
        assert save(u,"dial.png").crop((0,26,358,52)).histogram()[140]>100
        c.clock+=481
        assert get(u,E+0x15ed10,"I")==sym["live_paint"]
        for i in [0,1,2,3,4]:
            put(u,sym["opt"],"BB",i,1)
            put(u,sym["bins"],"H",1024)
            u.mem_write(UI,bytes([16])*(384*240))
            simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
            im=save(u,f"guide{i}.png")
            assert im.getpixel((12,212))==140
            for point in [(119,35),(238,35),(54,80),(54,159)]:
                assert im.getpixel(point)==(140 if i else 16),(point,i)
            assert all(im.getpixel(pt)==16 for pt in [(45,75),(136,35),(221,35),(54,91),(54,148)])
            assert im.getpixel((180,120))==16
        put(u,sym["roll"]+7,"B",1)
        for active in (0,1):
            put(u,sym["roll"]+6,"B",active)
            for state,col,edge in [(100,140,23),(101,140,19),(0,36,23),(6,20,23),(102,16,23)]:
                put(u,sym["af122"],"I",state)
                put(u,sym["opt"],"BB",1-active,1-active)
                u.mem_write(UI,bytes([16])*(384*240))
                simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
                im=save(u,f"af{state}-{active}.png")
                assert im.getpixel((179-edge,120-edge))==col,(state,col)
                assert im.getpixel((179,120))==(36 if not state else 16)
                assert im.getpixel((119,35))==16 and im.getpixel((12,212))==16
        u.mem_write(UI,bytes([16])*(384*240))
        put(u,sym["af122"],"I",100)
        put(u,sym["eye146"],"I",128|(78<<16))
        u.mem_write(UI,bytes([16])*(384*240))
        simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
        eye=save(u,"eye146.png")
        clip=get(u,WIN+0x38,"I")
        saved_clip=bytes(u.mem_read(clip,8))
        stats=sym["eye_stats147"]+2
        initial=get(u,stats,"B")
        assert initial>0
        for right,expected in [(167,16),(168,140)]:
            put(u,clip,"4h",146,79,right,101)
            u.mem_write(UI,bytes([16])*(384*240))
            simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
            assert get(u,UI+80*358+147,"B")==expected
        assert get(u,stats,"B")==initial+1
        u.mem_write(clip,saved_clip)
        call(u,sym["af_key122"]-E,0x28000001)
        assert not get(u,sym["eye146"],"I")
        put(u,sym["goal147"],"I",128|(78<<16))
        u.mem_write(UI,bytes([16])*(384*240))
        simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
        assert get(u,UI+80*358+147,"B")==140
        # No default centre marks on AF success with a selected eye.
        for state,goal,center in [(101,1,16),(0,1,16),(0,0,36),(6,1,20)]:
            put(u,sym["af122"],"I",state)
            put(u,sym["goal147"],"I",(128|(78<<16)) if goal else 0)
            u.mem_write(UI,bytes([16])*(384*240))
            simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
            assert get(u,UI+97*358+156,"B")==center
            assert get(u,UI+120*358+179,"B")== (36 if center==36 else 16)
            assert get(u,UI+80*358+147,"B")== (140 if center==16 else 16)
        put(u,sym["goal147"],"I",0)
        print("Eye partial repaint bounds and latched white S1 box OK")
        assert eye.getpixel((147,80))==140 and eye.getpixel((157,90))==16
        put(u,sym["af122"],"I",100)
        put(u,sym["eye146"],"I",297|(216<<16))
        prev=get(u,stats,"B")
        simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
        assert get(u,stats,"B")==prev
        put(u,sym["eye146"],"I",0)
        put(u,sym["focus_locked"],"I",1)
        put(u,sym["af122"],"I",100)
        u.mem_write(UI,bytes([16])*(384*240))
        simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
        im=save(u,"lock141.png")
        assert im.getpixel((173,117))==140 and im.getpixel((179,118))==16
        put(u,sym["focus_locked"],"I",0)
        put(u,sym["roll"]+7,"B",2)
        for event in (0x10000020,0x20000002,0x40002040,0x4000c000,0x4000b000,0x4000d000):
            call(u,sym["af_key122"]-E,0x28000002)
            assert get(u,sym["af122"],"I")==102
            call(u,sym["af_key122"]-E,event)
            u.mem_write(UI,bytes([16])*(384*240))
            simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
            assert get(u,UI+64*358+178,"B")==140
            assert get(u,UI+176*358+178,"B")==140
            assert get(u,UI+97*358+156,"B")==16
        save(u,"hourglass-live.png")
        put(u,sym["roll"]+7,"B",1)
        u.mem_write(UI,bytes([16])*(384*240))
        simulate(u,{0x2370f4:ok},lambda:call(u,sym["live_paint"]-E,WIN))
        assert get(u,UI+97*358+156,"B")==140
        assert get(u,UI+64*358+178,"B")==16
        put(u,sym["af122"],"I",0)
        call(u,sym["af_key122"]-E,0x4000c000)
        assert get(u,sym["af122"],"I")==0
        print("Centered busy glyph and AF return on READY OK")
        print("AF frame five states OK")
        print("Guide geometry and histogram on HP drawing plane OK")

    services[0x28200] = lambda *_: 100
    simulate(u, services, screen)

"""R707 Analog timing on synthetic SD, clock and real ARM event handlers."""

from check_v9_roll import Bench, EVENT, LOG, OFF, PRESS, ROOT, TOKEN, get, put


def check(fw, sym):
    d = Bench(fw, sym)
    u = d.u

    def dispatch(event):
        d.event = event
        d.invoke(0x1BCF64, ROOT, EVENT)
        return get(u, EVENT, "I")

    def dark():
        assert d.fire(OFF) == OFF
        d.invoke("analog_dark")

    def status():
        assert dispatch(d.queued.pop()) == 0x100000BF
        assert get(u, sym["show"], "I")

    dark()
    assert d.fire(0x28000006) == 0x28000006
    assert d.invoke("roll_load", 6, 12)
    dark()
    assert d.fire(0x28000006) == 0
    d.clock += 120
    assert d.fire(0x20000006) == 0
    status()
    dark()
    assert d.fire(0x28000006) == 0
    d.clock += 750
    assert d.fire(0x20000006) == 0x28000006
    assert dispatch(d.queued.pop()) == 0x20000006
    d.start_capture()
    history = d.history.copy()
    d.clock = 2000
    d.fire(0x40002040)
    d.fire(0x1000004F)
    dark()
    status()
    assert get(u, sym["exposure"], "I") == 2000
    assert not d.state()[2] and d.history == history
    table = 0x28000
    put(u, ROOT + 0x218, "I", table)
    d.invoke("analog_timed")
    assert get(u, table + 0x80, "I") == 2400
    from struct import unpack

    tick = unpack("<4I", u.mem_read(table, 16))
    assert tick[2] == 1
    d.clock = 2400
    assert dispatch(tick) == 0x40002001
    dark()
    status()
    assert get(u, sym["blink"], "I") == 1
    assert dispatch(tick) == 0
    assert d.history == history
    d.jpeg()
    d.clock = 3100
    assert d.fire(0x4000C000, TOKEN) == 0x4000C000
    assert d.state()[2] == 1
    dark()
    status()
    assert d.fire(PRESS) == 0x28000001
    assert d.queued.pop()[0] == PRESS
    timing, jpeg, show = [line.split() for line in d.card[LOG].splitlines()[-3:]]
    assert timing[1] == b"TIME" and int(timing[4], 16) == 2000
    assert jpeg[1] == b"JPEG" and int(jpeg[4], 16) == 3100
    assert show[1] == b"SHOW" and int(show[5], 16) == 2
    print(
        "Share tap/hold, status before JPEG without SD access, blink, stale timeout, direct S2 and timing OK"
    )

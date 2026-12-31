"""Reproduce the v9.2 counter gap using synthetic events, without reading a camera log."""

from check_v9_roll import END, EVENT, LOG, OFF, ROOT, TOKEN, Bench


def run(fw, sym, early):
    d = Bench(fw, sym)
    assert d.fire(OFF) == OFF
    assert d.invoke("roll_load", 0x40000006, 12)
    d.invoke("roll_menu_trace")

    def feedback(omit):
        if omit:
            assert d.fire(0x28000001) == 0x28000001
        assert d.fire(0x10000020) == OFF
        d.invoke("analog_dark")
        if omit:
            assert all(p[0] != 0x100000BF for p in d.queued)
            return
        d.event = d.queued.pop()
        assert d.event == (0x100000BF, OFF, 0, 0x4639524C)
        d.invoke(0x1BCF64, ROOT, EVENT)
        assert d.fire(OFF) == OFF

    d.invoke("analog_feedback")
    feedback(False)
    for i in range(1, 13):
        d.start_capture()
        d.jpeg()
        assert d.fire(0x4000C000, TOKEN) == 0x4000C000
        assert d.state()[2] == i
        feedback(i == early)
    assert d.invoke("roll_mode", 0)
    d.invoke("roll_menu_trace")
    assert d.invoke("roll_mode", 1)
    d.invoke("roll_menu_trace")
    assert d.invoke("roll_rewind")
    d.invoke("roll_menu_trace")
    result = d.card[LOG]
    rows = [row.split() for row in result.splitlines()]
    assert len(rows) == (40 if early else 41)
    jpeg = [row for row in rows if row[1] == b"JPEG"]
    assert len(jpeg) == 12
    assert [int(row[3], 16) & 255 for row in jpeg] == list(range(1, 13))
    assert all(row[4:] == [b"4000C000", b"00000101"] for row in jpeg)
    assert int(jpeg[-1][3], 16) >> 24 == END
    assert rows[-1][1] == b"MODE" and rows[-1][3] == b"00000000"
    return [int(row[5], 16) for row in rows if row[1] == b"SHOW"]


def check(fw, sym):
    # The final SHOW value 13 denotes END OF ROLL in the display code.
    assert run(fw, sym, 0) == list(range(1, 14))
    assert run(fw, sym, 8) == [n for n in range(1, 14) if n != 9]
    print(
        "Both 12-frame rolls complete. Early half-press after frame 8 suppresses SHOW 09."
    )

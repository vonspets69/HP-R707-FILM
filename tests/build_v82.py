"""Pin the tested icon build, disable retired actions and test actual ARM paths."""

import hashlib
import struct
from pathlib import Path

from probe_af_ae import IMAGES, SP, STACK, E, R, get, machine, put, run, start
from probe_analog_io import simulate
from probe_analog_ui import CONFIG, ROOT, WIN, prepare
from probe_trim_menu import PLAN

if not __debug__:
    raise SystemExit("Assertions required")
folder = Path("build/film-next")
base = (folder / "R707-FILM-next-EXPERIMENTAL.fwi").read_bytes()
assert (
    hashlib.sha256(base).hexdigest()
    == "c4d59f1c8f6498fd675ba03302b5491a7e24da221350edc565ab397183167495"
)
data = bytearray(base)


def change(p, old, new):
    assert struct.unpack_from("<I", base, p)[0] == old
    struct.pack_into("<I", data, p, new)


def branch(p, d):
    return 0xEA000000 | (((d - p - 8) // 4) & 0xFFFFFF)


# Force disabled flags in Playback refresh. Leave Rotate's enable flag alone.
change(0x2632FC, 0xE3A00000, 0xE3A00001)
change(0x263340, 0xE5C07000, 0xE5C06000)
change(0x26336C, 0xE2211001, 0xE3A01001)
change(0x26338C, 0xE5C07000, 0xE5C06000)
# Also reject direct dispatch when refresh has not run.
for p, w in [
    (0x264544, 0xE3A01015),
    (0x26454C, 0xE3A01019),
    (0x26455C, 0xE59502EC),
    (0x264588, 0xE3A01025),
    (0x2647E0, 0xE2877012),
]:
    change(p, w, branch(p, 0x264944))
# Use retired Audio OK body for Setup TV refresh. Preserve TV standard.
change(0x263734, 0xE1C012B0, branch(0x263734, 0x264560))
change(0x264560, 0xE3500001, 0xE1C012B0)
change(0x264564, 0x13500004, 0xE5C06000)
change(0x264568, 0x02877008, branch(0x264568, 0x263738))
for p, w in [(0x1979CC, 0xEB009A1B), (0x197A0C, 0xEB009A0B)]:
    change(p, w, 0xE3A00000)
fw = bytes(data)
digest = hashlib.sha256(fw).hexdigest()
IMAGES[digest] = "v8.2"
u = machine(fw)
prepare(u)


def trial():
    for tab, (count, removed) in PLAN.items():
        obj, table = 0x20000, 0x20100
        rows = [0x21000 + i * 128 for i in range(count)]
        put(u, obj, "II", table, tab)
        put(u, obj + 32, "I", count)
        put(u, table, f"{count}I", *rows)
        put(u, WIN + 0x108 + 4 * tab, "I", obj)
        put(u, WIN + 0xFC, "I", tab)
        for state in range(7):
            put(u, CONFIG + 0x2EC, "I", state)
            for i in removed:
                put(u, rows[i], "B", 0)
                put(u, WIN + 0x100, "I", i)
                start(u, 0x2642DC, WIN, CONFIG)
            for enabled in (0, 1):
                for row in rows:
                    put(u, row, "B", 0)
                for off in (0x27, 0x190):
                    put(u, CONFIG + off, "B", enabled)
                put(u, CONFIG + 0x34, "I", 1)
                put(u, CONFIG + 0x330, "I", enabled)
                u.reg_write(SP, STACK)
                for reg, v in [(4, obj), (5, CONFIG), (6, 1), (7, 0), (10, table)]:
                    u.reg_write(R + reg, v)
                if tab == 1:
                    run(u, E + 0x2631D8, E + 0x26383C)
                    assert get(u, rows[5], "B") == int(state in (5, 6))
                else:
                    run(u, E + 0x263720, E + 0x263738)
                    assert get(u, rows[6] + 32, "H") == enabled
                    assert get(u, rows[5], "B") == 0 and get(u, rows[7], "B") == 0
                assert all(get(u, rows[i], "B") == 1 for i in removed)
    for begin in (0x1979C8, 0x197A08):
        u.reg_write(SP, STACK)
        put(u, 0x22000, "I", ROOT)
        for reg, v in [(4, 0x20000), (6, 0x21000), (7, 0x22000)]:
            u.reg_write(R + reg, v)
        run(u, E + begin, E + 0x197ADC)
        assert get(u, 0x2000F, "B") == 0


def send(dst, msg, t, *_):
    assert dst == ROOT + 0x144 and get(u, msg, "I") == 0x40006000
    return 0


simulate(u, {0x1C5E00: send}, trial)
out = folder / "R707-FILM-v8.2-EXPERIMENTAL.fwi"
if not out.exists():
    with out.open("xb") as f:
        f.write(fw)
assert out.read_bytes() == fw
print(out, digest)

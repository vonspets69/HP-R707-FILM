"""Measure existing v8.1 without compiling, patching or saving any firmware."""

import ast
import hashlib
import re
import struct
import sys
import zlib
from itertools import groupby, pairwise
from pathlib import Path

from elftools.elf.elffile import ELFFile
from probe_af_ae import IMAGES, LR, PC, SP, STACK, STOP, E, R, get, machine
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ

B = E + 0x14C
ROOT = Path(__file__).resolve().parents[1]
OUT = 0x1100000
SIZE = 320 * 240 * 2
SAMPLE = 0x1300000


def existing(fw):
    # Check the menu size against the existing ELF, including reserved text slots.
    with (ROOT / "build/film-v8-1/v81.o").open("rb") as f:
        elf = ELFFile(f)
        text = elf.get_section_by_name(".text").data()
        names = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
    assert (
        len(text) == 940
        and names["base"] == B + 0x4CE00
        and names["recipe"] + 64 == len(text)
    )
    assert text[: names["colors"]] == fw[0x4CE00 : 0x4CE00 + names["colors"]]
    assert get_size(fw, 0x481B8) == 0x4DF54 - 0x481BC
    d = zlib.decompressobj()
    raw = d.decompress(fw[0x481BC:0x4DF54])
    assert len(raw) == SIZE and d.eof
    assert 0x4DF54 - len(d.unused_data) == 0x4CDF0
    assert fw[0x4DF34:0x4DF48] == "Recall C2\0".encode("utf-16le")
    gaps = [(0x4CDF0, 0x4CE00), (0x4CE00 + len(text), 0x4D4D0), (0x4DF48, 0x4DF54)]
    assert all(not any(fw[a:b]) for a, b in gaps)
    # The following zero-filled areas already have references.
    for ref, off in [(0x250AC, 0x4DF54), (0x3A7D4, 0x4EAFC)]:
        assert get_size(fw, ref) == B + off
    assert get_size(fw, 0x24018) == E + 0x3488E8
    for a, b in gaps:
        print(f"v8.1 {a:06X}..{b:06X} {b - a} bytes, end excluded")
    # Static estimate, no invocation of the assembler, encoder or image builder.
    syntax = ast.parse((ROOT / "tests/film_roll.py").read_text(encoding="utf-8"))
    data = {
        s.targets[0].id: ast.literal_eval(s.value)
        for s in syntax.body
        if isinstance(s, ast.Assign)
        and isinstance(s.targets[0], ast.Name)
        and s.targets[0].id in ("ROLL", "PAIRS")
    }
    rows = data["ROLL"]
    assert len(rows) == 26 and all(len(row) == 36 for row in rows)
    runs = sum(sum(1 for _ in groupby(row)) for row in rows)
    # v81.S changes two instructions to one plus one new literal. The
    # replacement header address still has one pool word. Old tip+recipe = 128.
    extra = 32 + 52 + 28 + 16 + 64 - 128 + len(data["PAIRS"]) * ((2 * runs + 3) & ~3)
    assert runs == 90 and extra == 784
    print(
        "Gaps total",
        sum(b - a for a, b in gaps),
        "icon estimate",
        extra,
        "menu remaining",
        804 - extra,
    )
    return gaps


def get_size(fw, i):
    return int.from_bytes(fw[i : i + 4], "little")


def decoder(fw, other, packed=None):
    """Run HP's original wrapper and decoder. Alternate input stays in scratch RAM."""
    u = machine(fw)
    u.mem_map(OUT - 4096, 0x28000)
    u.mem_map(0x1200000, 0x40000)
    u.mem_map(SAMPLE, 0x6000)
    heap = 0x1200000
    live = set()
    hits = []
    if other:
        assert get_size(fw, 0x144A58) == 1
        assert get_size(fw, 0x1A0A3C) == E + 0x56A58
        assert get_size(fw, 0x56A54) == 0x4A57
        src, length = E + 0x56A58, 0x4A57
        pc, end = E + 0x1A0968, STOP
    else:
        src, length = B + 0x481BC, 23960
        pc, end = B + 0x24BAC, B + 0x24C94
    original = bytes(u.mem_read(src, length))
    unpacked = zlib.decompress(original)
    assert len(unpacked) == SIZE
    if packed is not None:
        assert len(packed) < length and zlib.decompress(packed) == unpacked
        u.mem_write(SAMPLE, packed.ljust(length, b"\xa5"))

    def intercept(cpu, at, size, data):
        nonlocal heap
        arg = cpu.reg_read(R)
        if at == B + 0x449D4:
            assert (arg, cpu.reg_read(R + 2), cpu.reg_read(R + 3)) == (OUT, src, length)
            assert get(cpu, cpu.reg_read(R + 1), "I") == SIZE
            if packed is not None:
                cpu.reg_write(R + 2, SAMPLE)
            hits.append(at)
            return
        if at == B + 0x16280:
            assert 0 < arg <= 65536
            live.add(heap)
            cpu.reg_write(R, heap)
            heap += (arg + 7) & ~7
            assert heap <= 0x1240000
        elif arg:
            live.remove(arg)
        cpu.reg_write(PC, cpu.reg_read(LR))

    for pos in (0x16280, 0x16208, 0x449D4):
        u.hook_add(UC_HOOK_CODE, intercept, begin=B + pos, end=B + pos)

    def unexpected(cpu, access, addr, size, value, ctx):
        raise AssertionError(
            f"Read past stream at {addr:#x} from {cpu.reg_read(PC):#x}"
        )

    if packed is not None:
        u.hook_add(
            UC_HOOK_MEM_READ,
            unexpected,
            begin=SAMPLE + len(packed),
            end=SAMPLE + length - 1,
        )
    if not other:
        u.hook_add(UC_HOOK_MEM_READ, unexpected, begin=B + 0x4CDF0, end=B + 0x4DF54 - 1)
    u.mem_write(OUT - 32, b"\xa7" * (SIZE + 64))
    u.reg_write(R, OUT)
    u.reg_write(LR, STOP)
    u.reg_write(SP, STACK)
    u.emu_start(pc, end, count=30000000)
    assert u.reg_read(PC) == end and not live and hits == [B + 0x449D4]
    assert (
        bytes(u.mem_read(OUT - 32, SIZE + 64)) == b"\xa7" * 32 + unpacked + b"\xa7" * 32
    )
    assert bytes(u.mem_read(src, length)) == original
    return unpacked


def resources(fw):
    sys.path.insert(0, str(ROOT / "build/film-v8-1/tools"))
    import zopfli.zlib as packer

    decoder(fw, False)
    raw = decoder(fw, True)
    packed = packer.compress(raw, numiterations=25)
    assert decoder(fw, True, packed) == raw
    end = (0x56A58 + len(packed) + 3) & ~3
    spare = (0x5B4AF & ~3) - end
    print(
        f"Second stream {0x4A57} -> {len(packed)}, {spare} aligned bytes at {end:06X}, HP decode identical"
    )
    return end, 0x5B4AC


# Half-open, aligned file offsets. Never grant a new region just because
# the decoder found zeros or the emulated scenarios happened to miss it.
# Reserve 8 bytes at public entry points for return/branch instructions.
# A caller needing more than a short guard reduces these estimates.
SLOTS = {
    "DPOF write": [(0x292490, 0x29262C)],
    "Share write": [(0x292634, 0x292884), (0x292890, 0x2929C4)],
    "Share read": [(0x293E8C, 0x293F5C)],
    "Share import": [(0x29545C, 0x2955D0)],
    # Keep DP queue APIs, entry wrapper, shared literals and debug strings.
    "Direct Print": [(0x2A86D8, 0x2A88EC), (0x2A8958, 0x2A8F44), (0x2A8FA0, 0x2A9290)],
    # Retain the separate title function.
    "Help": [(0x25D374, 0x25E1E4)],
    "DPOF read": [(0x293CFC, 0x293E84)],
    # Do not include the callback at 294E18, helpers or message strings.
    "Share parser": [(0x294C7C, 0x294E18)],
    # Keep the entire front section with the callback pointer and literals.
    "Movie": [(0x28F7D4, 0x291224)],
}


VIDEO_AUDIO = (0x143318, 0x143898)


def data_records(fw):
    """Prove which branch-like words are inside row-coded bitmaps or profile data."""
    spans = []
    for desc in (0x15FAD4, 0x15FAF4, 0x160834, 0x160944):
        tag, width, height, flags, fg, address = struct.unpack_from(
            "<4HII", fw, desc - 12
        )
        assert (tag, flags, fg) == (0x811, 0, 255)
        p = address - E
        for _ in range(height):
            x = 0
            while x < width:
                token = fw[p]
                n = (token & 127) + 1
                x += n
                p += 1 + (n if token & 128 else 1)
            assert x == width
        spans.append((address - E, p))
    assert get_size(fw, 0x4D870) == B + 0x4DCD0
    assert all(fw[i + 11] == 0 for i in range(0x4DCD0, 0x4DD6C, 12))
    spans.append((0x4DCD0, 0x4DD6C))
    # Follow the DspManager selector, then the descriptor loop down to
    # the transfer call. Stop before any DSP hardware interaction.
    from probe_af_ae import run

    u = machine(fw)
    assert b"DspManager.cpp" in fw[0x2AF62C:0x2AF674]
    for index, ref, src in [(0, 0xC8C74, 0xBD2F0), (4, 0x11BBE4, 0x10C2A4)]:
        u.reg_write(SP, STACK)
        u.reg_write(R + 7, index)
        run(u, E + 0x2AF4E0, E + 0x2AF4FC)
        first = get(u, STACK, "I") - E
        assert first == get_size(fw, 0xBB510 + 8 * index) - E
        assert (ref - 8 - first) % 12 == 0
        for desc in range(first, ref - 7, 12):
            assert get_size(fw, desc + 4) & 0xFFFF
        u.reg_write(R + 5, E + ref - 8)
        run(u, E + 0x32F368, E + 0x32F360)
        assert u.reg_read(R) == E + ref - 8
        base = get_size(fw, ref) - E
        assert base <= src < base + 2000 and get_size(fw, ref - 4) == 1000
        assert get_size(fw, ref - 12) == E + base + 2000
        spans.append((base, base + 2000))
    return spans


def sounds(fw):
    """Compare registration with/without the two movie sounds, keeping all other IDs."""
    from probe_af_ae import start
    from probe_analog_io import simulate

    u = machine(fw)
    rows = []

    def register(obj, number, ptr, length):
        assert obj == 0x19000
        rows.append((number, ptr - E, length))
        return 1

    def omit(cpu, pc, size, ctx):
        cpu.reg_write(PC, E + 0x196140)

    def run():
        start(u, 0x196080, 0x19000, 0)
        baseline = rows.copy()
        assert [x[0] for x in baseline] == [2, 5, 1, 4, 6, 7, 3, 8, 9]
        assert baseline[4:6] == [(6, 0x143318, 704), (7, 0x1435D8, 704)]
        assert fw[0x1961E4:0x1961F4].startswith(b"B:\\VIDEND.SND\0")
        assert fw[0x1961F4:0x196204].startswith(b"B:\\VIDSTART.SND\0")
        rows.clear()
        hook = u.hook_add(UC_HOOK_CODE, omit, begin=E + 0x196108, end=E + 0x196108)
        try:
            start(u, 0x196080, 0x19000, 0)
        finally:
            u.hook_del(hook)
        assert rows == baseline[:4] + baseline[6:]
        assert all(p + n <= VIDEO_AUDIO[0] or p >= VIDEO_AUDIO[1] for _, p, n in rows)
        print("Video audio 1408 conditional, seven other registrations unchanged")

    simulate(u, {0x1C5A3C: register}, run)


def budget(fw):
    from probe_feature_space import RANGES, references

    hits = references(fw)
    all_ranges = sorted((lo, hi) for _, lo, hi in RANGES)
    slots = sorted(pair for spans in SLOTS.values() for pair in spans)
    for spans in (all_ranges, slots):
        assert all(lo < hi and (lo | hi) % 4 == 0 for lo, hi in spans)
        assert all(b <= c for (_, b), (c, _) in pairwise(spans))

    def inside(p, spans):
        return any(a <= p < b for a, b in spans)

    assert all(inside(p, all_ranges) for lo, hi in slots for p in range(lo, hi, 4))
    # Keep the conservative schedule separate. Do not ignore a cross-range
    # dependency unless both source and target retire together.
    sources = {}
    verified = data_records(fw) + [VIDEO_AUDIO]
    removed = set()
    for name, spans in SLOTS.items():
        incoming = [
            (src, dst, k)
            for rows in hits.values()
            for src, dst, k in rows
            if inside(dst, spans) and not inside(src, spans)
        ]
        removed.update(src for src, _, _ in incoming if inside(src, verified))
        sources[name] = {src for src, _, _ in incoming if not inside(src, verified)}
        assert all(kind == "B" for _, _, kind in incoming), incoming
    unresolved = {name: s for name, s in sources.items() if s}
    assert removed == {
        0xA5530,
        0xA56E8,
        0xA5724,
        0x8C2D0,
        0x8C438,
        0x143350,
        0x8CD08,
        0x8CE70,
        0x4DD4C,
        0xBD2F0,
        0x10C2A4,
    }
    assert not unresolved, unresolved
    # Also check unaligned matches, the T/D records and the outer wrapper.
    # The five matches in B/E straddle adjacent words, including two
    # monotonically increasing offsets in a font table.
    raw = set()
    for m in re.finditer(b"\x08", fw):
        i = m.start() - 3
        if (
            i >= 0
            and not inside(i, slots)
            and inside((get_size(fw, i) & ~1) - E, slots)
        ):
            raw.add(i)
    assert raw == {
        0x1512C6,
        0x1E42EA,
        0x1E432E,
        0x25408E,
        0x2FDF3E,
        0x3A96B4,
        0x432C42,
        0x432C86,
    }, raw
    assert struct.unpack_from("<II", fw, 0x1512C4) == (0x81E, 0x829)
    for src in (0x1E42EA, 0x1E432E, 0x25408E, 0x2FDF3E):
        assert all(fw[src + j] >> 4 == 14 for j in (1, 5))
    # Wrapper copies have different relative BL targets between these pairs.
    for pos in (0x1E42E8, 0x1E432C):
        assert fw[pos : pos + 8] == fw[pos + 0x24E958 : pos + 0x24E960]
    assert fw[0x396931:0x396940] == b"Ar18ChiDataTble"
    assert 0x396949 + int.from_bytes(fw[0x396945:0x396949], "big") > 0x3A96B8
    for p in (
        0x292884,
        0x292888,
        0x29288C,
        0x28F7C0,
        0x28F7D0,
        0x294E18,
        0x294F34,
        0x2A88EC,
        0x2A8F44,
        0x2A8F58,
        0x2A8F9F,
        0x25E1E4,
    ):
        assert not inside(p, slots)
    total = sum(b - a for a, b in all_ranges)
    net = sum(b - a for a, b in slots)
    narrow = 0
    for name, spans in SLOTS.items():
        amount = sum(b - a for a, b in spans)
        print(
            name,
            amount,
            "conditional",
            " ".join(f"{a:X}..{b:X}" for a, b in spans),
        )
        if name != "Movie":
            narrow += amount
    print(
        "Gross",
        total,
        "reserved",
        total - net,
        "video code",
        net - narrow,
        "other code",
        narrow,
        "conditional total",
        net,
    )
    assert (total, net, narrow) == (17276, 15928, 9192)
    return slots


def trace(fw, slots, gaps, resource):
    from unittest.mock import patch

    import probe_analog
    import probe_analog_display
    import probe_analog_fast
    import probe_analog_io
    import probe_analog_menu
    import probe_analog_ui
    import probe_share_usb
    from unicorn import UC_HOOK_MEM_WRITE

    def execute(cpu, pc, size, ctx):
        raise AssertionError(f"Execution in {ctx} at {pc:#x}")

    def memory(cpu, access, addr, size, value, ctx):
        raise AssertionError(f"Access in {ctx} at {addr:#x} from {cpu.reg_read(PC):#x}")

    def watched(image):
        u = machine(image)
        # Native ARM accesses only. Python mocks are outside CPU tracing.
        for a, b in slots + gaps + [resource]:
            base = B if a < 0x560EC else E
            for event, cb in [
                (UC_HOOK_CODE, execute),
                (UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, memory),
            ]:
                u.hook_add(
                    event,
                    cb,
                    user_data=f"{a:X}..{b:X}",
                    begin=base + a,
                    end=base + b - 1,
                )
        return u

    for test in (probe_analog, probe_analog_io):
        test.check(watched(fw))
    for module in (
        probe_analog_ui,
        probe_analog_menu,
        probe_analog_fast,
        probe_analog_display,
    ):
        with patch.object(module, "machine", watched):
            module.check(fw)
    u = watched(fw)
    probe_analog_ui.prepare(u)

    # Isolate the movie initializer, preserve the next service and flag.
    def skip_movie(cpu, pc, size, ctx):
        cpu.reg_write(PC, E + 0x1BF144)

    from probe_af_ae import start

    hook = u.hook_add(UC_HOOK_CODE, skip_movie, begin=E + 0x1BF0E0, end=E + 0x1BF0E0)
    calls = []
    try:
        probe_analog_io.simulate(
            u, {0x20197C: lambda *_: calls.append(1) or 0}, lambda: start(u, 0x1BF0D0)
        )
        assert calls == [1] and get(u, probe_analog_ui.ROOT + 0x21D, "B") == 1
    finally:
        u.hook_del(hook)
    u.mem_protect(0x8367000, 0x2000, probe_share_usb.RW)
    probe_share_usb.direct_print(u, True)
    probe_share_usb.background(u, True)
    probe_share_usb.transport(u, True)
    probe_share_usb.buttons(u)
    print("No candidate access in monitored scenarios")
    # Positive controls. A real instruction inside the candidate and a
    # literal read from a deliberately over-wide range must both trip.
    for off, extra, expected in [
        (0x25D374, [], "Execution"),
        (0x292A38, [(0x29288C, 0x292890)], "Access"),
    ]:
        slots.extend(extra)
        try:
            trial = watched(fw)
            trial.emu_start(E + off, E + off + 4, count=1)
        except AssertionError as exc:
            assert str(exc).startswith(expected), exc
        else:
            raise AssertionError("Missing range alarm")
        finally:
            if extra:
                slots.pop()
    print("Both range alarms verified")


def check(fw):
    import probe_single_click

    assert IMAGES[hashlib.sha256(fw).hexdigest()] == "v8.1"
    sounds(fw)
    probe_single_click.check(fw)
    slots = budget(fw)
    gaps = existing(fw)
    resource = resources(fw)
    audio = probe_single_click.RETIRED
    assert any(lo <= VIDEO_AUDIO[0] < VIDEO_AUDIO[1] <= hi for lo, hi in audio)
    slots.extend(audio)
    assert sum(b - a for a, b in slots) == 24776
    print(
        "Conditional budget with shared click and planned icon",
        24776 + sum(b - a for a, b in gaps) - 784 + resource[1] - resource[0],
    )
    trace(fw, slots, gaps, resource)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python -B tests/probe_storage_budget.py existing-v8.1.fwi"
        )
    check(Path(sys.argv[1]).read_bytes())

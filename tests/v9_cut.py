"""R707 FILM 9: remove sharing, printing, movie and Help entry paths.

Only uses an in-memory v8.2 bytearray. All constants are FWI file offsets.
Base SHA-256 must be checked by the top-level builder before combining patches.
"""

from struct import pack_into, unpack_from

HELP = (0x25D374, 0x25E1E4)
MOVIE = (0x28F7D4, 0x291224)
# DPOF writer body, after the 8-byte return stub.
GLUE, LIMIT = 0x292490, 0x29262C
KEYS = (41, 43, 44, 46)
# The constructor calls and table assignments at 0x173308..0x173504
# identify each state. Never remove the slots of the state pointer table.
REDIRECT = {
    # Movie S1 or record -> DisplayOff
    0x31: 0x10,
    0x33: 0x10,
    0x43: 0x10,
    0x44: 0x10,
    # PanoramaCapture and PanoramaIR -> normal still live view.
    0x49: 0x20,
    0x4E: 0x20,
    # MPEG playback, AudioRecord, PrintSelection, RedeyeCorrectionState
    # and PanoramaPreview -> Playback. Existing files are left untouched.
    0x53: 0x50,
    0x54: 0x50,
    0x55: 0x50,
    0x57: 0x50,
    0x70: 0x50,
    # DPInit, DP, DPError, DPPlayback incl. aliases -> PCConnect.
    0xC0: 0xD0,
    0xC1: 0xD0,
    0xC2: 0xD0,
    0xC4: 0xD0,
    0xC5: 0xD0,
    0xC6: 0xD0,
    0xC7: 0xD0,
}
HELP_LOOKUPS = (
    0x284B10,
    0x284BF8,
    0x284D0C,
    0x284DE8,
    0x284EA8,
    0x284F68,
    0x285028,
    0x2850E8,
    0x2851A8,
    0x2852D0,
    0x285440,
    0x285500,
)
# 0x291974 stays intact. The UI always needs an allocated table, even when empty.
DISABLE = (
    0x295614,
    0x294C74,
    0x1DE0B8,
    0x1DE398,
    0x292E30,
    0x295454,
    0x291398,
    0x295270,
    0x295294,
    0x291FD4,
    0x292488,
    0x29262C,
    # Copy-count and destination edits, bulk edits, global mark counters.
    0x294944,
    0x294654,
    0x294760,
    0x2944F0,
    0x294A44,
    0x29384C,
    0x293960,
    # Direct Print job factory, subscription, queue, task, messaging.
    0x2A81CC,
    0x2A85A8,
    0x2A8600,
    0x2A8694,
    0x2A9290,
    0x304B04,
    # Movie task creation, queue, subscription, task wrapper and task body.
    0x28F418,
    0x28F578,
    0x28F640,
    0x28F68C,
    0x28F6A4,
    0x28F6D4,
    # Help dialog, text builder and standalone Help openers.
    0x25CBB0,
    0x25D36C,
    0x25C170,
    0x25F080,
)
NO_FILE = (0x292094, 0x2920E4, 0x293CF4, 0x293E84)
EMPTY_PAIR = (0x292FE8, 0x293388)
EMPTY_ONE = (0x293474, 0x293A64)
MOV0, RET = 0xE3A00000, 0xE12FFF1E


def word(image, offset):
    return unpack_from("<I", image, offset)[0]


def branch(src, dst, op=0xEA):
    gap = dst - src - 8
    assert gap % 4 == 0 and -(1 << 25) <= gap < (1 << 25)
    return (op << 24) | ((gap >> 2) & 0xFFFFFF)


def apply(fw):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    assert isinstance(fw, bytearray) and len(fw) == 4504812
    touched = set()

    def write(addr, *words):
        for i, value in enumerate(words):
            p = addr + 4 * i
            assert p % 4 == 0 and p not in touched
            touched.add(p)
            pack_into("<I", fw, p, value)

    def patch(addr, old, new):
        assert word(fw, addr) == old, (hex(addr), hex(word(fw, addr)), hex(old))
        write(addr, new)

    def replace(addr, *words):
        assert word(fw, addr) == 0xE1A0C00D and word(fw, addr + 4) >> 16 == 0xE92D, hex(
            addr
        )
        write(addr, *words)

    for addr in DISABLE:
        replace(addr, MOV0, RET)
    for addr in NO_FILE:
        replace(addr, MOV0 + 1, RET)
    # SHARENEW.XML absent: clear first output byte, return HP 'not found'.
    replace(0x1DE8B8, MOV0, 0xE5C10000, MOV0 + 0x16, RET)
    # Return empty counts even if flags from an older card are still in RAM.
    for addr in EMPTY_PAIR:
        replace(addr, 0xE3A02000, 0xE5802000, 0xE5812000, MOV0, RET)
    for addr in EMPTY_ONE:
        replace(addr, 0xE3A02000, 0xE5802000, MOV0, RET)

    # Keep HP power guard, DEVICEID, file manager and following startup tasks.
    # DP handle = 0, skip job factory and callback. No service is launched.
    assert word(fw, 0x1BEFA4) == branch(0x1BEFA4, 0x2A81CC, 0xEB)
    assert word(fw, 0x1BEFB4) == branch(0x1BEFB4, 0x2A85A8, 0xEB)
    patch(0x1BEF98, 0xE59011C8, 0xE3A01000)
    patch(0x1BEF9C, 0xE2802F7A, 0xE58011E8)
    patch(0x1BEFA0, 0xE3A00064, branch(0x1BEFA0, 0x1BEFB8))
    # USBStill base vtable instead of derived DPS vtable, both constructors.
    for addr in (0x1C0D84, 0x2FED90):
        patch(addr, branch(addr, 0x303930, 0xEB), branch(addr, 0x306DA4, 0xEB))
    # VideoWrite is launched separately. Retain the subsequent 0x20197C call.
    assert word(fw, 0x1BF144) == branch(0x1BF144, 0x20197C, 0xEB)
    patch(0x1BF0E4, 0xE2800008, 0xE3A01000)
    patch(0x1BF0E8, branch(0x1BF0E8, 0x28F418, 0xEB), 0xE5801008)
    patch(0x1BF0EC, 0xE5940000, branch(0x1BF0EC, 0x1BF144))
    # Remove the last direct branch from the disabled task into payload space.
    patch(0x28F74C, branch(0x28F74C, MOVIE[0]), branch(0x28F74C, 0x28F72C))

    # Dock PrintBtn (26) doubles as Transfer. Preserve the USB branch
    # at 0x17D208 including its return state. Skip only the printer case.
    patch(0x17D250, 0xE3100004, branch(0x17D250, 0x17D340))
    # Drop physical and remote keys after HP records button status.
    # Local Share (6), USB detection, Flash and power are not filtered.
    cursor = GLUE

    def emit(*values):
        nonlocal cursor
        write(cursor, *values)
        cursor += 4 * len(values)
        assert cursor <= LIMIT

    patch(0x1B9424, 0xE28D4004, branch(0x1B9424, cursor))
    for k in KEYS:
        emit(0xE3550000 | k, branch(cursor + 4, 0x1B96A8, 0x0A))
    emit(0xE28D4004, branch(cursor + 4, 0x1B9428))

    # Both state-dispatch sites must see a consistent event AND table index.
    # R12 holds HP's GetState method. Keep it intact. R3 gets the event pointer.
    patch(0x1BCFAC, 0xE3C014FF, branch(0x1BCFAC, cursor, 0xEB))
    emit(0xE1A03005, branch(cursor + 4, cursor + 12))
    patch(0x1BD12C, 0xE3C014FF, branch(0x1BD12C, cursor, 0xEB))
    emit(0xE1A0300A, 0xE3C014FF)  # mov r3,sl / bic r1,r0,#0xff000000
    # Discard stale fields of redirected events only. Preserve every other
    # event byte, e.g. USB, release, still exposure and menu parameters.
    for target in sorted(set(REDIRECT.values())):
        for i, old in enumerate(k for k, v in REDIRECT.items() if v == target):
            emit((0xE3510000 if i == 0 else 0x13510000) | old)  # cmp, cmpne
        emit(
            0x03A01000 | target,
            branch(cursor + 4, cursor + 32, 0x1A),
            0xE3810540,
            0xE5830000,
            0xE3A02000,
            0xE5832004,
            0xE5832008,
            0xE583200C,
        )
        # Success and fall-through both reach the next group. Target IDs are
        # disjoint from all input groups.
    assert not set(REDIRECT).intersection(REDIRECT.values())
    emit(RET)

    # Four tabs only. Older saved tab index 4 is redirected to Capture.
    # Initialise the dormant fifth pointer for HP's null-safe release loop.
    patch(0x263980, 0xE3550005, 0xE3550004)
    patch(0x263988, 0xE59D3030, branch(0x263988, cursor))
    emit(MOV0, 0xE5840118, 0xE59D3030, branch(cursor + 12, 0x26398C))
    patch(0x263A44, 0xE1A0A002, branch(0x263A44, cursor))
    emit(0xE3520004, 0x31A0A002, 0x23A0A000, 0x23E06000, branch(cursor + 16, 0x263A48))
    patch(0x263D48, 0xE3560005, 0xE3560004)
    patch(0x264220, 0xE3A02004, 0xE3A02003)
    patch(0x264288, 0xE3500004, 0xE3500003)
    # Omit only the explicit localized Help token. The 5MP RAW row remains.
    for addr in HELP_LOOKUPS:
        assert word(fw, addr - 4) == 0xE3A00045
        patch(addr, branch(addr, 0x282F64, 0xEB), MOV0)
    # Color uses the separate v8.2 vector, including a nonlocalized Help label.
    patch(0x4D104, 0x0804B6B8, 0)
    # Skip complete dialog routes. A null result from HP's allocating
    # constructor alone would still cause an assert followed by a dereference.
    for addr, old, end in [
        (0x25A840, 0xE1A00004, 0x25ABA0),
        (0x25E7D8, 0xE59F9338, 0x25E990),
        (0x264440, 0xE5941128, 0x264944),
        (0x2645C4, 0xE1D420FC, 0x264944),
        (0x26464C, 0xE1D420FC, 0x264944),
        (0x264820, 0xE5941128, 0x264944),
        (0x265110, branch(0x265110, 0x25CBB0, 0xEB), 0x265178),
    ]:
        patch(addr, old, branch(addr, end))
    return {"cut_words": len(touched), "cut_glue_bytes": cursor - GLUE}

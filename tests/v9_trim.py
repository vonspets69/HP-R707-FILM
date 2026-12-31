"""V9 menu, sound and service changes for the pinned R707 Film v8.2 layout.

Addresses are file offsets. Run only on a bytearray in the parent builder.
"""

import hashlib
import struct

E = 0x08000000 - 0x2984
NOP = 0xE1A00000
CLICK = 0x142B18
FREE_SOUNDS = ((0x142518, CLICK), (CLICK + 256, 0x1448A8))
PLAYBACK = (0, 1, 2, 5, 7, 9)
SETUP = (0, 1, 2, 3, 4, 5, 7, 8, 9, 10)


def branch(p, dest):
    delta = dest - p - 8
    assert delta % 4 == 0 and -(1 << 25) <= delta < (1 << 25)
    return 0xEA000000 | ((delta // 4) & 0xFFFFFF)


def apply(fw):
    if not __debug__ or not isinstance(fw, bytearray) or len(fw) != 4504812:
        raise ValueError("Expected R707 firmware bytearray and enabled assertions")

    def replace(p, old, new):
        found = struct.unpack_from("<I", fw, p)[0]
        assert found == old, (hex(p), hex(found), hex(old))
        struct.pack_into("<I", fw, p, new)

    def skip(p, old, target):
        replace(p, old, branch(p, target))

    # Construct only retained rows. Native drawing, scrolling, focus restore
    # and deletion use the actual vector and its reduced count.
    replace(0x26142C, 0xE3A0C00A, 0xE3A0C006)
    replace(0x261438, 0xE3A00028, 0xE3A00018)
    for p, q in [(0x261620, 0x261680), (0x2616B0, 0x2616E0), (0x261710, 0x261740)]:
        skip(p, 0xE5946000, q)
    for p, i in [(0x2616AC, 3), (0x26170C, 4), (0x261764, 5)]:
        replace(p, 0xE5860000 + 4 * PLAYBACK[i], 0xE5860000 + 4 * i)

    # Preserve Image Info and Rotate's per-image availability and Delete's
    # read-only checks. Bypass writes to the removed widgets entirely.
    for p in (0x263234, 0x263254):
        replace(p, 0xE5911014, 0xE591100C)
    skip(0x263288, 0xE5940000, 0x2632AC)
    replace(0x2632B0, 0xE590001C, 0xE5900010)
    skip(0x2632B8, 0xE5940000, 0x2632C4)
    replace(0x2632E8, 0x15D50190, 0x03A00001)  # moveq r0, #1
    replace(0x2632EC, 0x13500000, 0x13A00000)  # movne r0, #0
    skip(0x2632F0, 0x0A000009, 0x263354)
    replace(0x263358, 0xE591101C, 0xE5911010)
    skip(0x263360, 0xE5940000, 0x263374)
    skip(0x263384, 0xE5940000, 0x263390)
    replace(0x263394, 0xE590001C, 0xE5900010)
    skip(0x2633AC, 0xE5940000, 0x2633B8)
    skip(0x2633DC, 0xE5940000, 0x2633F4)
    replace(0x2633F8, 0xE590001C, 0xE5900010)

    # Drop TV, retaining the USB options and Language action ID 7.
    replace(0x261A74, 0xE3A0C00B, 0xE3A0C00A)
    replace(0x261A80, 0xE3A0002C, 0xE3A00028)
    skip(0x261C60, 0xE1A03005, 0x261C80)
    replace(0x261C88, 0xE58A0018, NOP)
    skip(0x261C9C, 0xE5903024, 0x261CB0)
    for p, i in [(0x261CC8, 6), (0x261DEC, 7), (0x261E14, 8), (0x261E3C, 9)]:
        replace(p, 0xE5860000 + 4 * SETUP[i], 0xE5860000 + 4 * i)
    skip(0x263728, 0xE5951330, 0x263730)
    replace(0x263734, 0xEA000389, NOP)
    replace(0x26373C, 0xE59A001C, 0xE59A0018)
    replace(0x26379C, 0x15900020, 0x1590001C)
    replace(0x263818, 0xE5900020, 0xE590001C)

    # HP's OK tables include a leading slot for the tab at index -1.
    for p, code, entries, order in [
        (0x264508, "H", (270, 6, 7, 9, 14, 16, 18, 20, 29, 31, 193), PLAYBACK),
        (0x264794, "B", (107, 3, 5, 7, 9, 11, 16, 18, 20, 22, 24, 30), SETUP),
    ]:
        fmt = "<" + str(len(entries)) + code
        assert struct.unpack_from(fmt, fw, p) == entries
        compact = [entries[0], *(entries[i + 1] for i in order)]
        compact.extend([entries[0]] * (len(entries) - len(compact)))
        struct.pack_into(fmt, fw, p, *compact)
    replace(0x2644F0, 0xE350000A, 0xE3500006)
    replace(0x264780, 0xE350000B, 0xE350000A)

    # Slot 0 and all 9 later registrations reference the same original Click.
    # Keep one descriptor per ID so volume and playback positions are separate.
    assert fw[0x1961A4:0x1961B4].startswith(b"B:\\CLICK.SND\0")
    assert struct.unpack_from("<I", fw, 0x1961A0)[0] == E + CLICK
    replace(0x19619C, E + 0x142518, E + CLICK)
    replace(0x195F7C, 0xE3A03E60, 0xE3A03F40)
    replace(0x195F8C, 0xE1A0C00D, 0xE59F220C)  # ldr r2, [pc, #0x20c]
    replace(0x195F90, 0xE92DDFF2, 0xE3A03F40)
    skip(0x195F94, 0xE24CB004, 0x1C5A3C)
    replace(0x196224, E + 0x1444A8, E + CLICK)
    replace(0x196238, E + 0x1445A8, E + CLICK)
    for p in (0x1960BC, 0x1960D8, 0x1960F4, 0x196110, 0x19612C, 0x196148):
        inst = struct.unpack_from("<I", fw, p)[0]
        assert inst & 0xFFFFF000 == 0xE2862000
        replace(p, inst, 0xE1A02006)

    # Remove the recorder task and driver call. The player remains intact.
    # v8.2 already takes the released-shutter continuation after both samples.
    for p in (0x1979CC, 0x197A0C):
        assert struct.unpack_from("<I", fw, p)[0] == 0xE3A00000
    replace(0x1FCBE0, 0xEB00038F, NOP)
    replace(0x1FCD0C, 0xE1A0C00D, 0xE3A00000)
    replace(0x1FCD10, 0xE92DDB00, 0xE12FFF1E)
    # No Image Advisor request, waiting bit or worker.
    skip(0x1841D0, 0xE1A00004, 0x183B3C)
    # Also retire Panorama Stitch, with its preview dispatcher blocked before
    # HP sets the transition bit. Neither worker has a live command source.
    skip(0x183BE4, 0xE5950000, 0x183B3C)
    skip(0x1BEFD8, 0xE59F02B8, 0x1BEFF0)

    # The physical Mode key walks a dynamically constructed circular list.
    # Omit node 7 at construction, leaving the firmware numbers of Document
    # (8) and My Mode (9) unchanged in both directions.
    skip(0x1A2418, 0xE3A0000C, 0x1A2448)
    # Capture > My Shooting Mode. Eight options, with Document in slot 7.
    replace(0x260CD8, 0xE3A0C009, 0xE3A0C008)
    replace(0x260D58, 0xE5830054, NOP)
    replace(0x260D60, 0xE5830060, 0xE5830054)
    # The popup uses string IDs 0x47 and 0x49..0x50. End it after Document.
    replace(0x285404, 0xE3A0004F, 0xE3A00050)
    replace(0x285420, 0xE3A00050, 0xE3A00000)
    skip(0x285424, 0xEBFFF6CE, 0x285444)
    replace(0x25BCF4, 0xE3550008, 0xE3550007)
    replace(0x25BD0C, 0x2E2C241C, 0x362C241C)  # Document footer

    # Reuse only the Playback constructor bodies skipped above. All code
    # remains inside HP's ARM text region. Earlier bank B has a +0x14c bias.
    for a, b, sha in [
        (
            0x261624,
            0x261680,
            "49a31d76f96e8f6ae0d3d42cd21e629832133f70466fb966bc0594ae4fbd765d",
        ),
        (
            0x2616B4,
            0x2616E0,
            "d4bd98c78bfa4d0218e87f88f8e555f3d41943817078dc5fb05e7a0fb958bbeb",
        ),
        (
            0x261714,
            0x261740,
            "8037f00ad203465248395d38c42e3c88312e5002952a408c70db14a6c456807d",
        ),
    ]:
        assert hashlib.sha256(fw[a:b]).hexdigest() == sha

    def hook(p, old, target, instructions, resume=None, eq=False):
        bias = 0x14C if p < 0x560EC else 0
        replace(p, old, branch(p + bias, target) & (0x0FFFFFFF if eq else 0xFFFFFFFF))
        end = target + len(instructions) * 4
        back = branch(end, resume if resume is not None else p + bias + 4)
        struct.pack_into(
            "<" + "I" * (len(instructions) + 1), fw, target, *instructions, back
        )

    # Map persisted Document to visible row 7 and retired Panorama to Auto.
    # Keep the underlying HP mode enumeration stable.
    hook(
        0x259DD4,
        0xE2870FD1,
        0x261624,
        [
            0xE5975344,
            0xE3550007,
            0x03A05000,
            0x83A05007,
        ],
        0x259EB4,
    )
    hook(
        0x262F18,
        0xE5951344,
        0x26163C,
        [
            0xE5951344,
            0xE3510007,
            0x03A01000,
            0x83A01007,
        ],
    )
    # Translate popup OK, inline edit and its resulting action 0x2D back
    # to HP's Document. This is deliberately scoped to My Shooting Mode.
    hook(
        0x25B428,
        0xE1D42AB4,
        0x261650,
        [
            0xE1D42AB4,
            0xE3520007,
            0x03A02008,
        ],
    )
    hook(
        0x264A14,
        0x058CA344,
        0x261660,
        [
            0xE35A0007,
            0x03A0A008,
            0xE58CA344,
            0xE3500000,
        ],
        eq=True,
    )
    hook(
        0x264A98,
        0xE1D522F0,
        0x2616B4,
        [
            0xE1D522F0,
            0xE351002D,
            0x03520007,
            0x03A02008,
        ],
    )
    # Catch a legacy Panorama setting on boot, on My Mode restore from
    # nonvolatile settings and on in-session profile reload.
    hook(
        0x1A26D4,
        0xE59D0004,
        0x2616C8,
        [
            0xE59D0004,
            0xE3500007,
            0x03A00000,
            0x058D0004,
        ],
    )
    hook(
        0x186AC,
        0x05840344,
        0x261714,
        [
            0xE3500007,
            0x03A00000,
            0xE5840344,
        ],
        eq=True,
    )
    hook(
        0x28B4E0,
        0x0582133C,
        0x261724,
        [
            0xE3510007,
            0x03A01000,
            0xE582133C,
        ],
        eq=True,
    )

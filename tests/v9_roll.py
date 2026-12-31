"""Wire the Analog roll journal to R707 UI dequeue and the still JPEG writer."""

from struct import pack_into, unpack_from

E = 0x08000000 - 0x2984
HOOKS = {
    0x19861C: (0x1BF7A4, "review_timer"),
    0x19863C: (0x1BF7A4, "review_timer"),
    0x1BCF64: (0x1BD420, "roll_dequeue"),
    0x198090: (0x201C2C, "roll_register"),
    0x2189C4: (0x1F31C8, "roll_begin"),
    0x1D018C: (0x16008, "roll_close"),
    0x1D0290: (0x160A8, "roll_rename"),
    0x1F3424: (0x1D01B4, "roll_finish"),
}
for pc in (
    0x1F3544,
    0x1F3630,
    0x1FA118,
    0x1FA4E4,
    0x1FA570,
    0x1FA5EC,
    0x1FA660,
    0x1FABA4,
    0x1FABBC,
    0x1FADD4,
    0x1FAE74,
):
    HOOKS[pc] = (0x1D53A4, "roll_write")


def apply(fw, sym):
    for site, (original, name) in HOOKS.items():
        old = 0xEB000000 | (((original - site - 8) >> 2) & 0xFFFFFF)
        assert unpack_from("<I", fw, site)[0] == old, hex(site)
        delta = sym[name] - E - site - 8
        assert -0x2000000 <= delta < 0x2000000 and not delta % 4
        pack_into("<I", fw, site, 0xEB000000 | ((delta >> 2) & 0xFFFFFF))

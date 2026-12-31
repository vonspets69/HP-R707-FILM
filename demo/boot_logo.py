"""Generate a standalone 320x240 R707 boot test pattern. No HP assets or fonts."""

import zlib

import numpy as np

START = 0x481BC
SIZE = 23960
RAW = 320 * 240 * 2


def slot(frame):
    if len(frame) != RAW:
        raise ValueError("Expected a 320x240 UYVY frame")
    stream = zlib.compress(frame, 9)
    if len(stream) > SIZE:
        raise ValueError("Boot resource exceeds the fixed decoder input length")
    return stream.ljust(SIZE, b"\0")


def to_uyvy(rgb):
    if rgb.shape != (240, 320, 3) or rgb.dtype != np.uint8:
        raise ValueError("Expected 320x240 RGB8")
    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    u, v = [
        a.reshape(240, 160, 2).mean(axis=2)
        for a in ((b - y) * 0.564334, (r - y) * 0.713267)
    ]
    # Conservative studio swing to keep both common LCD interpretations legible.
    y = 16 + y * 219 / 255
    return (
        np.rint(
            np.stack(
                [128 + u * 224 / 255, y[:, ::2], 128 + v * 224 / 255, y[:, 1::2]],
                axis=2,
            )
        )
        .clip(0, 255)
        .astype("u1")
        .tobytes()
    )


def film_frame():
    """Analytic, hand-drawn wordmark with a safe border for LCD cropping."""
    s = 4
    y, x = np.ogrid[: 240 * s, : 320 * s]
    x = (x + 0.5) / s
    y = (y + 0.5) / s
    bg = np.array([9.0, 17.0, 22.0])
    glow = np.maximum(0, 1 - ((x - 155) / 195) ** 2 - ((y - 112) / 155) ** 2)
    rgb = bg + glow[:, :, None] * [9.0, 16.0, 17.0]
    base = rgb.copy()
    cream = (248, 238, 211)
    colors = [(31, 157, 152), (239, 180, 69), (245, 111, 51), (217, 60, 55)]

    def rect(x0, y0, w, h, r=0, coord=x):
        a = np.abs(coord - x0 - w / 2) - w / 2 + r
        b = np.abs(y - y0 - h / 2) - h / 2 + r
        return (
            (a <= r)
            & (b <= r)
            & (np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2 <= r * r)
        )

    def paint(mask, color=cream):
        rgb[mask] = color

    def cut(mask):
        rgb[mask] = base[mask]

    # Slanted HP nameplate.
    u = x + (y - 68) * 0.16
    paint(rect(60, 55, 50, 24, 3, u))
    cut(
        rect(69, 60, 4, 14, 0, u)
        | rect(79, 60, 4, 14, 0, u)
        | rect(69, 65, 14, 4, 0, u)
    )
    cut(rect(87, 60, 4, 14, 0, u) | rect(87, 60, 14, 10, 3, u))
    paint(rect(91, 63, 6, 4, 1, u))
    for j, c in enumerate(colors):
        paint(rect(114 + 37 * j, 55, 34, 24, 0, u), c)
    # R707, drawn on a common angled grid.
    u = x + (y - 116) * 0.16

    def box(a, b, w, h, r=0):
        return rect(a, b, w, h, r, u)

    paint(box(60, 86, 15, 59) | box(60, 86, 46, 36, 9) | box(60, 86, 15, 24))
    paint(
        (y >= 116)
        & (y < 145)
        & (u >= 77 + (y - 116) * 0.52)
        & (u < 94 + (y - 116) * 0.52)
    )
    cut(box(75, 98, 16, 12, 2))

    def seven(a):
        paint(
            box(a, 86, 45, 13)
            | box(a, 86, 13, 20)
            | (
                (y >= 98)
                & (y < 145)
                & (u >= a + 28 - (y - 98) * 0.53)
                & (u < a + 45 - (y - 98) * 0.53)
            )
        )

    seven(113)
    paint(box(163, 86, 46, 59, 11))
    cut(box(178, 98, 16, 35, 3))
    seven(215)

    # Widely spaced FILM lettering.
    def bar(a, b, w, h):
        return rect(a, b, w, h)

    paint(bar(109, 158, 4, 16) | bar(109, 158, 14, 4) | bar(109, 165, 11, 3))
    paint(bar(137, 158, 4, 16))
    paint(bar(156, 158, 4, 16) | bar(156, 170, 14, 4))
    paint(
        bar(183, 158, 4, 16)
        | bar(199, 158, 4, 16)
        | (
            (y >= 158)
            & (y < 171)
            & (np.abs(x - 193) >= np.maximum(0, 6 - (y - 158) * 0.68))
            & (np.abs(x - 193) < 10 - (y - 158) * 0.68)
        )
    )
    paint(bar(55, 165, 42, 2) | bar(215, 165, 42, 2), (114, 143, 143))
    samples = np.rint(rgb.reshape(240, s, 320, s, 3).mean(axis=(1, 3))).astype("u1")
    return to_uyvy(samples)

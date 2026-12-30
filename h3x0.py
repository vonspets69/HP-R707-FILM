"""Read the 320 x 240 H3X0 preview from an R707 JPEG."""

import struct

import numpy as np


def unpack(jpeg):
    if jpeg[:2] != b"\xff\xd8":
        raise ValueError("Expected JPEG")
    pos = 2
    chunks = {}
    while pos + 4 <= len(jpeg) and jpeg[pos] == 255:
        tag = jpeg[pos + 1]
        if tag in (218, 217):
            break
        size = int.from_bytes(jpeg[pos + 2 : pos + 4], "big")
        if size < 2 or pos + size + 2 > len(jpeg):
            raise ValueError("Invalid length")
        payload = jpeg[pos + 4 : pos + 2 + size]
        pos += size + 2
        if tag == 228 and payload.startswith(b"H3X0"):
            fmt, w, h, one, idx, total = struct.unpack_from(">6I", payload, 4)
            if (
                (fmt, w, h, one, total) != (4, 320, 240, 1, 3)
                or idx not in (1, 2, 3)
                or idx in chunks
            ):
                raise ValueError("Unexpected H3X0 header")
            chunks[idx] = payload[28:]
    if len(chunks) != 3:
        raise ValueError("Missing H3X0 segments")
    return np.frombuffer(b"".join(chunks[i] for i in range(1, 4)), np.uint8).reshape(
        240, 160, 4
    )

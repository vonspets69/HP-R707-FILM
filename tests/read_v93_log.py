"""Decode HP clock ticks into milliseconds, including wraparound."""

from pathlib import Path
import sys


def timings(data):
    rate = shot = image = paint = 0
    for line in data.splitlines():
        version, tag, *fields = line.split()
        if version != b"R93" or len(fields) != 4:
            raise ValueError("Invalid R93 record")
        stamp, state, a, b = [int(x, 16) for x in fields]
        if tag == b"SHOT":
            shot, rate, image, paint = stamp, a, 0, 0
        if tag == b"TIME":
            image, paint = a, b
        if tag == b"JPEG" and rate:

            def ms(t, base):
                return round(((t - base) & 0xFFFFFFFF) * 1000 / rate)

            yield dict(
                used=state & 255,
                status=state >> 24,
                writer=hex(b),
                shot_to_image_ms=ms(image, shot) if image else None,
                image_to_display_ms=ms(paint, image) if paint and image else None,
                image_to_jpeg_ms=ms(a, image) if image else None,
                shot_to_jpeg_ms=ms(a, shot),
            )
            rate = 0


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.name.lower() not in ("r93log.txt", "simulated-r93log.txt"):
        raise SystemExit("Expected R93LOG.TXT")
    for result in timings(path.read_bytes()):
        print(result)

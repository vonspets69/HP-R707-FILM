"""Self-contained synthetic APP7 test. No photographs required."""

import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from extract_hp_raw import extract
from r707 import convert, profile, rawpy


def segment(data):
    return b"\xff\xe7" + struct.pack(">H", len(data) + 2) + data


class TestR707(unittest.TestCase):
    def test_roundtrip(self):
        w, h = 2608, 1968
        pixels = np.arange(w * h, dtype="<u2").reshape(h, w) % 4096
        tags = {
            256: w,
            257: h,
            258: 16,
            259: 1,
            273: 110,
            277: 1,
            278: h,
            279: pixels.nbytes,
        }
        hdr = b"II*\0" + struct.pack("<IH", 8, len(tags))
        hdr += b"".join(
            struct.pack("<HHII", k, 4, 1, v) for k, v in tags.items()
        ) + bytes(4)
        self.assertEqual(len(hdr), 110)
        from PIL import Image

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / "synthetic.jpg"
            Image.new("RGB", (16, 16)).save(path)
            jpeg = path.read_bytes()
            with self.assertRaises(ValueError):
                extract(path)
            chunks = segment(b"ASTARTOFBOX002" + hdr) + b"".join(
                segment(row.tobytes()) for row in pixels
            )
            path.write_bytes(jpeg[:2] + chunks + jpeg[2:])
            out = convert(path)
            with rawpy.imread(str(out)) as d:
                np.testing.assert_array_equal(
                    d.raw_image, np.array(profile["inverse"])[pixels]
                )
                np.testing.assert_array_equal(d.raw_pattern, [[0, 1], [3, 2]])
            out.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                convert(path)
            self.assertEqual(out.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()

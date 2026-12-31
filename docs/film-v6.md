# Film v6 startup image

V6 keeps the v5 camera application and replaces only the startup picture.
The [v7 Color update](film-v7.md) preserves this picture byte for byte.
The original PNG and assembled v6 file are excluded from Git. The downloadable v7 firmware contains the encoded startup picture.

## Check a local picture

Use the archived v5 build in `build/film-v5/R707-FILM-OFFLINE-UNVERIFIED.fwi`
and the original HP 2.00.24 image in `../HP-R707/unpacked/tahiPP1t.fwi`.
Run the following command at the repository root in the ARM test environment.

```sh
python -B tests/check_boot_logo.py my-picture.png
```

Provide a single opaque 320 × 240 RGB8 PNG in sRGB. Omit the PNG argument
to use the built-in geometric test pattern. The check saves local previews
and a report in `build/boot-logo`. It never writes a firmware file.

The converter packs pixels as UYVY 4:2:2, then compresses 153,600 bytes
with zlib. The stream must fit the 23,960-byte slot at file offset
`0x481bc`. The reference stream occupies 21,265 bytes. The test replays
the HP ARM decoder and checks the decoded frame, guard bytes, and all
firmware bytes outside the slot. The LCD and flash hardware are untested.

## Private v6 build

With the archived v4 regression fixture and four local APP7 photos, run
`python -B tests/build_v6.py my-picture.png a.JPG b.JPG c.JPG d.JPG`.
The builder creates a local file in `build/film-v6` after verification.
It refuses to overwrite an existing build. A different picture will not
match the specific v6 reference digest used in the v7 regression test.

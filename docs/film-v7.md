# Film v7 for HP Photosmart R707

The six additions follow X-TRA 400 in Capture → Color. Each name is also
written to EXIF ImageDescription. The [Fujifilm X-T5 manual](https://app.fujifilm-dsc.com/en-int/manual/x-t5/menu_shooting/image_quality_setting/)
provides the names and design goals. The R707 matrices and tone curves are
independent approximations. They have not been calibrated against Fujifilm cameras.

| Menu and EXIF | R707 rendering target |
|---|---|
| ASTIA/SOFT | Bright midtones, gentle contrast, soft pink highlights |
| CLASSIC Neg. | Cool shadows, warm highlights, pronounced contrast |
| REALA ACE | Near-neutral colors with firm contrast |
| ETERNA BLEACH BYPASS | Strong desaturation, deep shadows, cool grays |
| PRO Neg. Hi | Warm portraits with stronger shadow contrast |
| PRO Neg. Std | Reduced saturation and gentle portrait gradations |

The seven earlier palettes, HP effects, v6 startup image, ISO behavior and
Image Quality RAW + JPEG selection are retained. The live viewfinder remains
in Full Color for film looks. Check the saved JPEG and its embedded previews.

## Experimental update for the R707 only

[Film v7 release and firmware download](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v7)

The downloaded `tahiPP1t.fwi` contains the custom startup picture and modified
HP 2.00.24 firmware. It is an unofficial build. The v5 device test does not
establish v7 compatibility. A failed update can leave the camera unusable.
Recovery after an interrupted write is unverified.

- File size in bytes is 4,504,812.
- SHA-256 is `e280e5595ebd7abe0518d14c5332ac5a96f75aa41b4b0549e49e8c0e08b5b804`.
- The source archives do not include the firmware asset.

## Private offline build

Use the repository's Zig and Python test environment with the stock 2.00.24
image, archived v4 and [v6](film-v6.md) builds and four local APP7 test captures. Run from
the repository root. Replace the sample JPEG paths with the local fixtures.

```sh
python -B demo/link_color.py ../HP-R707/unpacked/tahiPP1t.fwi zig --packed --out-dir build/film-v7
python -B demo/compile_arm.py zig build/film-v7/film-arm.elf
python -B tests/build_v7.py a.JPG b.JPG c.JPG d.JPG
```

The builder checks the v6 digest and imports its exact splash. The original private v6 file is required for this reference build. A custom PNG changes the digest. Only the
2,116-byte Film area may differ from v6. The tested build uses 2,085 bytes.
The output and report stay under `build/film-v7`. Keep the stock package, intermediate binaries and private test captures local.

The emulator checks 240 directed transitions, 272 browse/restore pairs,
32 Color and quality combinations, and 156 comparisons of the main JPEG,
APP4 preview and EXIF thumbnail settings against the C model. UI services
use simulated font metrics. Actual label fit, scrolling, hardware stability
and recovery after an interrupted update are unverified.

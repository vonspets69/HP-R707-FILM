# HP R707 FILM

A digital film experiment for the 2004 HP Photosmart R707. Extract an embedded sensor mosaic, develop a DNG and compare five original film looks with the camera JPEG.

**Film v2 is experimental.** The first build reached Capture → Color on an R707, then crashed when the owner confirmed Silver. The [ARMv4T correction](docs/startup.md#first-device-test-and-color-correction) passed [all 72 switches between the nine selectable rows](tests/check_color_ok.py) in TI925T emulation. The owner reported that v2 ran on the camera but Live View could stay monochrome. A [preview correction](docs/menu.md#live-view-on-the-camera) has passed emulation and awaits a device test.

This repository contains the [firmware source](firmware/README.md), tests and desktop tools. HP firmware, assembled update files and personal photos stay private. Recovery after an interrupted update remains unverified.

## Capture

Use a backed-up SD card and stable power. This undocumented option was observed on one camera. Allow at least 25 MB free for the test.

1. Put an empty file named `ENRAW.XYZ` in the root of the SD card. Check that the name has no extra .txt suffix.
2. Safely disconnect storage, restart the camera and take a single 5 MP still. Wait for writing to finish.
3. Copy the original JPEG to a writable folder on your computer. Re-saving or sending it through a photo service can strip the embedded data.
4. To return to ordinary captures remove only the marker file and restart.

The test JPEG was 12,475,536 bytes. The extractor checks the APP7 structure and dimensions, since file size alone cannot identify a valid sample.

## Develop

Use Python 3.12. In a terminal at the project root run

```sh
python -m venv .venv
```

Activate with `.venv\\Scripts\\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` in a POSIX shell. Then run

```sh
python -m pip install -r requirements.txt
python filmi.py "path/to/your.JPG"
```

Open the generated `*-filmi/index.html` locally. Compare with Normal using the top button and select looks with the arrow keys. On Windows you can also drop the original JPEG onto `R707-Filmi.cmd`. The interface is in Finnish.

| Mode | Output |
| --- | --- |
| Normal | Camera JPEG preview |
| RAW | Developed mosaic using the experimental profile |
| Slide | Saturated slide colors |
| Street | Restrained color, cool shadows |
| Evening | Warm light and soft shadows |
| Harbor | Blue-green shadows |
| Silver | Monochrome |

The DNG is written next to the input. Different existing DNGs are protected. Repeated runs refresh the preview folder. Keep the original JPEG for its EXIF, HP metadata and original sample codes. The DNG profile assumes RGGB, a fixed white balance, and an estimated black level. See [measurements and limitations](docs/raw.md).

## Other commands

- `python extract_hp_raw.py photo.JPG` saves the embedded TIFF and little-endian .raw.
- `python r707.py photo.JPG` writes DNG only. Also accepts the extracted .raw or .tif.
- `python calibrate.py photo.JPG` prints fit diagnostics using the extracted same-stem .raw alongside the JPEG. Use a scene with dark patches. It does not update the profile.
- `python cube.py developed.jpg look.cube result.png` applies a local normalized 3D LUT to an sRGB image. The LUT should expect sRGB input and produce sRGB output. Sizes 2–65, unit domain, red index fastest. No log encoding or gamut conversion is applied.
- `python -m unittest discover -s tests -p "test_dng.py"` runs synthetic round-trip tests.

The looks are original interpretations. Fujifilm publishes [camera-specific video LUTs](https://www.fujifilm-x.com/en-gb/support/download/lut/) and [film simulation descriptions](https://www.fujifilm-x.com/global/products/film-simulation/). A camera-specific F-Log transform is unsuitable for direct use on an R707 sRGB preview. No third-party LUTs, camera firmware or personal photos are included.

[Suomenkielinen pikaohje](docs/fi.md)

## Camera menu development

**Capture → Color** keeps Full Color, Black & White and Sepia. It adds Evening, Harbor, Silver, Slide, Street and RAW + JPEG before Help. The selection runs in the ARM and browser demos. [Startup and recovery findings](docs/startup.md) explain the remaining hardware work.

[Build the offline Capture → Color menu](docs/menu.md) to try the C selection logic in a browser. No camera connection needed.

[Pixel formats and H3X0 demo](docs/pixel-path.md) · Run the C film pipeline on the embedded 320 × 240 preview from an original R707 JPEG.

[ARM processing before JPEG](docs/arm.md) · Test the capture matrix, tone curves and full-resolution RGB edit path in ARM emulation.

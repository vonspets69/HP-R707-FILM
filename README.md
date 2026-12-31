# HP R707 FILM

A digital film experiment for the 2004 HP Photosmart R707. Extract an embedded sensor mosaic, develop a DNG and compare seven film looks with the camera JPEG.

**[Film v5 passed a seven-shot test on one R707](docs/film-v5.md#camera-test).** Each JPEG, its 320 × 240 preview and its 160 × 120 EXIF thumbnail matched the selected look. Acros was monochrome at all three sizes. The owner reported no freezes during this series. Longer-term stability remains unverified.

This repository contains the [firmware source](firmware/README.md), tests and desktop tools. HP firmware, assembled update files and personal photos stay private. Recovery after an interrupted update remains unverified.

## Film v3 through v5 capture

Choose **Capture → Color** for the JPEG look. Select **Image Quality → 5MP RAW + JPEG** to retain the sensor mosaic inside the same file. Selecting an ordinary JPEG preset clears the RAW flag. Keep ENRAW.XYZ off the card for a JPEG default. Each new JPEG uses EXIF ImageDescription for the selected Color label. ISO remains independent.

In v5, press **OK** to apply Color. The live viewfinder uses Full Color for film looks. Both previews stored in the JPEG use the [v4 palettes](docs/film-v4.md).

## Stock capture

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
| Velvia 100 | Deep shadows and vivid slide color |
| Provia 100F | Softer color and more open shadows |
| X-TRA 400 | Higher black point and cool shadows |
| Classic Chrome | Restrained color |
| Nostalgic Neg. | Amber highlights |
| Eterna Cinema | Gentle contrast |
| Acros | Monochrome |

The DNG is written next to the input. Different existing DNGs are protected. Repeated runs refresh the preview folder. Keep the original JPEG for its EXIF, HP metadata and original sample codes. The DNG profile assumes RGGB, a fixed white balance, and an estimated black level. See [measurements and limitations](docs/raw.md).

## Other commands

- `python extract_hp_raw.py photo.JPG` saves the embedded TIFF and little-endian .raw.
- `python r707.py photo.JPG` writes DNG only. Also accepts the extracted .raw or .tif.
- `python calibrate.py photo.JPG` prints fit diagnostics using the extracted same-stem .raw alongside the JPEG. Use a scene with dark patches. It does not update the profile.
- `python cube.py developed.jpg look.cube result.png` applies a local normalized 3D LUT to an sRGB image. The LUT should expect sRGB input and produce sRGB output. Sizes 2–65, unit domain, red index fastest. No log encoding or gamut conversion is applied.
- `python -m unittest discover -s tests -p "test_dng.py"` runs synthetic round-trip tests.

Velvia 100, Provia 100F and X-TRA 400 are compact approximations fitted to [M-Film tables](https://github.com/HNGSeries/mfilm-canon-film-simulation/tree/main/ml-dev/films/spektra) derived from [spektrafilm by Andrea Volpato](https://github.com/andreavolpato/spektrafilm). Modified by M-Film and HP R707 FILM under [CC BY-SA 4.0](profiles/SPEKTRAFILM_LICENSE.txt). Keep the [change history](profiles/CHANGELOG.txt) with the profiles. The other four looks interpret [Fujifilm's descriptions](https://fujifilm-dsc.com/en/manual/x-t5/menu_shooting/image_quality_setting/). The [original fits](docs/film-v3.md) were retuned for v4. Fidelity to physical film or a Fujifilm camera has not been measured.

[Suomenkielinen pikaohje](docs/fi.md)

## Camera menu development

**Capture → Color** keeps Full Color, Black & White and Sepia. Seven looks follow the stock entries. The selection runs in the ARM and browser demos. [Startup and recovery findings](docs/startup.md) explain the remaining hardware work.

[Build the offline Capture → Color menu](docs/menu.md) to try the C selection logic in a browser. No camera connection needed.

[Pixel formats and H3X0 demo](docs/pixel-path.md) · Run the C film pipeline on the embedded 320 × 240 preview from an original R707 JPEG.

[ARM processing before JPEG](docs/arm.md) · Test the capture matrix, tone curves and full-resolution RGB edit path in ARM emulation.

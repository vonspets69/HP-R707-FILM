# HP R707 FILM

**[Download FILM v11.5 TEST](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v11.5)** with the [Fuji startup screen and Acros defaults](docs/film-v115.md).

![Fuji startup screen](demo/v115/fuji.png)

**[Download FILM v11.4 TEST](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v11.4)** for the HP Photosmart R707. [Menu memory, Fast Save and Auto ISO+](docs/film-v114.md). Experimental firmware can leave the camera unable to boot.

**[Download FILM v10.3 TEST](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v10.3)** for the HP Photosmart R707. [Release notes and verification](docs/film-v103.md). ARM emulation passed. Camera testing is pending. Flashing experimental firmware may leave the camera unable to boot.

A digital film experiment for the 2004 HP Photosmart R707. Extract an embedded sensor mosaic, develop a DNG and compare seven film looks with the camera JPEG.

**[Film v9.2 camera test and build notes (FI)](docs/film-v92-fi.md)** — One HP Photosmart R707 completed a 12-frame Velvia 100 roll. The camera logged 12 successful JPEG saves and no SD errors. The 09/12 counter request was missing. An early half-press reproduced the gap in [ARM emulation](tests/check_v92_counter.py). The physical cause remains unconfirmed.

In v9.2 the green **FUJIFILM Analog Mode** tab uses a film-frame icon. Choose Film, Frames and the remaining settings, then confirm Mode with OK. See the [v9.1 build prerequisites](docs/film-v9-fi.md) and [v9.2 log reader](tests/read_v92_log.py). This experimental source update includes no v9 firmware binary or personal camera files.

**[Film v8.1 development sources](docs/film-v8-fi.md)** separate Capture → FILM settings from Color. The [v8 effects](demo/v8.S), [v8.1 menus](demo/v81.S) and [desktop bracketing tool](bracket_v8.py) are available for development. Camera samples show issues with portrait vignetting and embedded previews. The v8.2 base used for v9 includes the FILM icon and Vignette Off label.

**[Autofocus and Auto ISO research](docs/af-ae-fi.md)** includes a [read-only ARM experiment](tests/probe_af_ae.py) for the existing v7 and v8.1 images. Precision AF, Low Light AF and Smart Auto ISO are proposals tested with synthetic inputs. They are not camera menu options.

**[Film v7 adds six looks to Capture → Color](docs/film-v7.md).** The camera menu offers 13 film looks alongside Full Color, Black & White and Sepia. V7 retains the [v6 startup image](docs/film-v6.md). ARM emulation covered all 240 changes between the 16 settings, EXIF names and both saved previews.

**[Film v5 passed a seven-shot test on one R707](docs/film-v5.md#camera-test).** Each JPEG, its 320 × 240 preview and its 160 × 120 EXIF thumbnail matched the selected look. Acros was monochrome at all three sizes. The owner reported no freezes during this series. Longer-term stability remains unverified.

This repository contains the [firmware source](firmware/README.md), tests and desktop tools. The [Film v7 prerelease](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v7) provides the modified R707 update as a separate download. The original HP package and personal photos stay out of the repository. **Experimental firmware can leave the camera unable to boot. Recovery after an interrupted update remains unverified.**

## Film v7 capture

Choose **Capture → Color** for the JPEG look. Select **Image Quality → 5MP RAW + JPEG** to retain the sensor mosaic inside the same file. Selecting an ordinary JPEG preset clears the RAW flag. Keep ENRAW.XYZ off the card for a JPEG default. Each new JPEG uses EXIF ImageDescription for the selected Color label. ISO remains independent.

Press **OK** to apply Color. The live viewfinder uses Full Color for film looks. The main JPEG and both saved previews use the committed look. The desktop gallery below still displays the original seven looks.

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

Velvia 100, Provia 100F and X-TRA 400 are compact approximations fitted to [M-Film tables](https://github.com/HNGSeries/mfilm-canon-film-simulation/tree/main/ml-dev/films/spektra) derived from [spektrafilm by Andrea Volpato](https://github.com/andreavolpato/spektrafilm). Modified by M-Film and HP R707 FILM under [CC BY-SA 4.0](profiles/SPEKTRAFILM_LICENSE.txt). Keep the [change history](profiles/CHANGELOG.txt) with the profiles. The other ten camera looks interpret [Fujifilm's descriptions](https://fujifilm-dsc.com/en/manual/x-t5/menu_shooting/image_quality_setting/). The [original fits](docs/film-v3.md) were retuned for v4. Fidelity to physical film or a Fujifilm camera has not been measured.

[Suomenkielinen pikaohje](docs/fi.md)

## Camera menu development

**Capture → Color** keeps Full Color, Black & White and Sepia. Thirteen looks follow the stock entries. The selection runs in the ARM and browser demos. [Startup and recovery findings](docs/startup.md) explain the remaining hardware work.

[Build the offline Capture → Color menu](docs/menu.md) to try the C selection logic in a browser. No camera connection needed.

[Pixel formats and H3X0 demo](docs/pixel-path.md) · Run the C film pipeline on the embedded 320 × 240 preview from an original R707 JPEG.

[ARM processing before JPEG](docs/arm.md) · Test the capture matrix, tone curves and full-resolution RGB edit path in ARM emulation.

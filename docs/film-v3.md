# Film v3 on HP R707

The packed build tested on TI925T has SHA-256 `114c598bb796169866325a8bec559ad48e305661afda991329108d5ba9f25487`. The [v3 test](../tests/check_v3.py) reads the serialized build and the private original 2.00.24 image. Run `python -B tests/check_v3.py` from the repository root after the packed test with the original at `../HP-R707/unpacked/tahiPP1t.fwi`. Only the emulator has been tested with v3.

## Capture

* Color has three HP choices and seven JPEG looks. A film selection requests HP Full Color for Live View. ISO is independent. A film name containing 100 or 400 does not set the camera ISO.
* Image Quality uses selector 0x58, list 0x6A, setting 0x36. HP's five presets and Custom keep their original indices. The extra row before Help selects HP preset zero with RAW enabled. A standard JPEG preset turns RAW off. ENRAW.XYZ still enables it at startup. The user can extract the APP7 sensor mosaic from the original JPG when it is present.
* EXIF IFD0 tag 0x010E (ImageDescription) records the committed Color row at write time. It occupies the first directory entry, with its ASCII string at TIFF offset 350 inside HP's reserved space. The writer uses the JPEG path with an empty directory. HP Make, Model and subsequent data offsets stay fixed. Existing photos are unchanged. The label records selection only. It cannot verify the rendered pixels, and externally restored My Mode settings may disagree with the session state.

## Profile sources and fit

[Andrea Volpato's spektrafilm](https://github.com/andreavolpato/spektrafilm) supplied the models. [M-Film](https://github.com/HNGSeries/mfilm-canon-film-simulation/tree/main/ml-dev/films/spektra) rendered 33³ RGB tables. HP R707 FILM fitted three of them to the R707 matrix and channel curves. These three derived profiles are [CC BY-SA 4.0](../profiles/SPEKTRAFILM_LICENSE.txt). Keep the [change log](../profiles/CHANGELOG.txt) with them. The other four looks use independent recipes.

To reproduce the comparison, put the five upstream files velvia100.tab, provia100f.tab, pro400h.tab, c200.tab and xtra400.tab in build/mfilm-tables. Run `python tests/fit_mfilm.py`. The script verifies their hashes, assumes display sRGB, performs a Cineon lookup with tetrahedral interpolation, and sets nominal white to 247 to allow for the limited input range. It fits 3,375 RGB samples with extra weight on neutrals, then evaluates a separate 32³ grid. Numbers below are absolute channel errors on an 8-bit scale relative to the white-adjusted tables.

| Color | Mean | 95th percentile |
| --- | ---: | ---: |
| Velvia 100 | 9.68 | 26.66 |
| Provia 100F | 8.18 | 21.48 |
| X-TRA 400 | 11.91 | 33.15 |

A 3×3 matrix and three seven-point curves cannot reproduce the full 3D response. The profiles cover color and tone only. Grain, halation and automatic ISO changes are omitted. No measurement against real film or a Fujifilm camera has been made.

## Checks and limitations

The tests use simulated UI and storage services. They exercised 90 Color changes, 110 highlight/restore pairs, six standard or custom preset indices, RAW on and off, and 20 EXIF combinations. The original HP APP7 routine requested unchanged sample bytes for four local captures. Physical button handling, scrolling, live display, Custom submenu behavior, real JPEG output, card writing and interrupted-update recovery still require hardware evidence.

For a comparison, use a stationary subject including neutral, red, green and blue surfaces. Keep lighting, white balance, ISO and exposure as consistent as possible. Compare Full Color with each of the three adapted profiles. Read ImageDescription and check for APP7 separately on a RAW + JPEG capture. A visible EXIF name alone does not demonstrate a color change.

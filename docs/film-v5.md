# Film v5 • Saved previews and Color stability

Experimental R707 build based on HP 2.00.24. The update file read back from the SD card matched the emulator-tested build, SHA-256 `3559649405270fa7bcea6efdc3269298a350459a14d03082f403082de596f80b`.

## Camera test

The owner installed v5 on one R707 and reported no freezes while taking seven 2592 × 1952 JPEGs of the same subject. Each exposure used flash, ISO 100, f/2.8 and approximately 1/60 s. All seven main images and both embedded images per shot matched their EXIF ImageDescription look in the comparison below. Acros had equal red, green and blue values at all three sizes.

| Look | 320 × 240 H3X0 error | 160 × 120 EXIF error |
| --- | ---: | ---: |
| Nostalgic Neg. | 4.64 | 7.13 |
| Eterna Cinema | 3.39 | 5.25 |
| Acros | 4.19 | 6.88 |
| Velvia 100 | 5.11 | 7.42 |
| Classic Chrome | 4.20 | 6.49 |
| Provia 100F | 4.25 | 6.72 |
| X-TRA 400 | 4.79 | 7.60 |

Each error is the mean absolute difference per RGB channel on a 0–255 scale. Compare the decoded preview with a box-filtered copy of its own main image at the same size. Each of the 14 previews was closest to its own main image among all seven shots. Across the six looks present in both series, H3X0 error fell from 16.2 to 4.3 and EXIF thumbnail error fell from 17.5 to 6.6. Framing varied between exposures.

To check the profile names, exclude the shot under test and estimate the scene colors from the other color JPEGs by inverting their labeled tone curves and matrices. Exclude Acros as a source because it discards chroma. Predict each of the seven looks and Full Color from those estimates. Use the median predicted RGB percentiles (5 through 95 in steps of 5) and rank by mean absolute difference to the tested image. The closest prediction agreed with the label in 21 of 21 comparisons. This checks consistency within the series. The other shots' labels inform the estimates, and there was no independent Full Color reference.

The series covered saved JPEGs only. Live display, RAW + JPEG on v5, long sessions and recovery after an interrupted update remain unverified. The cause of the earlier green screen remains open.

## Film v4 baseline

The owner reported three green-display freezes with different profiles. The first occurred at release or during saving. A freeze also occurred around the Color menu. No exception address or log was available. All six surviving 2592 × 1952 flash JPEGs decoded. Their EXIF names agreed with the best match among the original image, seven v3 and seven v4 predictions. X-TRA 400 was absent. The Acros main JPEG was monochrome while both embedded previews retained color.

## What changed

* Color applies on OK. Browsing and restoring Color no longer send temporary setting 0x38 to the camera. This also postpones native B&W and Sepia until OK. Other menus still use HP's hover code. Film modes use ordinary Full Color in the live viewfinder.
* HP's list setter can clear the focused item. With focus cleared by the original setter and a pending browse or OK event, v4 tried to read a field through a null pointer. The replay uses the HP vtable, index and item getters. The v5 Color handler skips the temporary lookup, and a missing focused child in the OK handler follows HP's existing no-selection exit. This is a reproducible fault under the tested conditions. Neither the event ordering nor a resulting green screen has been observed on hardware.
* The old JPEG hook wrote as much as 172 bytes below HP's local stack frame. The camera's stack budget is unknown. The new ARM routine uses only dead local slots from sp+0x24 through sp+0x67 and leaves sp unchanged. It stages the matrix and validates all inputs before publishing. The three paths use separate invocation-local scratch space. HP's nonzero native effects take precedence over a stale Film selection. Actual stack exhaustion in v4 remains unproven.
* The same integer matrix and tone conversion now runs before each of the three output submissions. All seven v4 palettes are unchanged. RAW handling, ISO and the EXIF description writer are unchanged. The committed profile is read per setup. A mode change concurrent with capture is outside this test.

## Output paths

Offsets below identify instructions in the local 2.00.24 image. The output assignments follow the original call sites, dimensions and descriptors. The camera test checked the resulting files.

| Output | HP path | Matrix, first curve |
| --- | --- | --- |
| Main JPEG | 0x2197e4 records HP's current effect. 0x219978 finishes setup. | 0x10881e, 0x10886c |
| Saved 320 × 240 preview | 0x21eee0 prepares the reduced image. The call at 0x21ef5c goes through 0x2177a4 and 0x21a4fc. The hook at 0x21a870 precedes the submit. | 0x10830c, 0x108324 |
| EXIF 160 × 120 JPEG | 0x201c9c resizes the reduced source. The call at 0x201d34 goes through 0x217730 and 0x21a8e0. The hook at 0x21ac70 precedes quantization table setup. | 0x10881e, 0x10886c |

## Verification

Run the packed link and packaging tests with the private stock backup and RAW fixtures. Keep the exact v4 build under `build/film-v4` as a reference. Run `python -B tests/check_v5.py`, `python -B tests/check_v3.py` and `python -B tests/check_recovery.py ../HP-R707` in the project environment. The standalone v5 hover test takes `--commit-only`.

The v5 replay compares 96 output setups across three paths, two matrix inputs and two stack alignments. It compares 448 full table blocks against v4 over all 4096 input levels with shared and independent tables, and checks invalid inputs and overflow. The UI tests cover 90 transitions and 110 browse/restore pairs. The packed tests check the original archive, allowed edits, both startup load orders and APP7 bytes. These checks do not model task scheduling, sensor, display controller, actual SD writes, flash-power transients or interrupted recovery.

For physical verification use a colored subject and compare Acros against Full Color. Decode the main JPEG, APP4 and EXIF thumbnail independently. All three Acros outputs should be neutral. Do not apply a second Film transform to an already styled preview. Check ordinary JPEG before testing RAW + JPEG. Stop on any freeze and record the operation, display, LED state and last complete file. No forced crash test is needed.

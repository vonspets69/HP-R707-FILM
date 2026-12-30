# HP R707 startup, Color and recovery

## First device test and Color correction

The owner reported a completed update and a working Color list on the R707. Confirming Silver with OK produced an alignment error. The first build used an ARM926EJ-S compiler target and CPU model. [TI's DM310 presentation](https://old.hotchips.org/wp-content/uploads/hc_archives/hc15/2_Mon/7.ti.pdf) identifies the ARM925 core. We now compile for ARM9TDMI (ARMv4T) and run the ARM tests on Unicorn's TI925T model.

The archived first build stops on an unsupported CLZ at `0x0809c754` when confirming Silver in TI925T emulation. The photographed `PC = 0xffff00e8` and `Bad Address = 0x00000093` are separately reproducible in HP's exception handler. Replaying the original vector copy, mapping the result at the high vectors and tracing from the prefetch abort vector reaches a word store with R0 equal to 0x93. The photo records a secondary failure. The original faulting instruction remains unknown. The owner subsequently reported that v2 ran on the device. The Silver confirmation has no separate controlled retest. See the [Live View finding](menu.md#live-view-on-the-camera).

Run `python -B tests/check_color_ok.py` after the packed test. Optionally add `--previous build/first-device-test/R707-FILM-OFFLINE-UNVERIFIED.fwi` for the private negative control. It fails on the previous build's CLZ as expected. The candidate must complete all 90 directed changes between ten selectable rows. All ten color outputs must differ for the test ramp. [Image Quality and EXIF](film-v3.md) have a separate test. The test resumes through the HP settings dispatcher and timer insertion with a simulated subscriber, clock and allocation. It checks the image setup separately. Actual UI services, peripheral behavior and live capture are outside this model.

## Fixed-size 2.00.24 application

The packed build places the complete Film extension inside the stock application extent. The private file `build/R707-FILM-OFFLINE-UNVERIFIED.fwi` is an offline test fixture. **Keep it off memory cards and do not install it.** Its outer header and original updater are preserved verbatim. Whether the camera accepts this changed content is unknown. The updater and the camera application are separate RAM programs. Neither test runs a cold boot.

### Reproduce locally

Use the [ARM dependencies](arm.md), your original image, and its ZIP backup. The optional JPEG arguments exercise the APP7 loop. The ELF, FWI, source image, ZIP and photos stay private.

```sh
python demo/link_color.py ../tahiPP1t.fwi --packed
python tests/check_packed.py ../tahiPP1t.fwi photo1.JPG photo2.JPG --backup ../R707-stock-2.00.24-backup.zip
```

The test writes `build/R707-packed-report.json`. Its status is separate from the negative control in `check_fwi.py`.

* Eight 36 × 26 RLE bitmap descriptors reference two identical sets of four bitmaps. The second set shares the first set's pixel data. The build checks all eight decoded images and the four literal pointers to the second set, including unaligned references. Computed references on real hardware remain untested.
* The 2,116-byte space contains 2,065 bytes of code, constants and state with Zig 0.13.0. All nine ARM destinations fall in this space. The stock entry, total size and segment lengths stay the same. A byte comparison checks everything outside the four pointers, nine branches and that space.
* The harness loads both application records directly from the assembled bytes. It runs the original zero-fill routine both before and after the simulated load of E. Both orders preserve the Film code. No extra Film memory is mapped.
* HP's Color dispatch supplies both the initial row and the later focus argument. The HP measurement and row loops create eleven requests with the correct selection and restore the original Color flag. Font sizing, widget allocation, focus and drawing services are simulated. The confirmation test enters the HP event branch with synthetic input, verifies the ten choices up to the setting call and checks that a different key and the English Help label skip that call. Localized Help and physical buttons still need testing.
* The page model executes two isolated HP loops with a synthetic block map and a dictionary for storage. The stock and packed bundles each contain 8,120 pages of 512 bytes. The byte comparison detects a one-bit difference in the simulated readback. This tests page order and readback only. No SD loader, flash driver, bad-block recovery, filesystem erase or hardware boot is exercised.
* The device reported PTP 2.00.24. No camera storage or settings were changed. The vendor update route requires physical operation of the shutter and power switch. The stock backup alone cannot establish recovery if startup fails.

## Separate-memory control build

The private ELF combines the inner camera application from an exact local HP image with our Color code. It runs in an isolated TI925T test environment. The build imports the two mapped application segments and relinks three call paths. It leaves the original update file untouched. It omits the firmware burner, boot loader, language package, and update container. It cannot be installed on a camera. The ELF, any extracted application and photos must stay private.

| Path | Observed in the linked application | Still open |
| --- | --- | --- |
| Color | HP list dispatch produces eleven UTF-16 entries including Help. HP sees only a native Color value. | Actual LCD layout, button events, confirming versus cancelling in every capture mode, summary labels and localized Help. |
| RAW + JPEG | The linked selection branch uses the HP RAW setter. The original size estimate increases by 10 MiB. The original RAW branch is taken. Selecting a standard JPEG quality preset restores normal size and bypass. | The camera also reads ENRAW.XYZ at startup. Initial state, concurrent capture and real media writes need a device test. |
| APP7 | The stock row loop issues 1,968 consecutive 5,216-byte requests for each of two decoded sensor strips. Both match byte for byte. | The test starts the row loop with supplied buffer descriptors and intercepts the writer. It does not record an exposure, generate metadata or write a card. |
| Five film looks | The original settings routine ends in the new film transform. A simulated memory bank receives five distinct mixes and three 129-point response arrays. | Real DM310 transfer timing, calibration and live view. |
| Full Color | Matrix and shared tone table match the original fixture before and after the look and RAW tests. | Power-cycle behavior and stored preferences. |

The tests use separate entry points and synthetic UI, stack and peripheral state. They model font and widget services and stop at the setting service boundary. The control linker places code and workspace in emulator-only memory. There is no evidence this space is usable on the camera. The independent browser preview implements highlight, accept and cancel. It cannot validate the camera's physical buttons.

## Reproduce

Use the [ARM dependencies and build instructions](arm.md). Keep your own unmodified 2.00.24 image outside the repository. The commands below use example local paths.

```sh
python demo/compile_arm.py
python tests/check_startup.py ../tahiPP1t.fwi
python tests/check_color.py build/film-arm.elf ../tahiPP1t.fwi
python demo/link_color.py ../tahiPP1t.fwi
python tests/check_linked.py build/R707-FILM-private.elf photo1.JPG photo2.JPG
python tests/check_fwi.py ../tahiPP1t.fwi build/R707-FILM-private.elf --backup ../R707-stock-2.00.24-backup.zip
```

Omit the JPEG arguments to run without the optional RAW row test. Both the original and the linked tests require Python assertions. Do not copy the resulting ELF to a memory card or rename it to FWI.

## What boots

In the local 2.00.24 distribution the outer Platform image is a RAM updater. It contains a second Platform record and an App segment. The updater references a bundle beginning at file position 0x2810, length 0x3F7000. There are TahitiPP text and demo resources as well. The two RAM images use the same load base, distinct entry points and separate build strings. The inner image is tagged 2.00.24. Both entry paths executed to the first unmapped peripheral read in Unicorn. The test never executes the updater's storage operations.

The self-diagnostic code searches a separate 16 KiB window for boot revision/build strings. The update file includes the search labels. This does not identify a complete boot loader backup, its SD support, or whether the card update can start after a broken camera application. The presence of an update file name in the running application's FileManager also cannot establish the behavior of a cold boot.

## Where the BOOT line comes from

The [HP manual, page 154](https://www.hp.com/ctg/Manual/c00093767.pdf#page=154) documents the blue self-diagnostics screen. Holding Flash alone during power-on selects CAMERA SELF-DIAGNOSTICS. That screen displays firmware and serial number. Right leads to CAMERA TESTS. Neither page is the BOOT view.

In the 2.00.24 normal startup path, HP's button table identifies Flash (17), Share (6) and Four Way Right (12). The [manual's rear controls](https://www.hp.com/ctg/Manual/c00093767.pdf#page=21) label the physical Flash and HP Instant Share buttons 13 and 8. The following route was reconstructed from stock code. The owner reported a BOOT reading after receiving these steps.

1. With the camera off, undocked and disconnected from USB, leave any update card out. Hold Flash and HP Instant Share together while switching on, then release them when the screen appears.
2. Only if the heading reads `Service Data(1)` or `Service Data(1) - HP`, press Right once. Expect `Service Data(2)`. Record only the BOOT field.
3. Switch off. If the screen differs, stop. Avoid OK, the shutter, reset options and tests.

The emulated trace supplies button readings and delivers the startup event directly to the service handler. Flash alone sends mode 1 and sets page state 2. Flash with Share sends mode 16 and sets state 1. One simulated Right event dispatches to separate routines, and only the service data path formats BOOT. The emulator does not model physical button timing or other startup paths.

The [REA CLI](https://github.com/morluto/rea) 7.2.0 decoded both reset vectors in the original 2.00.24 FWI. The updater jumps to `0x08424B7C` and the inner application to `0x0802692C`. The two base arguments below translate file offsets into RAM addresses by subtracting each vector offset from `0x08000000`. They say nothing about physical flash placement. The whole-file string scan found search markers but no filled boot revision or build string in the three encodings. Embedded or encoded data could be missed. REA's Linux-only Binwalk region scan was unavailable on Windows.

See the [NOR geometry, USB observations and service request in Finnish](boot-750.md).

The owner transcribed the BOOT field as `7,50 :20040120`. Preserve the comma and space as reported. The date is consistent with 20 January 2004 in HP's YYYYMMDD format. One synthetic combination of a revision and a build stamp reproduces this text in the stock reader. It does not establish the underlying bytes. A direct scan of the stock file found none of `7,50`, `7.50` or `20040120` in ASCII, UTF-16LE or UTF-16BE. This supplements REA's five-character minimum. The camera application has a separate FWBuildStamp starting with `20060410`. The two dates cannot establish update compatibility.

The application passes its cached `CIntFlashAMDTI` object to the diagnostic view. The method at vtable offset `0x54` returns `0x02000000`. The view searches 16 KiB starting there for `BLRevTag: `, optionally followed on screen by the first eight characters of `BLBuildStamp: `. It falls back to `BootLoader ` and finally `not found`. This range describes a version search. The size of the loader, the chip capacity and the location of update validation remain open.

Reproduce from the repository root with Python, Unicorn, pyelftools and a local install of `rea-agents@7.2.0` in a private sibling directory. Keep all JSON and firmware outside source control.

```powershell
$dir = (Resolve-Path ../HP-R707/rea).Path
$cli = "$dir/node_modules/rea-agents/scripts/rea.mjs"
$stock = (Resolve-Path ../HP-R707/unpacked/tahiPP1t.fwi).Path
node $cli inspect-firmware-vector-table $stock --architecture arm-a-r --base-address 0x07ffffd8 --vector-table-offset 40 --no-retain --json | Set-Content -Encoding utf8 "$dir/updater-arm.json"
node $cli inspect-firmware-vector-table $stock --architecture arm-a-r --base-address 0x07ffd7c8 --vector-table-offset 10296 --no-retain --json | Set-Content -Encoding utf8 "$dir/camera-arm.json"
node $cli inspect-file-strings $stock --min-length 5 --encodings utf-8 --encodings utf-16le --encodings utf-16be --detail complete --no-retain --json | Set-Content -Encoding utf8 "$dir/stock-strings-all.json"
python -B tests/check_boot_info.py $stock $dir
```

The test checks the stock hash and REA reports. It executes selected HP diagnostic instructions with a mock driver instance, skips RTOS and UI initialization, and uses five synthetic memory windows. It checks the resulting text against a separate ASCII reader. No camera data was read by the emulator.

The connected R707 reported 2.00.24 and no vendor operations or advertised flash export over PTP. Its ten listed objects included four directories, one JPEG and five objects of at most 865 bytes. No standalone loader was identifiable. A supported service export or a matching manufacturer image would allow deeper analysis. For a service readout, have the technician confirm the board revision, mapping origin and byte order and supply two independent flat copies of internal NOR. Keep them private. Pass existing files with `--nor-copies first.bin second.bin`. The reader compares the copies, hashes them and reads only bounded ASCII metadata from the first 16 KiB. Its 64 MiB input cap is a tool limit. Equal copies and a matching BOOT label cannot prove provenance, validate the custom update or establish recovery after interrupted programming.

## Reconstructing the stock image and testing load coverage

`tests/check_fwi.py` accepts the pinned HP file and the current private lab ELF. The optional ZIP must contain the original `tahiPP1t.fwi` at its root. The test reserializes the five observed headers, leaves opaque fields intact, and compares the complete 4,504,812-byte result to the original and the optional backup. The output is a JSON diagnostic. A successful test means the expected incompatibilities were reproduced. No update file is written.

| Stock file offset | Record | Observed content |
| --- | --- | --- |
| 0 | Platform B | RAM update program including the inner bundle |
| 0x2810 | Platform B | 342,196 application bytes and 292 bytes of alignment padding |
| 0x56210 | Platform E | 3,090,392 application bytes starting with App |
| 0x348A10 | TahitiPP T | Text resources |
| 0x3C3410 | TahitiPP D | Demo resources |

For T and D, using the size field as the distance to the next boundary matches the observed records and the bundle end. The span field is 40 bytes larger. This interpretation is specific to this sample. A lossless round trip establishes the stock layout only. This layout test alone cannot establish whether the camera will accept a particular build.

The lab ELF retains the original inner entry address. It uses constant UTF-16 labels, one initialized byte of state and no BSS. A test poisons the lab page before loading the ELF and checks the initial Full Color behavior without invoking a constructor. The in-place transformation requires exclusive access to a stable RAM copy. The native pipeline test compares it with the original two-buffer implementation and checks the 130th word of each table.

Two placement tests fail for the separate-memory control build with Zig 0.13.0.

* Mapping only the two application payloads covers [0x08000000, 0x0834608C). The Color list, row selection and still setup all branch outside that range. Running each branch in Unicorn gives an unmapped instruction fetch. The emulator supplies the extra 1,720 bytes of code and constants plus one writable byte in the successful menu test.
* The isolated HP zero-initialization routine clears [0x08346364, 0x08368794). An extension immediately after the E payload has only 728 bytes before that range. A marker test measured 993 overlapping bytes for a 1,721-byte extension. This also assumes the extended content arrives before the clear. A later load would overwrite the application's initialized state. The preceding 728 bytes have no confirmed allocation for Film either.

The packed layout above resolves these two placement failures in emulation. Device loading and recovery remain unverified. These tests make no assumptions about unused RAM, real peripherals or flash writes.

## Interruption model

Run `python tests/check_recovery.py ../HP-R707` after the packed test. The folder argument points to the local original installer, unmodified unpacked files and the backup ZIP. The test stops before physical I/O. See the [Finnish stock recovery guide](palautus.md).

The running application compares a directory entry with the stock uppercase name. Its isolated name comparison matches `TAHIPP1T.FWI` and rejects both the unverified lab filename and an unrelated FWI filename. It has no access to the candidate contents in this test. The cold loader's acceptance is unknown.

With three synthetic allocation tables, the updater's first block request points at the application start reported by each table. The on-device mapping is unknown. The offline model treats block requests as 32-page erases. With the same block map, 8,241 of the 8,374 event boundaries leave bytes matching neither complete bundle. These are counts of modeled states, not probabilities or boot outcomes. The model excludes failures during individual operations and any additional steps involving filesystem or allocation metadata.

A fresh replay of the original update restores the expected bytes from four initial conditions. This assumes a functioning update service and stable block map. The original signed installer, stock FWI and English guide match the backup. The package does not establish that the camera can launch that service with an incomplete application.

## Recovery limits

The vendor package's Eng/ReadMe.html describes an SD update using the stock tahiPP1t.fwi file and holding the shutter during power-on. It warns that photos can be erased. This is a reinstall route only while the original update system still works. Keep photos and the unmodified package separately and use the exact vendor instructions for the power source. Retain the 2.00.24 [battery safety fix](https://www.cpsc.gov/Recalls/2006/hewlett-packard-company-recalls-digital-cameras-due-to-fire-hazard-offers-download-fix). The [manual's reset switch](https://www.hp.com/ctg/Manual/c00093767.pdf#page=124) restarts an unresponsive camera. It provides no documented firmware rollback.

The USB device reported 2.00.24 over PTP. Its advertised operations provide no application launch service. A physical port needs a confirmed memory map, actual UI and capture event lifetime, a supported application loading path and recovery independent of the installed camera application. The USB query performed no writes. The first device test used a separate SD card update.

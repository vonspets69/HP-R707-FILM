# HP R707 startup, Color and recovery

## Local 2.00.24 build

The private ELF combines the inner camera application from an exact local HP image with our Color code. It runs in an isolated ARM926 test environment. The build imports the two mapped application segments and relinks three call paths. It leaves the original update file untouched. It omits the firmware burner, boot loader, language package, and update container. It cannot be installed on a camera. The ELF, any extracted application and photos must stay private.

| Path | Observed in the linked application | Still open |
| --- | --- | --- |
| Color | HP list dispatch produces ten UTF-16 entries including Help. HP sees only a native Color value. | Actual LCD layout, button events, confirming versus cancelling in every capture mode, summary labels and localized Help. |
| RAW + JPEG | The linked selection branch uses the HP RAW setter. The original size estimate increases by 10 MiB. The original RAW branch is taken. Returning to Full Color restores normal size and bypass. | The camera also reads ENRAW.XYZ at startup. Initial state, concurrent capture and real media writes need a device test. |
| APP7 | The stock row loop issues 1,968 consecutive 5,216-byte requests for each of two decoded sensor strips. Both match byte for byte. | The test starts the row loop with supplied buffer descriptors and intercepts the writer. It does not record an exposure, generate metadata or write a card. |
| Five film looks | The original settings routine ends in the new film transform. A simulated memory bank receives five distinct mixes and three 129-point response arrays. | Real DM310 transfer timing, calibration and live view. |
| Full Color | Matrix and shared tone table match the original fixture before and after the look and RAW tests. | Power-cycle behavior and stored preferences. |

The tests use separate entry points and synthetic UI, stack and peripheral state. They stop at the layout and setting service boundaries. The test linker places code and workspace in emulator-only memory. There is no evidence this space is usable on the camera. The independent browser preview implements highlight, accept and cancel. It cannot validate the camera's physical buttons.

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

## Reconstructing the stock image and testing load coverage

`tests/check_fwi.py` accepts the pinned HP file and the current private lab ELF. The optional ZIP must contain the original `tahiPP1t.fwi` at its root. The test reserializes the five observed headers, leaves opaque fields intact, and compares the complete 4,504,812-byte result to the original and the optional backup. The output is a JSON diagnostic. A successful test means the expected incompatibilities were reproduced. No update file is written.

| Stock file offset | Record | Observed content |
| --- | --- | --- |
| 0 | Platform B | RAM update program including the inner bundle |
| 0x2810 | Platform B | 342,196 application bytes and 292 bytes of alignment padding |
| 0x56210 | Platform E | 3,090,392 application bytes starting with App |
| 0x348A10 | TahitiPP T | Text resources |
| 0x3C3410 | TahitiPP D | Demo resources |

For T and D, using the size field as the distance to the next boundary matches the observed records and the bundle end. The span field is 40 bytes larger. This interpretation is specific to this sample. A lossless round trip establishes the stock layout only. Acceptance of edited bytes by HP's updater is unknown.

The lab ELF retains the original inner entry address. It uses constant UTF-16 labels, one initialized byte of state and no BSS. A test poisons the lab page before loading the ELF and checks the initial Full Color behavior without invoking a constructor. The in-place transformation requires exclusive access to a stable RAM copy. The native pipeline test compares it with the original two-buffer implementation and checks the 130th word of each table.

Two placement tests fail for the compact build with Zig 0.13.0.

* Mapping only the two application payloads covers [0x08000000, 0x0834608C). The Color list, row selection and still setup all branch outside that range. Running each branch in Unicorn gives an unmapped instruction fetch. The emulator supplies the extra 1,620 bytes of code and constants plus one writable byte in the successful menu test.
* The isolated HP zero-initialization routine clears [0x08346364, 0x08368794). An extension immediately after the E payload has only 728 bytes before that range. A marker test measured 893 overlapping bytes for a 1,621-byte extension. This also assumes the extended content arrives before the clear. A later load would overwrite the application's initialized state. The preceding 728 bytes have no confirmed allocation for Film either.

Deployment still needs a verified allocation and loading sequence for all Film bytes, a supported way to build the updated package, and a recovery path. These tests make no assumptions about unused RAM, real peripherals or flash writes.

## Recovery limits

The vendor package's Eng/ReadMe.html describes an SD update using the stock tahiPP1t.fwi file and holding the shutter during power-on. It warns that photos can be erased. This is a reinstall route only while the original update system still works. Keep photos and the unmodified package separately and use the exact vendor instructions for the power source. Retain the 2.00.24 [battery safety fix](https://www.cpsc.gov/Recalls/2006/hewlett-packard-company-recalls-digital-cameras-due-to-fire-hazard-offers-download-fix). The [manual's reset switch](https://www.hp.com/ctg/Manual/c00093767.pdf#page=124) restarts an unresponsive camera. It provides no documented firmware rollback.

The USB device reported 2.00.24 over PTP. Its advertised operations provide no application launch service. A physical port needs a confirmed memory map, actual UI and capture event lifetime, a supported application loading path and recovery independent of the installed camera application. No physical update or erase was attempted.

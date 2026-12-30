# R707 ARM color processing before JPEG

**Finding** • The ARM code can change a full RGB image before JPEG on the red-eye editing path. A normal exposure has a different processing path. There the ARM sets up a matrix and tone tables. We have no evidence of an equivalent, exclusively CPU-owned full RGB image between demosaicing and first JPEG compression on that path.

All offsets below refer to the unmodified local 2.00.24 file, SHA-256 `a54d94ea13f129cb8e90cbe138e3b0208e6fd3286d03c4a8e186afbb613363b0`. These are file positions. The tests execute selected arithmetic and image routines in Unicorn. All peripheral addresses in the harness refer to simulated memory. The camera, RTOS, sensor, DMA and JPEG hardware are outside the emulation.

## Normal exposure

The service around 0x21825C uses a reduction stage. Both dimensions are divided by eight. The temporary area uses six bytes per reduced pixel. Treating it as a full-size RGB8 frame would be incorrect. The task constructed at 0x218814 is processed through 0x21926C and 0x218DFC. The setup at 0x219454 runs before results are collected. Later stages handle the saved preview and optional RAW.

| Observed in the ARM code | Interpretation and limits |
| --- | --- |
| 0x2197C0 reads nine signed halfwords from the per-image settings at +0x5B6. A nonzero selection at +0x94C requests an additional matrix from the global configuration. | The matrix returned by the getter at 0x2130A0 has three identical, luma-like rows. The order and signed arithmetic are testable. |
| 0x219830 calls 0x220130 with a shift of ten. A nested 3 by 3 loop writes the result at 0x219860. | Optional transform times base matrix, arithmetic shift right ten after each dot product. The output can alias the right operand in the HP routine. |
| At 0x21FDA8 selection 2 supplies unequal channel parameters. At 0x2198AC the first and last parameters control whether a shared or separate table is emitted. | A gray matrix with unequal channel responses is consistent with Sepia. The values 0, 1, 2 fit the [stock Color options](https://www.hp.com/ctg/Manual/c00093767.pdf#page=70). The [Color submenu dispatch](menu.md) was verified in isolation. The live-view and setting write-back paths still need confirmation. |
| Unity parameters copy 130 halfwords into one bank. With the tint parameters the routine at 0x22007C generates 129 halfwords per bank, using two lookup tables. | The simulator verifies this asymmetry using sentinel bytes. The purpose of the extra shared word is unknown. We leave it outside the model. |

**Film integration** • Snapshot the committed Film selection once per still. Preserve the stock color matrix and per-frame correction. In full color, left-multiply that matrix by the selected film mix, then remap each stock response through the matching film curve. Start from the original settings on every invocation. `film_capture` accepts one shared curve or three distinct curves. It returns a separate 792-byte candidate only for an active look. Normal, RAW + JPEG, a RAW request or a nonzero stock effect leave the original settings in control. Invalid inputs and overflow leave the output untouched. The platform must check the return value before consuming a candidate.

The model assumes RGB channel order, uniform node spacing, 12-bit ordinates and a matrix before the curves. A nonlinear camera response may change the result substantially. The desktop palette operates on display-referred RGB. Matching the desktop math with identity calibration does not establish a match on sensor data. A useful next measurement is the same neutral ramp and color chart at fixed exposure and white balance across the three stock settings. Preserve the source mosaic in every case.

## RGB edit and recompression

The sequence near 0x324BE8 runs a correction loop, then preview creation at 0x324C68, then JPEG preparation at 0x325094. The loop passes the image field at +8 to 0x328038. The ARM computes three times the row-major pixel index and stores three bytes at 0x328484–0x328490. The preview resizer at 0x216E48 reads that field. The converter at 0x324770 computes luma and paired chroma from the triplets, confirming RGB order. The JPEG call at 0x325124 passes the same input and a separate output. The wrapper at 0x217810 reaches 0x2220B4. A width-times-three argument reaches the wrapper. The simulated descriptor confirms source, dimensions and selector 2. The encoded JPEG uses 4:2:0 sampling.

Use a separate, unstyled edit copy. Call `still_begin` on a zeroed job, then `still_process` with an exclusively owned RGB8 buffer after corrections and before preview generation. Derive both outputs from this buffer. A second call on the same job fails. The adapter trusts the caller's ownership flag and dimensions. It cannot synchronize hardware, preserve a file or recover an original by itself. A 2592 × 1952 buffer occupies 15,178,752 bytes. The transform operates in place. Editing an already encoded JPEG entails another lossy encode. Do not combine this transform with the matrix look on the same image.

## Reproduce offline

Use the repository dependencies, Zig 0.13.0, Python with assertions enabled, unicorn 2.1.4 and pyelftools 0.32. Run from the repository root. Add .exe to native program paths on Windows.

```sh
python demo/compile_arm.py
python tests/check_arm.py build/film-arm.elf
zig cc -std=c99 -Ifirmware firmware/menu.c firmware/film.c firmware/ipipe.c tests/test_ipipe.c -o build/ipipe
zig cc -std=c99 -Ifirmware firmware/menu.c firmware/film.c firmware/still.c tests/test_still.c -o build/still
./build/ipipe
./build/still
python tests/check_ipipe.py build/ipipe
python tests/check_ipipe.py build/ipipe photo.JPG
```

Optional tests require your own exact firmware file. The last test defaults to a synthetic frame and Nostalgic Neg. Use IDs 2 through 8 for the seven recipes in [Color](menu.md). The packed firmware handles RAW through Image Quality and supplies a separate JPEG plan.

```sh
python tests/check_arm.py build/film-arm.elf tahiPP1t.fwi
python tests/check_stock.py build/film-arm.elf tahiPP1t.fwi
python tests/check_edit.py build/film-arm.elf tahiPP1t.fwi photo.JPG 2
```

- TI925T emulation matched the HP routine and an independent integer product in 576 cases. The stock setup test exercised 72 combinations of two matrices, four synthetic configurations and nine low-level plans.
- The identity-calibration model matched the floating-point palette to within one 8-bit code on a 65³ RGB grid and one decoded camera photo. The two bypass modes were exact.
- In the RGB test the ARM module processes a full image. Host code copies those bytes into a second emulator running the stock resize, packed preview and JPEG setup routines. The test substitutes scratch allocations and omits the RTOS lock and hardware start. It checks all 153,600 preview bytes against an independent conversion, verifies the source descriptor, then combines the generated JPEG header with a host-coded scan using matching uniform quantization. It compares decoded pixels to the host JPEG. Original files stay untouched.

The ELF is a test module. There is no boot image, camera menu binding, physical timing measurement or verified recovery procedure. No firmware or private image data is distributed.

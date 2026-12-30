# R707 preview and still color paths

Evidence from a single 5 MP capture on firmware 2.00.24. Measurements refer to the saved preview, not a USB live stream.

| Stage | Evidence | Confidence |
| --- | --- | --- |
| APP7 sensor mosaic | 2608 × 1968 words, inferred RGGB | Measured separately. Leave unmodified. |
| APP4 saved preview | H3X0, 320 × 240, 153600 bytes, packed Cb Y0 Cr Y1 | Strong data match to full-range BT.601-style 4:2:2 |
| LCD test | Color bar constants and a four-byte write per two pixels, 153600-byte test image | Consistent with studio-range UYVY. The LCD test is not a live sensor frame. |
| Viewfinder | Distinct live capture and display buffer classes. Display descriptor initialized with 640. Movie processing also passes 320 and 240. | A 640-byte row is plausible. Capture format, pitch and live range still require verification. |
| Main JPEG | 2592 × 1952, component factors 2×2, 1×1, 1×1 | Encoded 4:2:0. The input packing is unknown. |
| Red-eye edit | Packed RGB8 shared by correction, resizing and JPEG submission | [ARM evidence and emulation](arm.md). Applies to recompression. |

## Why UYVY

Each of three APP4 segments has a 28-byte header. After H3X0 the six big-endian words in this sample were 4, 320, 240, 1, index (1–3), 3. Concatenation yields exactly 320 × 240 × 2 bytes. Against the box-resized full JPEG, bytes 0 and 2 correlate 0.966 and 0.991 with Cb and Cr respectively. Bytes 1 and 3 correlate 0.974 and 0.972 with their corresponding luma samples. Pair order is supported by lower absolute error than swapping the two lumas. Full-range mean absolute errors in byte order were 1.49, 6.13, 1.45, 6.23 versus 1.99, 10.48, 2.29, 10.77 with studio levels. These are estimates from one scene and include differences in resizing.

Static inspection links the image generator to an H3X0 writer with matching dimensions and byte count. The LCD test data instead has neutral luma endpoints 16 and 235 with chroma 128. Its yellow bar uses Cb 44, Y 162, Cr 142, Y 162. Neither result establishes the actual live view range.

The JPEG header builder can emit 0x22, 0x21 or 0x11 sampling factors. The hardware-facing path passes buffer references, dimensions and format selectors. These observations cannot distinguish a packed input from a planar or private hardware layout. The application preview and the final JPEG are separate outputs. Modifying APP4 alone will not change the main photograph.

## Adapter contract

Snapshot menu_plan once per frame. After a compatible processed buffer is complete, apply film_uyvy before display overlays or before handing that buffer to the JPEG encoder. Pass the actual row pitch, capacity and observed range. For each pair the C code expands the two luma samples with shared chroma, applies film_row to RGB8, then averages chroma for the output pair. There is no full-frame scratch buffer. Normal and RAW+JPEG bypass conversion. Never process Bayer samples, compressed JPEG bytes, a DMA-owned buffer or an already styled frame. Generate preview and still from unstyled inputs or derive the preview from an already styled still without applying the look twice.

This adapter is a candidate for confirmed packed surfaces only. For a hardware-only pipeline first determine whether a CPU-visible stage exists and identify its color space, byte order, ownership, pitch and timing. If planar 4:2:0 is confirmed it needs a separate 2×2 implementation. No device hooks, patches, installation or hardware speed claims.

## Reproduce

From the repository root with desktop dependencies installed and a build directory, run the following using a C99 compiler. Zig 0.13.0 cc was tested. Use .exe suffixes on Windows.

```sh
cc -std=c99 -Ifirmware firmware/menu.c firmware/film.c firmware/uyvy.c tests/test_uyvy.c -o build/uyvy
./build/uyvy
python tests/check_preview.py build/uyvy
python tests/check_preview.py build/uyvy photo.JPG
cc -std=c99 tests/test_tone.c -o build/tone
./build/tone
python demo/compile.py
python demo/build.py --h3x0 photo.JPG
```

Open build/menu-h3x0.html locally. This file embeds the saved preview. Changing images through the file picker switches to the RGB demo. Keep generated files private.

The 2592 × 1952 test compares a synthetic pitched frame with row-at-a-time processing. The real preview and deterministic random fixture both matched an independent floating point conversion around the Python palette code within two codes in all five looks. All 3,825,090 tone checks matched exact integer division. An ARM926EJ-S -O2 assembly check showed UMULL instead of division helper calls in the tone path. Frame timing on the R707 remains unmeasured.

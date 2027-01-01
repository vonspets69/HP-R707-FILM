# R707 experimental focus and ACROS paths

Run tests/ccd141.py with the local v14.0 release. Run tests/trial141.py after the standard build for additional emulation of the linked Instant AF and ACROS paths.

## Instant AF

HP R707 manual p. 40 describes switching from Normal to Manual to retain
the last focus distance. Firmware 0x1a254c creates the still focus list
0,1,3,4. The firmware assumes 0 Normal and 4 Manual. The actual list selector
0x1c5034 checks membership before calling the driver at 0x2cc8d8.
In Analog Mode and Live View, Mode down from Manual requests Normal and
a half-press. Release after a green result requests Manual on return to
Live View. Failure leaves Normal. The emulator stubs the driver, focus
result and UI transitions. Confirm actual S1 acceptance, result ordering,
mode IDs, focus retention across shots and status icon during camera testing.
No direct motor commands. No stored distance across power cycles.

## CCD

The CCD initializer and four getters distinguish a full 2608 x 1968
descriptor from two 2608 x 218 descriptors. The 0x2d8340 setter divides
the aligned height by nine. The separate 0x2d80c8 crop path can yield
688 x 22 with four input heights. Mode codes here are not assumed to be
the AF setup codes. The 0x2e04ac loop allocates three LiveviewCaptureBuffer
objects via 0x33c9c8. The 0x1ce614 caller belongs to video playback.
The actual capture descriptor, pre-trigger sample encoding and timing
remain unknown. LV40 measures the display side only. CD14 at offset 360 identifies four CCD result pairs at 328, 336, 344 and 352. Each contains little-endian width, height (16 bits each) and a 32-bit call count. These include requests during capture. Next trace the
producer behind 0x33d978 before assuming any full-size access.

## ACROS

Analog Color becomes a filter selector on film 5. Slot nav[11] is unused
by the current list index map. Matrix source 0x0809c994 is overridden
only in Analog Mode. At 0x9f068 the original curve pointer is restored.
The three trial matrices use identical rows summing to 1000 and preserve
the HP correction matrix. No extra frame pass. Weights are design choices,
not measured optical transmission. Verify real scenes and Live View
separately. The tests cover main, APP4 and EXIF processing.

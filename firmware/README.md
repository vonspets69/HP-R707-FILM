# R707 firmware development

See [Film v7](../docs/film-v7.md) for the camera build and [Film v6](../docs/film-v6.md) for the startup image tests.

## Portable C pipeline

The platform selects a film_plan once per frame. film_row operates in place on RGB8 rows after conversion to display space and before JPEG encoding. No heap or full-frame scratch buffer is used. RAW_JPEG requests retention through a flag. Storage is the responsibility of the caller. The API does not control hardware.

## Verify

From the repository root with the desktop dependencies installed, create a build directory. Use a C99 compiler, for example

```sh
mkdir build
cc -std=c99 -Wall -Werror -Ifirmware firmware/film.c tests/test_film.c -o build/test
python tests/test_colors.py build/test
zig cc -std=c99 -Wall -Werror -target arm-freestanding-eabi -mcpu=arm9tdmi -Os -ffreestanding -c firmware/film.c -o build/film.o
```

Windows users can substitute zig cc for cc and use build/test.exe. Tests compare 15 low-level plans across 4,096 RGB triplets each. A one-code tolerance permits integer rounding.

The ARM9TDMI object is a portability check only. No linker layout, boot image or device compatibility is implied. A target port still needs a verified board configuration, startup and recovery, camera drivers, a validated RGB processing stage, menu integration and power management. Preserve sensor calibration and battery safety. Do not flash object files.

## Capture menu prototype

See [integration notes and offline simulator](../docs/menu.md) for the Capture → Color implementation, viewfinder preview and per-shot selection tests.

## ARM pipeline tests

See [ARM processing before JPEG](../docs/arm.md) for the capture settings model in ipipe.c and the single-use RGB edit job in still.c. Both run in TI925T emulation with optional comparisons to isolated routines from a local R707 2.00.24 image.

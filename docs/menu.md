# R707 capture menu integration

## What the camera already does

The [HP manual, page 70](https://www.hp.com/ctg/Manual/c00093767.pdf#page=70) describes Capture → Color. Moving the highlight changes Live View behind the menu. Menu/OK commits the selection. Full Color is the normal startup default. My Mode has separate persistence behavior.

Static inspection of the local 2.00.24 image found references to Menus.cpp, tabmenu.cpp, submenu.cpp, ImageGeneratorService.cpp, HWIPipeTI.cpp and JpegCompressor.cpp. In the capture submenu list builder a 16-bit selector goes through a bounded dispatch table. Multiple branches choose distinct list identifiers and read current values from separate fields. A fallback handles unknown entries. This supports a menu adapter with separate state. The table covers multiple submenus and its length is **not** the number of Color choices. Neither the precise Color selector nor the storage for its translated labels has been verified. A separate color-related diagnostic does not establish a connection to the Color menu.

## Integration contract

Add **Film** next to Color in a future platform adapter. Preserve the three stock Color options. Do not write private mode indices into HP settings. At startup call menu_init. Start with session-only settings, including when My Mode is selected. Where the platform cannot provide an unmodified color image, disable film looks rather than applying a second effect to sepia or monochrome.

1. Dispatch MENU_ENTER only for the Film item. Forward other events to the host if menu_key returns UNHANDLED. Map up/down, confirm and return to MENU_UP, MENU_DOWN, MENU_OK and MENU_CANCEL. Send MENU_CANCEL if the host dismisses the menu.
2. On REDRAW display menu_label for visible rows. Scroll to cursor on a small LCD. Mark saved separately. On ACCEPTED or CANCELLED return to Capture.
3. At the start of each preview frame call menu_plan with VIEWFINDER. Apply film_row to each fresh RGB8 row before drawing menu graphics. Never recolor a previously rendered preview.
4. Serialize key events and the acquisition of a STILL plan at shutter time. Copy the plan into the shot job by value. For each processed RGB row use that fixed plan before JPEG compression. Leave the sensor mosaic unchanged. RAW_JPEG signals a request only. Until the storage adapter is verified, indicate RAW unavailability instead of reporting success.
5. The host must supply RGB8 in a matching color space. Confirm live and capture pixel layouts, pitch, ownership, cache behavior and timing separately. A hardware JPEG route may bypass CPU-accessible RGB. Measure on a supported test platform before choosing a conversion stage. No driver addresses, routing into stock code, persistence, RAW writer or recovery mechanism have been verified on hardware.

## Run locally

From the repository root, with a build directory and Zig 0.13.0, use the commands below. The commands use POSIX shell line continuations.

```sh
mkdir -p build
zig cc -std=c99 -Wall -Wextra -Werror -Ifirmware firmware/menu.c firmware/film.c tests/test_menu.c -o build/menu_test
./build/menu_test
zig cc -std=c99 -Ifirmware -target arm-freestanding-eabi -mcpu=arm926ej_s -Os -ffreestanding -c firmware/menu.c -o build/menu.o
python demo/compile.py
python demo/build.py
```

Open build/menu.html in a browser. Supply a local JPEG path to demo/build.py to embed a personal preview instead of color bars. Keep that HTML private. The demo uses the same menu and film C sources compiled to WebAssembly, with a separate RGB buffer on the host. It does not emulate HP hardware. Arrow keys move the highlight, Enter opens or confirms, Escape cancels. Testilaukaisu shows a still using the saved choice. RAW + JPEG leaves the display colors unchanged.

The native tests exercise all 49 pairs of saved and candidate modes, wraparound, cancellation, preview-only behavior, snapshot isolation, invalid inputs and RAW flags. ARM compilation checks code portability only.

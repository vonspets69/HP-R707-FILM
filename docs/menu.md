# R707 capture menu integration

## What the camera already does

The [HP manual, page 70](https://www.hp.com/ctg/Manual/c00093767.pdf#page=70) describes Capture → Color. Moving the highlight changes Live View behind the menu. Menu/OK commits the selection. Full Color is the normal startup default. My Mode has separate persistence behavior.

## Verified stock Color path

On the exact 2.00.24 image the ARM dispatch at file offset 0x259674 interprets selector 0x56 as Color in the regular capture context. The 0x259CB8 path maps it to list 0x6E and reads a 16-bit current value from the input settings block at +0x350. The list constructor reaches 0x284ED0. The English resource returns Full Color, Black & White, Sepia and Help... in that order. The tab summary uses the shorter B&W label. Text IDs, menu selectors and list IDs occupy different namespaces.

The [offline ARM test](../tests/check_color.py) isolates these dispatches, substitutes numeric text IDs for the resource service, and verifies all three initial choices against the new menu. It does not initialize the camera UI or connect its event handler. My Color has a separate title path.

## Capture → Color

| Row | Name | Stock Color request | Internal recipe ID |
| --- | --- | --- | --- |
| 1 | Full Color | Full Color | 0 |
| 2 | Black & White | Black & White | 0 |
| 3 | Sepia | Sepia | 0 |
| 4 | Evening | Full Color | 2 |
| 5 | Harbor | Full Color | 3 |
| 6 | Silver | Full Color | 4 |
| 7 | Slide | Full Color | 5 |
| 8 | Street | Full Color | 6 |
| 9 | RAW + JPEG | Full Color | 1 |
| 10 | Help... | Retain selection | no change |

1. Initialize the session with menu_init. On entry call menu_open_color with the regular capture selector and current stock Color. Forward UNHANDLED to the host. Keep recipe IDs separate from HP settings.
2. Use menu_id(row) and menu_label(id) in the display list. Move the highlight with MENU_UP and MENU_DOWN. MENU_OK commits, MENU_CANCEL restores, and SHOW_HELP leaves the previous choice intact. The browser approximates the two stock effects from luma and tint.
3. Snapshot menu_color once using VIEWFINDER for the highlight or STILL for the committed choice. Its stock field is always 0, 1 or 2. The film field is independent. Black & White and Sepia bypass the film transform. A look requires fresh full-color pipeline settings. Abort the look if the platform cannot supply them.
4. The hardware adapter still needs actual display, input and stock Color synchronization. Avoid writing beyond HP's three existing choices. The saved state is session-only. RAW + JPEG requests retention of the original mosaic. No capture is saved in the demo.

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

The native tests exercise all 81 pairs of saved and candidate modes, wraparound, cancellation, preview-only behavior, snapshot isolation, invalid inputs and RAW flags. ARM compilation checks code portability only.

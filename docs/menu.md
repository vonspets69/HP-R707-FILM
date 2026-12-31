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
| 4 | Nostalgic Neg. | Full Color | 2 |
| 5 | Eterna Cinema | Full Color | 3 |
| 6 | Acros | Full Color | 4 |
| 7 | Velvia 100 | Full Color | 5 |
| 8 | Classic Chrome | Full Color | 6 |
| 9 | Provia 100F | Full Color | 7 |
| 10 | X-TRA 400 | Full Color | 8 |
| 11 | ASTIA/SOFT | Full Color | 9 |
| 12 | CLASSIC Neg. | Full Color | 10 |
| 13 | REALA ACE | Full Color | 11 |
| 14 | ETERNA BLEACH BYPASS | Full Color | 12 |
| 15 | PRO Neg. Hi | Full Color | 13 |
| 16 | PRO Neg. Std | Full Color | 14 |
| 17 | Help... | Retain selection | no change |

1. Initialize the session with menu_init. On entry call menu_open_color with the regular capture selector and current stock Color. Forward UNHANDLED to the host. Keep recipe IDs separate from HP settings.
2. Use menu_id(row) and menu_label(id) in the display list. Move the highlight with MENU_UP and MENU_DOWN. MENU_OK commits, MENU_CANCEL restores, and SHOW_HELP leaves the previous choice intact. The browser approximates the two stock effects from luma and tint.
3. Snapshot menu_color once using VIEWFINDER for the highlight or STILL for the committed choice. Its stock field is always 0, 1 or 2. The film field is independent. Black & White and Sepia bypass the film transform. A look requires fresh full-color pipeline settings. Abort the look if the platform cannot supply them.
4. The hardware adapter still needs actual display, input and stock Color synchronization. Avoid writing beyond HP's three existing choices. The saved state is session-only. [Image Quality](film-v3.md) controls mosaic retention. No capture is saved in the demo.

## Live View on the camera

[Film v5](film-v5.md) applies Color on OK. Browsing and restoring the Color list leave the current setting alone. The film looks use Full Color for the live viewfinder. The two saved previews carry the selected look. For [v7](film-v7.md) run `python -B tests/check_live_color.py build/film-v7/R707-FILM-v7-UNVERIFIED.fwi --commit-only`.

Film v2 mapped Color choices to HP values on OK. The separate handler for highlighting or restoring a row still sent its raw index to HP setting 0x38. Emulation reproduced indices 3 through 8 in this path. HP provides three stock choices. The owner observed monochrome Live View persisting after selection.

Film v3 translates the value at file offset 0x25C7C8 during both highlighting and restoration. Full Color, Black & White and Sepia retain their stock behavior. All seven looks request Full Color for Live View. This avoids passing extra indices to HP. It does not render the seven custom looks on the LCD. The still-image transform continues to use the committed Film choice.

For archived v3 or v4 builds, omit `--commit-only` and supply the corresponding archived file. Add `--v2 build/film-v2/R707-FILM-OFFLINE-UNVERIFIED.fwi` if you have the archived v2. The test exercises 272 highlight and restore pairs for v7, 110 for v3 through v6 and 90 for v2 with mock focus, row and localized Help lookup services. It checks the outgoing Color value at the dispatcher, Film state and the RAW flag. The effect on an actual viewfinder remains unverified.

Four v2 photos included full sensor mosaics. All four had identical EXIF DeviceSettingDescription values. Film v2 did not record a Film recipe name. Comparing each main JPEG with its embedded H3X0 preview suggested Street in one case and Evening in two. One preview already matched its sepia-toned JPEG closely. These are estimates based on the output. The embedded preview and the live LCD are separate observations.

## Run locally

From the repository root, with a build directory and Zig 0.13.0, use the commands below. The commands use POSIX shell line continuations.

```sh
mkdir -p build
zig cc -std=c99 -Wall -Wextra -Werror -Ifirmware firmware/menu.c firmware/film.c tests/test_menu.c -o build/menu_test
./build/menu_test
zig cc -std=c99 -Ifirmware -target arm-freestanding-eabi -mcpu=arm9tdmi -Os -ffreestanding -c firmware/menu.c -o build/menu.o
python demo/compile.py
python demo/build.py
```

Open build/menu.html in a browser. Supply a local JPEG path to demo/build.py to embed a personal preview instead of color bars. Keep that HTML private. The demo uses the same menu and film C sources compiled to WebAssembly, with a separate RGB buffer on the host. It does not emulate HP hardware. Arrow keys move the highlight, Enter opens or confirms, Escape cancels. Testilaukaisu shows a still using the saved choice.

The native tests exercise all 256 pairs of saved and candidate modes, wraparound, cancellation, preview-only behavior, snapshot isolation, invalid inputs and RAW flags. ARM compilation checks code portability only.

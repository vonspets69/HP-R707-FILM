# HP R707 FILM · Fujifilm Edition

![R707 Fujifilm Edition startup artwork with Mount Fuji and a red sun](demo/v129/fuji.png)

Experimental firmware for the **HP Photosmart R707**. The first menu tab brings together 13 film looks, optional recipes and an unlimited shot counter.

**[Download FILM v15.5 Eye AF TEST · 4,504,812 bytes](https://github.com/vonspets69/HP-R707-FILM/releases/download/film-v15.5/R707-FILM-v15.5-EYE-AF-TEST.fwi)** · [Release notes](https://github.com/vonspets69/HP-R707-FILM/releases/tag/film-v15.5) · [Suomeksi](docs/fi.md)

> **R707 only.** This unofficial test build passed ARM emulation. Physical testing of v15.5 is pending. A failed flash can leave the camera unable to boot. Recovery after an interrupted update is unverified.

## Camera buttons

Choose **Share (envelope) → Film**, pick a film and switch **Analog Mode On**. Use these shortcuts in shooting mode when the camera is ready.

| Button | Action |
| --- | --- |
| **Share / envelope** | Open the full Fujifilm menu, including Film, Acros filters and Recipe. |
| **Top REC** | Tap once to show the current film. Tap again within **2 seconds** to advance. Each tap restarts the timer. Wait to return to the finder. |
| **Shutter** | Half-press to focus. Press fully to take a picture. |
| **Top Mode** | In Normal Focus, half-press until focus succeeds, then press Mode to lock the distance. Look for the padlock in Live View. Press Mode again to unlock. |
| **Rear Display** (upper right) | Toggle Auto Play, the automatic review of the shot just taken. |
| **Rear Print** (lower right) | Cycle **Live View → counter → dark screen → Live View**. With Analog Mode Off, the counter is skipped. |
| **Play** | Open playback manually, even with Auto Play off. |

**Mode now controls focus lock.** The older v14.0 hold-to-focus instructions below apply only to that release.

## Install

1. Verify the SHA-256 of the downloaded file against the value below.
2. With stable power available, put the firmware in the root of the camera's SD card as `tahiPP1t.fwi`. Safely eject the card and follow the camera's update prompts. Keep power connected throughout the update.
3. After the camera confirms success, remove `tahiPP1t.fwi` from the card.

```text
c0acfe50c20693d5be50bccf92d7874dee5f3fceaa2b08ced4ac9848f1d98867
```

## v15.5 Eye AF

In Analog Mode with Live View on, hold both eyes in the frame and half-press once the small white box appears. The tracker compares nine brightness samples around the cheeks and nose between eye pairs. It allows a larger step when the pattern matches. The box can persist for 500 ms after a lost match. Only a pair seen within 250 ms can start eye AF. A face alone cannot start it. False matches remain possible, especially in close-ups. Check the saved eye at full magnification.

## v15.4 Eye AF

In Analog Mode, centre and eye frames now share the Live View image. A white eye box marks a candidate. Green means the camera requested that eye region during this half-press, HP reported AF success and the capture queue was clear. Red means focus failed. Verify actual eye sharpness at full size. The frame can disappear when the display format is uncertain or the camera is busy.

## v15.3 Eye AF

Eye AF scans every second eligible preview frame and prefers pairs close to the previous position. Eye spacing can range from 28 to 124 pixels. Keep eyes within rows 34 to 170 of the 320 by 240 preview. The reduced area limits chin and lower-edge hits but also excludes eyes near the bottom. Automatic flash requests are blocked until the first flash button press after startup. Check physical focus and flash behaviour on the camera.

## v15.2 Eye AF

Use Analog Mode On, Live View and Normal Focus with the distance lock off. Half-press once the white eye corners appear. Hold still until AF finishes. An eye search can take longer. The camera keeps sampling past a local drop in contrast, with HP travel limits and cancellation intact. The eye window stays eligible for up to two seconds from the last detection. Check sharpness at full size. The centre frame stays hidden during a successful eye lock. Both initial flash choices now start at Off. Manual flash selection remains available.

## v15.1 Eye AF

**Analog Mode On, Live View, Normal Focus, focus lock off.** Aim at a well-lit face slightly off centre with both eyes visible. Watch for white corners around the screen-left eye before half-pressing. Check sharpness on a real subject with a distant background. A white box indicates a candidate.

ACROS can draw the eye box from a consistent luminance order when chroma is neutral. Conflicting orders suppress the box. Eye spacing now covers 32 to 124 preview pixels. Verify eye sharpness on a real subject.

In Disk Drive mode the camera reports USB storage revision G151 on a successful undocked switch reading. Dock or unknown keeps A001. The separate Windows helper builds a temporary gallery index in memory. Firmware alone cannot launch the browser. Physical cable and dock tests pending.

## v15.0 Eye AF

The white eye corners now follow the selected candidate during half-press and AF success. A missing pair is tolerated for up to 250 ms from the last sighting. The shot log samples the cumulative AF window shift count modulo 128 at capture start. Neither a box nor a shift confirms sharpness.

## v14.8 Eye AF

**Analog Mode On, Live View, Normal Focus, focus lock off.** Aim at a well-lit face slightly off centre with both eyes visible. Pause briefly, then half-press and watch for a small white outline on the screen-left eye. The camera can now draw the selected candidate during the focus search. The outline does not confirm focus.

The detector now compares brow, eye and cheek detail. In the v14.7 camera test the log showed no outline draws or AF window changes. This build adds [focus diagnostics](docs/live140.md) to investigate that result. Compare eye and background sharpness with a real subject and a more distant background. Physical focus remains unverified.

## v14.7 Eye AF

**Analog Mode On, Live View, Normal Focus, focus lock off.** Aim at a well-lit face near the centre with both eyes visible. Wait for a small white outline on the screen-left eye. Half-press to request focus there. The white outline disappears as HP takes over. Release and half-press again after the subject moves. A blink hides the outline immediately and allows reacquisition on the next matching scan.

For the first test use optical wide angle, no digital zoom and a detailed background farther away. Place the face slightly off centre. Compare eye and background sharpness with Analog Mode Off at the same framing. The outline shows a candidate. The [AF window and logs](docs/live140.md) have been tested in ARM emulation. Real optical focus and sensor alignment still need verification.

## v14.6 SPEED

**Eye frame trial**. Turn Analog Mode and Live View on. Centre a well-lit, front-facing face with both eyes level, release the shutter button and hold still. A small white frame can appear on the left eye as seen on screen. It is an experimental visual cue. HP still chooses the focus point. False positives and missed detections are possible.

Up to eight taps can wait behind four outstanding shots. **Keep aiming for two seconds after the last press.** Play or Menu cancels pending requests. Expired taps and requests declined by HP can be lost. A fifth request can now go out immediately after a verified first commit, before the next file opens.

Test five full presses one second apart in bright light with AF Fast, Fast Save On, flash Off and Auto Play Off. Wait for the card light to go out, lock focus with Mode and repeat. Keep the scene and film unchanged. Sub-second shutter response and 1.5 s spacing are hardware test targets.

## v14.5 SPEED

Up to four pending shutter taps are kept in order. **Keep the camera aimed for two seconds after the last press.** Play or the menu cancels pending requests. HP can still decline a shot. An expired tap, full queue or missing hardware event can prevent capture. Four photo buffers remain the upper limit.

For comparison, take five shots about a second apart in bright light with **AF Fast, Fast Save On, flash Off and Auto Play Off**. Use Live View and a colourful subject. Wait for the card light to go out, lock focus with Mode and repeat. Keep the film, light and subject unchanged. The sub-second shutter response and 1.5 s spacing targets need physical verification.

Fast Save avoids repeatedly looking for an absent ENRAW.XYZ switch. Restart after changing that file. [Timing logs](docs/waitdiag.md) now follow the HP image worker through file creation and the preview callback. The [Eye AF experiment](docs/live140.md) compares alternating colour bytes. The eye box is tested in emulation only. HP retains lens control.

## v14.4 SPEED

When HP misses a forwarded request, releasing and pressing again can recover shooting after 250 ms. The firmware does not automatically repeat a missed request. The four-slot overlap check uses the v14.2 timing again. A fifth image still needs a free slot.

**Camera test** — Use Live View in bright light with flash off, Fast Save on and Auto Play off. Aim at a detailed black and white target. Press five times about a second apart with AF Fast. Wait for the card light to go out, lock focus with Mode and repeat without moving or changing film. Compare sharpness and [read the logs](docs/waitdiag.md). Timing targets are unverified on hardware.

The [Eye AF experiment](docs/live140.md) now compares all three Live View buffers. HP controls the lens.

## v14.3 SPEED

Select **AF → Fast** for the earlier contrast search stop. Compare sharpness with HP AF, especially on low-contrast subjects. The other AF settings retain their thresholds.

With **Fast Save On**, **Auto Play Off** and **flash Off**, take five shots in Live View about one second apart. Keep the camera aimed until the queue drains. Then repeat with focus locked using Mode. Wait for the card light to go out between runs. Read both [timing logs](docs/waitdiag.md) and the [Live View measurements](docs/live140.md).

v14.2 recorded four HP image events at intervals of 2.029, 2.208 and 1.442 seconds. The v14.3 targets of sub-second shutter response and 1.5-second spacing await camera results. Firmware timestamps refer to software events. The emulator verifies queue logic with injected timing.

## v14.2 WAITDIAG

USB starts in **Disk Drive** and flash starts **Off** on each boot. You can change both during the session.

For a timing test, turn off flash, take four shots about a second apart and wait for the card light to go out. [WAITDIAG](docs/waitdiag.md) pairs JPEG waits and shutter queue events after the series. Keep both files together.

```powershell
python tests/read_log129.py --series D:/R129LOG.BIN --wait D:/R141WAIT.BIN
```

Eye AF remains an [offline experiment](docs/live140.md). HP controls focus.

## v14.1 SPEED

Half-press the shutter in Analog Mode using Normal Focus. After a successful focus, press Mode to retain the distance. A small padlock appears in Live View. Press Mode again to unlock. Flash starts Off and can be changed normally. Hardware confirmation pending.

Acros filters are now immediately below Film. The EXIF ImageDescription includes the filter name and, when applicable, a recipe slot digit and strength. R129LOG.BIN records the selected filter per shot. The previous R94 snapshots did not retain the entire series.

The v14.0 camera reported 320 x 240 with a 640-byte stride. The 2608 x 1968 CCD descriptor was queried once, with no evidence of pre-shutter access to full frames. v14.1 records the latest S1 and S2 query counts and ticks in R94 for comparison. Eye detection remains offline.

## v14.0 SPEED

* Instant AF experiment in Analog Mode with Live View and Manual Focus. Hold the top Mode button until the green frame appears and release. A successful return to Live View requests Manual Focus. If it fails, reselect MF. Verify focus retention on the camera before relying on it.
* With Acros selected, the Color row becomes ACROS. Select Standard, Yellow, Red or Green. These experimental weights affect the saved image. Live preview matching is unverified.
* Eye AF research adds four CCD geometry counters to R94 journals. The firmware does not detect eyes or read raw pixels from these addresses.

## v13.9.4 SPEED

In Analog Mode, the upper rear Display key toggles Auto Play. Off skips instant review by default. On shows the shot using HP instant review. The setting is saved with the next journal update. Share opens the full menu. The top REC button still cycles films.

## v13.9.3 SPEED

Passive Live View measurements for Eye AF research. With Analog Mode on, take two stills in Live View several seconds apart. The [probe](docs/live140.md) records display metadata in the existing R94 journals. HP still controls focus. Eye detection runs only in emulation.

## v13.9.2 SPEED

Share opens the full film menu from the finder. With Analog Mode on, Display opens quick settings. Print cycles the finder. Returning to Live View after changing film requests a preview restart. Eye AF remains an emulator experiment.

## v13.9.1 SPEED

The Live View focus frame now works in both digital and Analog modes. White, green and red states use the same frame in both modes. Analog guides remain optional and only appear in Analog Mode. For AF diagnostics, switch **Analog Mode On** before taking both test shots. Full Color shots outside Analog Mode do not refresh the two roll journals. The experimental eye detector remains offline.

## v13.9 SPEED

The top MODE key is ignored while Fujifilm Analog Mode is on. Use the menu to switch it off. Movie still selects film. The large playback graphic and all 15 HP demo pictures have been replaced with white text on black. The original boot artwork and small icons remain. The fixed-size bundle now has 17,016 more unused bytes in the application and 216,968 more in the separate demo resource. AF measurements from v13.8 remain enabled. Eye detection is still experimental and offline.

## v13.8 SPEED · AF diagnostics

This build records three HP focus setup call counts and the most recent parameter sets in reserved bytes of R94FILMA.DAT and R94FILMB.DAT. It leaves HP focus unchanged and does not detect eyes on the camera. No image data is added to the journal. Counts are cumulative since boot. A zero count is possible. The diagnostic cannot establish pixel format by itself.

In Analog Mode with Live View on, take one single still, wait for saving to finish, then half-press and release three times before a second single still. Wait for completion before connecting USB. Run tests/eye138.py with both journal paths. The separate tests/eye_roi138.py drives HP filter setup from synthetic tracked coordinates in emulation only.

## v13.7 SPEED

The counter now shows HP's current media count / estimated total at the selected quality. The total is the current count plus HP's estimate of additional stills. The camera may include other playback items. The estimate can change after deletion or a quality change. OK on the counter requests the shooting menu. A late repaint no longer clears the counter during capture. HP can still hide it while shooting. No extra counter window is queued during saving.

The v13.6 test recorded 18 JPEGs. The fastest triple had 2.533 and 2.033 second gaps. No four consecutive shots met the three-second target. Eye tracking remains a separate experiment.

## v13.6 SPEED

With Live Preview on, changing film via Movie in Live View now requests an HP OFF/LIVE cycle when the selection window expires. Checking the name alone leaves the finder running. The transition and 13 distinct preview descriptors passed ARM emulation. Check Acros to Velvia on the camera to confirm actual colour changes. The preview approximates the JPEG. Eye tracking remains an offline test.

## v13.5 SPEED

In Analog Mode with Live View active and the camera ready, press Movie once to show the current film in the HP status window. Press again within two seconds to cycle films. Live View should resume two seconds after the last press. Tested in ARM emulation only. Eye tracking on tilted synthetic faces remains a separate experiment.

The v13.4 camera log showed intervals of 1.858 and 2.879 seconds followed by 16.592 seconds. No four-shot sequence met the three-second target. The fourth request was forwarded without a recorded acceptance.

## v13.4 SPEED

FILM now tracks up to four concurrent ordinary stills. The fourth can be forwarded while the first JPEG is still open, subject to HP buffer availability and the earlier image events. Burst remains disabled. The ARM harness accepted direct and queued fourth shots at simulated 1.5 s intervals in all three finder modes. Physical speed and stability are unverified. A full buffer can still cause long pauses.

R129LOG.BIN retains per-part measurements. The paired journal retains the first part duration and reserves the remaining duplicate timing space. Standalone Pre-AF and Eye AF experiments now test motion prediction, reversal and reacquisition after a stale frame. These experiments do not operate the camera lens.

## v13.3 SPEED

In Analog Mode while ready, tap Movie once to see the current film. Tap again within two seconds to cycle. Each tap restarts the interval. The dark finder briefly shows the counter. Live View displays the film name on redraw. The previous view resumes after the interval.

A queued shot takes priority over reopening the counter. During saves, counter redraws clear the window and skip labels, numbers and histogram. Simulated three-shot sequences passed in all finder modes. Matching the speed of the dark finder is a hardware test goal. Pre-AF and Eye AF remain standalone ARM experiments.

## v13.2 counter and film button

A camera freeze on the first shot from the v13.1 counter was reported. This experimental mitigation suppresses counter re-entry during shutter exit and saves, and removes the periodic save refresh. The cause and fix remain unconfirmed on hardware.

In Analog Mode, tap the top Movie button while ready to cycle through 13 films. Live View shows the name on full redraw for two seconds. The counter shows the current film and the blank view briefly opens the counter. While saving, film changes are blocked.

## v13.1 three outstanding shots

FILM can now track up to three ordinary stills. HP decides whether the next exposure can start. Burst remains disabled. The ARM harness accepted three simulated exposures spaced 1.5 seconds apart in each finder state. Actual camera speed and buffer capacity are unverified.

R129LOG.BIN now records the requested finder state at shot acceptance and counts taps merged within 250 ms of a pending request. Rapid manual taps can contribute to that count. Compare separate runs with Live View, counter and blank screen. The standalone ARM9 eye patch tracker in tests/eye131.py uses synthetic frames and a manual seed. It does not control camera focus.

## v13.0 shutter queue

During Analog Mode saves, the first two half-press releases bypass HP's tap merging on one input path. FILM retains the latest pending tap while waiting for HP to acknowledge the preceding shot. Later taps no longer overwrite the forwarded timestamp. Pending requests still expire after two seconds. A third rapid tap can still merge.

The v12.9.2 baseline was 7.91 seconds between the closest exposure events in six frames. Test v13.0 without flash using separate taps one second apart, then repeat while holding half-press. Compare exposure events in R129LOG.BIN. Sub-three-second spacing remains a target. Eye tracking is an offline experiment only.

## v12.9.2 rear Print button

The Film selector starts with Acros and Velvia 100 in both the full and quick menus. Saved film IDs and recipe data are unchanged.

While shooting, tap the camera's Print button to cycle through Live View, the film counter and a dark screen. With Analog Mode off, Print switches between Live View and dark only. The dark choice suppresses automatic counter updates until Live View returns. Share and the dock transfer button retain their functions. Hardware confirmation pending.

The v12.9.1 flash-free log contained 14 completed frames (203–216), three successful replays and six overlapping capture pairs. The shortest HP exposure-event interval was 2.242 s (203–204), the only interval below 3 s. No counter paint was logged during these saves.

## v12.9.1 persistent finder counter

In Analog Mode, switching Live View off opens the film counter. The idle counter has no two-second timeout. Turning Live View on or turning Analog Mode off hides the counter. Menus, playback, warnings and HP power management retain priority. The 500 ms refresh is used only while saving.

## v12.9 centered hourglass

In Analog Mode a large white hourglass appears in the center of Live View and between the counter numbers while FILM is saving and cannot immediately forward another shot. It clears on the next repaint once the queue allows capture. The card may still be writing. The sand follows a half-second clock on redraw. Actual redraw cadence depends on HP's UI thread.

## v12.8.2 startup settings

Display Brightness starts at High and Camera Sounds at Low even with older preferences stored. Setup changes remain available during the session. HP power management can temporarily adjust the display.

The v12.8.1 log added three single shots, frames 200–202. HP exposure events were 4.967 s and 14.858 s apart. One pending request was replayed. The second frame spent 10.321 s waiting from exposure event to writer opening and another 10.067 s in file write calls. UI events may repeat and cannot be equated to physical taps.

## v12.8.1 AF and Burst rollback

**Avoid Burst on v12.8.** One camera blue-screened in Burst and required battery removal. No crash code was recorded. The timing log only includes completed frames.

- In v12.8.1 Analog Mode blocks HP BurstS2 again. Select single-shot mode. The experimental registration hook is removed. Two outstanding still captures and one pending tap remain supported. A shot may fire up to about two seconds after release. Menu and Play cancel a pending tap.
- The AF filter now covers two additional widget drawing paths and copies of the original bracket descriptors. Verify the frame on the camera before and after a shot.
- The v12.8 camera log contained nine Burst frames, each with a tracking depth of one. Of 17 single shots, frames 193 and 194 were 1.892 seconds apart by HP exposure event. A queued press was replayed once. This result was not sustained.

## AF fix in v12.6

The Live View frame can return while the previous JPEG is still being saved. A shutter release, exposure event or completion clears the hidden state. An earlier save completing no longer hides a new lock. This behavior passed ARM emulation and awaits camera confirmation.

In 12 flash-free v12.5 shots the shortest logged interval between HP exposure events was 3.025 seconds. The tester pressed approximately once per second. The shortest interval between presses associated with saved frames was 2.725 seconds. The one-slot pending request does not preserve every press. Two sampled JPEGs had 256-row middle strips in both orientations. Typical notification spacing increased from about 0.50 seconds at 1952 pixels wide to about 0.66 seconds at 2592 pixels wide. This supports a workload-dependent cadence. It does not establish a fixed delay.

## SPEED changes

- Image Quality now defaults to Custom, 5 MP, four stars. Saved settings take precedence. Check the Custom menu after an upgrade. Larger JPEGs may take longer to write.
- With a registered first capture and its exposure event, a new press can reach HP before the first JPEG opens. Two outstanding captures are supported. Sub-three-second spacing remains a camera test goal.
- Dedicated full-resolution Chrome and sparse Halation paths use the original pixel math. The halo kernel uses precomputed squared distances. Fast Save still skips both effects.
- The startup image uses slightly fewer chroma levels to fit the instrumentation. Captured image color precision is unchanged.

## Changes since v12.1

- Display Brightness defaults to High and Camera Sounds to Low. These two defaults apply at each startup.
- Analog Mode shows a centered AF frame and suppresses the original HP brackets. Setup wraps from the final row to the first on Down.
- A second shutter press can be accepted earlier. Camera tests on v12.3 confirmed overlapping requests, but did not demonstrate concurrent exposures or faster JPEG processing.
- The log reader flags incomplete or overlapping producer traces. Exclude these from phase comparisons.

## Shoot in Analog Mode

Open **FUJIFILM Analog Mode**, choose **Film**, optionally select **Recipe**, then set **Mode** to **On**. Press Share for the full menu or Display to toggle Auto Play.

- **Strength** adjusts recipe tone and color in 10% steps. At 0% the base film remains. The default 50% applies the original recipe strength. At 100% the effect doubles.
- **Grid** switches a 3×3 composition guide on or off. Date imprinting stays in HP's own menu. The Analog Mode Stamp row has been removed.
- **Fast Save** skips Chrome, Halation, Border, Light Leak and Clarity. The camera retains the settings for when Fast Save is off.
- **During a save**, a recipe change is staged for the next shot. With unchanged settings, a second press can reach HP's capture path while the previous JPEG is still being written. A queued press may fire later. Keep the camera aimed until it finishes. Actual overlap and speed depend on the camera.

The firmware works without an external recipe bank. To create the optional eight-recipe bank, run `python tests/films118.py` from a checkout in a directory without an existing `FILMS.BIN`. Place the generated file at the card root.

## JPEG timing in v12.9

`R129LOG.BIN` retains up to 32 completed Analog Mode shots in a 16 KiB circular log. Each record includes capture and write timings, queue events and up to 12 JPEG parts. Measurements cover byte count, event wait, cache maintenance, notification time and the next request. Producer and writer times overlap. A zero-tick interval can be shorter than the clock resolution.

The reader reports AF, HP exposure event, Retinex path, preview, FILM tables, spatial effects, JPEG command, journal and previous commit timings where available. Hardware sensor readout and physical shutter motion are not independently measured. An absent timestamp is not proof that a feature was off. Compare intervals within one uninterrupted session. Avoid mixing flash and non-flash shots.

Two full-resolution v12.3 files had nine middle segments of approximately 256 encoded rows apiece despite variable byte sizes. The notification cadence near 500 ms is consistent with strip processing. A fixed delay remains unproven. HP buffer readiness checks remain intact.

Read the log with `python tests/read_log129.py path/to/R129LOG.BIN`. The reader verifies each record's CRC and prints one JSON object per shot. [Firmware sources](demo/v129/) · [Build script](tests/build_v129.py) · [Release tests](tests/release_v129.py). Rebuilding requires the pinned FILM v8.2 base and the ARM toolchain.

## Desktop RAW tools

The following sections cover the original R707 RAW workflow and desktop experiments. The desktop gallery offers seven looks. Keep original camera JPEGs intact for RAW extraction.

## Stock capture

Use a backed-up SD card and stable power. This undocumented option was observed on one camera. Allow at least 25 MB free for the test.

1. Put an empty file named `ENRAW.XYZ` in the root of the SD card. Check that the name has no extra .txt suffix.
2. Safely disconnect storage, restart the camera and take a single 5 MP still. Wait for writing to finish.
3. Copy the original JPEG to a writable folder on your computer. Re-saving or sending it through a photo service can strip the embedded data.
4. To return to ordinary captures remove only the marker file and restart.

The test JPEG was 12,475,536 bytes. The extractor checks the APP7 structure and dimensions, since file size alone cannot identify a valid sample.

## Develop

Use Python 3.12. In a terminal at the project root run

```sh
python -m venv .venv
```

Activate with `.venv\\Scripts\\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` in a POSIX shell. Then run

```sh
python -m pip install -r requirements.txt
python filmi.py "path/to/your.JPG"
```

Open the generated `*-filmi/index.html` locally. Compare with Normal using the top button and select looks with the arrow keys. On Windows you can also drop the original JPEG onto `R707-Filmi.cmd`. The interface is in Finnish.

| Mode | Output |
| --- | --- |
| Normal | Camera JPEG preview |
| RAW | Developed mosaic using the experimental profile |
| Velvia 100 | Deep shadows and vivid slide color |
| Provia 100F | Softer color and more open shadows |
| X-TRA 400 | Higher black point and cool shadows |
| Classic Chrome | Restrained color |
| Nostalgic Neg. | Amber highlights |
| Eterna Cinema | Gentle contrast |
| Acros | Monochrome |

The DNG is written next to the input. Different existing DNGs are protected. Repeated runs refresh the preview folder. Keep the original JPEG for its EXIF, HP metadata and original sample codes. The DNG profile assumes RGGB, a fixed white balance, and an estimated black level. See [measurements and limitations](docs/raw.md).

## Other commands

- `python extract_hp_raw.py photo.JPG` saves the embedded TIFF and little-endian .raw.
- `python r707.py photo.JPG` writes DNG only. Also accepts the extracted .raw or .tif.
- `python calibrate.py photo.JPG` prints fit diagnostics using the extracted same-stem .raw alongside the JPEG. Use a scene with dark patches. It does not update the profile.
- `python cube.py developed.jpg look.cube result.png` applies a local normalized 3D LUT to an sRGB image. The LUT should expect sRGB input and produce sRGB output. Sizes 2–65, unit domain, red index fastest. No log encoding or gamut conversion is applied.
- `python -m unittest discover -s tests -p "test_dng.py"` runs synthetic round-trip tests.

Velvia 100, Provia 100F and X-TRA 400 are compact approximations fitted to [M-Film tables](https://github.com/HNGSeries/mfilm-canon-film-simulation/tree/main/ml-dev/films/spektra) derived from [spektrafilm by Andrea Volpato](https://github.com/andreavolpato/spektrafilm). Modified by M-Film and HP R707 FILM under [CC BY-SA 4.0](profiles/SPEKTRAFILM_LICENSE.txt). Keep the [change history](profiles/CHANGELOG.txt) with the profiles. The other ten camera looks interpret [Fujifilm's descriptions](https://fujifilm-dsc.com/en/manual/x-t5/menu_shooting/image_quality_setting/). The [original fits](docs/film-v3.md) were retuned for v4. Fidelity to physical film or a Fujifilm camera has not been measured.

[Suomenkielinen pikaohje](docs/fi.md)

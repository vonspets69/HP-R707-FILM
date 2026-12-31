# Film v4 on HP R707

The v4 update changes 220 bytes in seven palette records in the [v3](film-v3.md) build. Executable code, native HP effects, Live View, JPEG metadata, RAW control and ISO selection are unchanged. The SHA-256 of the tested package is `c524e39c0fff9bc2a8c2096420b034b2e5bdd513c3c28440db59085ecbff67b1`.

Velvia 100 uses stronger saturation and contrast. Provia 100F lifts midtones. X-TRA 400 emphasizes greens and cyan shadows. Nostalgic Neg. adds amber to middle and high tones. Eterna Cinema uses cool pastels and raised blacks. Classic Chrome has deep teal shadows with restrained reds. Acros increases monochrome contrast. These are creative adaptations. See the [credits and changes](../profiles/CHANGELOG.txt) and [profile license](../profiles/SPEKTRAFILM_LICENSE.txt).

## Comparison

Run `python -B tests/check_v4.py` with the original v3 package under build/film-v3 and the packed v4 candidate under build/film-v4. Both use the local filename R707-FILM-OFFLINE-UNVERIFIED.fwi. Passing JPEG paths as arguments evaluates their H3X0 previews. With no arguments the test uses a synthetic RGB grid. The script confirms all bytes outside the seven palette records match v3.

The table reports mean absolute separation per RGB channel on a 0–255 scale. Each pair used the same eight local v3 flash-shot previews as input. Each version was modeled independently using its embedded matrix and curves. This measures a software prediction of separation. See [v5](film-v5.md) for subsequent camera observations.

| Pair | v3 | v4 |
| --- | ---: | ---: |
| Nostalgic Neg. / Eterna Cinema | 10.44 | 31.35 |
| Nostalgic Neg. / Acros | 14.77 | 22.48 |
| Nostalgic Neg. / Velvia 100 | 14.08 | 17.53 |
| Nostalgic Neg. / Classic Chrome | 8.03 | 22.83 |
| Nostalgic Neg. / Provia 100F | 10.93 | 13.97 |
| Nostalgic Neg. / X-TRA 400 | 13.90 | 27.13 |
| Eterna Cinema / Acros | 14.42 | 28.82 |
| Eterna Cinema / Velvia 100 | 21.58 | 31.64 |
| Eterna Cinema / Classic Chrome | 10.28 | 29.63 |
| Eterna Cinema / Provia 100F | 17.37 | 20.56 |
| Eterna Cinema / X-TRA 400 | 20.32 | 22.73 |
| Acros / Velvia 100 | 15.86 | 18.41 |
| Acros / Classic Chrome | 11.29 | 15.94 |
| Acros / Provia 100F | 12.27 | 18.81 |
| Acros / X-TRA 400 | 19.69 | 24.32 |
| Velvia 100 / Classic Chrome | 13.76 | 19.58 |
| Velvia 100 / Provia 100F | 4.59 | 14.33 |
| Velvia 100 / X-TRA 400 | 9.91 | 21.43 |
| Classic Chrome / Provia 100F | 10.25 | 18.25 |
| Classic Chrome / X-TRA 400 | 15.99 | 18.18 |
| Provia 100F / X-TRA 400 | 11.80 | 14.46 |

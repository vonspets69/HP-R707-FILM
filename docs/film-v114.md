# R707 FILM v11.4 TEST

Experimental build for the HP Photosmart R707. Installation was reported successful on one camera. Menu behavior and exposure changes still need physical verification. Recovery from interrupted updates is unverified.

Use R707-FILM-v11.4-TEST.fwi as tahiPP1t.fwi at the card root. SHA-256

    c45c2d0e5d07fb38fb589e12abd4048709e84f698d4ca125f2b1f2786f1c6bdb

FILMS.BIN is an optional recipe bank for the card root.

## Changes since v10.3

* Resume the last row on four tabs, with separate quick and full Analog positions and memory for 19 option lists. Confirmation dialogs keep their original defaults. Navigation is saved with the next journal update.
* Fast Save defaults to On. It skips Chrome, Halation, Border, Light Leak and Clarity but retains the configured values. Switch it off for those effects.
* Auto ISO+ is opt-in. It can raise automatic sensitivity up to ISO 400 to shorten exposure. Manual ISO remains independent. Flash behavior is unconfirmed.
* AF offers HP, Gate, Fast, Fine and Night. Fine requests the native fine search. Night increases the score threshold.
* Last Hist shows a sampled shot histogram under the counter. With Live View off, tap Share to request the counter.
* Separate timing for HP write calls and JPEG writer duration. Neither measures raw SD card throughput.

## Verification

Run python tests/build_v114.py BASE.fwi then python tests/release_v114.py BASE.fwi with the pinned v8.2 base and ARM test dependencies. The release suite compared 8,120 modeled pages and detected injected corruption. Synthetic Auto ISO+ tests shortened 163 of 287 exposure plans and preserved 861 manual comparisons.

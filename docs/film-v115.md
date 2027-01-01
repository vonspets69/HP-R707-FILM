# R707 FILM v11.5 TEST

Experimental HP Photosmart R707 firmware. Hardware testing is pending. A failed update can leave the camera unable to boot.

Use R707-FILM-v11.5-TEST.fwi as tahiPP1t.fwi at the card root. SHA-256

    2674af7e5765b2c4768a7727dba0d2ac43265d139565af383ac84e1c3a943a68

The new 320 x 240 Fuji startup artwork is built in. The release test decodes it through HP's ARM decoder and checks the frame against the source conversion.

## Analog Mode defaults

New sessions without a saved profile start with Acros at 100%, neutral WB, Orange stamp, Live Preview, Fast Save, Last Hist, Fast AF, AF Recovery and Auto ISO+ enabled. Guide, Grain, Vignette, Bracket and spatial effects are off. Tone and color adjustments start at zero. No SD recipe is selected.

Existing saved profiles take priority. Mode activation and flash remain user choices. The optional FILMS.BIN recipe bank is unchanged. For the other controls see the [v11.4 notes](https://github.com/vonspets69/HP-R707-FILM/blob/main/docs/film-v114.md).

Build with tests/build_v115.py and tests/release_v115.py using the pinned v8.2 base.

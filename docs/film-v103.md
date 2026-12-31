# R707 FILM v10.3 TEST

Experimental HP Photosmart R707 firmware. Camera validation is pending. An interrupted or faulty update may leave the camera unable to boot.

Use R707-FILM-v10.3-TEST.fwi as tahiPP1t.fwi at the card root. SHA-256

    5348fce8eaf3584ab53d1b92685617dfb71d17c58682b24dfe055ee8756d58e1

FILMS.BIN is an optional recipe bank for the card root. Built-in films work without it.

## Analog Mode

In Live View, tap Share for six shortcuts or hold Share for the full menu. Settings remain editable with Mode On. The counter no longer limits roll length. Four new options appear before Mode and default to Off.

* Guide draws framing lines for 1:1, 3:2, 16:9 or 2.39:1 without cropping the JPEG.
* Last Hist displays a 32-bin brightness histogram from a sampled 320 x 240 shot preview. It does not update continuously.
* AF Gate filters small score changes during fine focus search.
* AF Recovery rejects zero-score or out-of-range fitted peaks and falls back to HP fine search.

Several settings share a film icon to fit the available space. Verify playback, Live View switching and focus on hardware before relying on these options.

## Verification

With the v8.2 base and ARM build environment, run python tests/build_v103.py BASE.fwi then python tests/release_v103.py BASE.fwi. The release suite compared all 8,120 modeled pages and detected injected corruption. Emulation covers menu navigation, drawing, AF, preview sampling and JPEG effects.

For comparison, two v10.1 Eterna Cinema 75% shots took 1.33 and 1.28 seconds from full press to image ready. JPEG writer intervals were 5.34 and 5.28 seconds. Total completion times were 7.36 and 6.66 seconds. These timings do not isolate mechanical shutter lag or SD throughput.

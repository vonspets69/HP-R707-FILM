#ifndef R707_PALETTE_H
#define R707_PALETTE_H
#include "film.h"

/* Internal recipe shared by the RGB reference and the pipeline model. */
struct palette {
    int16_t mix[3][3]; /* thousandths */
    uint8_t curve[3][7];
};
const struct palette *film_palette(enum film_mode mode);
#endif

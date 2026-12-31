#ifndef R707_FILM_H
#define R707_FILM_H
#include <stdint.h>
#include <stddef.h>

enum film_mode { NORMAL, RAW_JPEG, ILTA, SATAMA, HOPEA, DIA, KATU, PROVIA, XTRA,
                 ASTIA, CLASSIC_NEG, REALA, BLEACH, PRO_HI, PRO_STD, MODE_COUNT };
struct film_plan {
    enum film_mode mode;
    int keep_raw;
};

/* Snapshot the selection at shutter time. The platform owns storage. */
int film_select(struct film_plan *plan, unsigned selection);
/* In-place interleaved RGB8, after color conversion, before JPEG. */
int film_row(const struct film_plan *plan, uint8_t *rgb, size_t pixels);
#endif

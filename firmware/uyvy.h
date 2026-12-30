#ifndef R707_UYVY_H
#define R707_UYVY_H
#include "film.h"

enum film_range { FILM_FULL, FILM_VIDEO };
/* One CPU-owned packed Cb Y0 Cr Y1 frame, BT.601 coefficients.
 * Pass a stable plan from menu_plan. Row padding is never modified.
 * For a single row, set height=1. Never supply Bayer or JPEG data. */
int film_uyvy(const struct film_plan *plan, uint8_t *frame, size_t capacity,
              size_t width, size_t height, size_t pitch, enum film_range range);
#endif

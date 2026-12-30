#ifndef R707_IPIPE_H
#define R707_IPIPE_H
#include "film.h"

/* Logical samples for experiments. This is not a hardware register layout. */
#define FILM_NODES 129
struct film_pipeline {
    int16_t matrix[3][3]; /* signed, 10 fractional bits */
    uint16_t curve[3][FILM_NODES]; /* 0..4095, one table per RGB channel */
};

/* Supply the original full-color settings on every call. Output must be
 * separate. Invalid input or coefficient overflow leaves output untouched. */
int film_prepare(const struct film_plan *plan, const struct film_pipeline *base,
                 struct film_pipeline *out);

enum film_action { FILM_INVALID = -1, FILM_ORIGINAL, FILM_SEPARATE_CURVES };
/* Snapshot the committed menu choice once. The caller publishes out only
 * on FILM_SEPARATE_CURVES. Never override a stock monochrome/tinted look. */
enum film_action film_capture(const struct film_plan *plan, unsigned stock_color,
                              unsigned table_count, const struct film_pipeline *base,
                              struct film_pipeline *out);
/* In-place emulator adapter. Caller owns nine matrix words and three
 * non-overlapping 130-word RAM tables exclusively for the whole call. */
enum film_action film_apply_tables(const struct film_plan *plan, uint16_t *mix,
                                   uint16_t *tables, unsigned shared);
#endif

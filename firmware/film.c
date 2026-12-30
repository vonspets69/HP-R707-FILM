#include "palette.h"

#define SILVER {4,17,50,136,208,238,254}
static const struct palette palettes[] = {
    {{{1030,20,-50},{60,960,-20},{25,105,870}},
     {{14,35,75,151,216,240,255},{17,33,66,133,197,225,249},{26,47,75,123,171,205,235}}},
    {{{890,120,-10},{20,920,60},{-60,140,920}},
     {{6,22,44,106,187,226,250},{18,39,68,132,195,225,246},{26,52,84,144,191,218,237}}},
    {{{295,605,100},{295,605,100},{295,605,100}},
     {SILVER,SILVER,SILVER}},
    {{{1150,-120,-30},{-40,1100,-60},{-40,-130,1170}},
     {{1,22,55,136,208,239,255},{2,24,57,134,208,236,253},{5,29,60,131,204,236,255}}},
    {{{900,120,-20},{80,880,40},{60,200,740}},
     {{7,21,52,132,205,235,253},{11,29,60,129,195,225,249},{18,39,67,125,179,213,239}}}
};
static const int32_t knots[] = {0,32000,64000,128000,192000,224000,255000};

const struct palette *film_palette(enum film_mode mode) {
    if (mode < ILTA || (unsigned)mode >= MODE_COUNT) return NULL;
    return &palettes[mode - ILTA];
}

int film_select(struct film_plan *plan, unsigned selection) {
    if (!plan || selection >= MODE_COUNT) return -1;
    plan->mode = (enum film_mode)selection;
    plan->keep_raw = selection == RAW_JPEG;
    return 0;
}

static uint8_t tone(const uint8_t *curve, int32_t x) {
    if (x <= 0) return curve[0];
    if (x >= 255000) return curve[6];
    /* The three fixed interval widths let ARM compilers use multiply/shift. */
    unsigned i = x < 64000 ? (x >= 32000 ? 1 : 0) :
                 x < 192000 ? (x >= 128000 ? 3 : 2) : (x >= 224000 ? 5 : 4);
    int32_t delta = (x - knots[i]) * (curve[i+1] - curve[i]);
    /* Width is one of 31000, 32000, 64000. Curves are nondecreasing.
     * floor(2^32 / width) underestimates the quotient by at most one
     * for a 32-bit numerator. Correct the remainder exactly. */
    uint32_t width = (uint32_t)(knots[i+1]-knots[i]);
    uint32_t inv = i==5 ? 138547u : (i==2 || i==3 ? 67108u : 134217u);
    uint32_t n = (uint32_t)delta + width/2;
    uint32_t step = (uint32_t)(((uint64_t)n*inv)>>32);
    step += (n - step*width >= width);
    return (uint8_t)(curve[i] + step);
}

int film_row(const struct film_plan *plan, uint8_t *rgb, size_t pixels) {
    if (!plan || (unsigned)plan->mode >= MODE_COUNT || (!rgb && pixels)
        || pixels > SIZE_MAX / 3) return -1;
    if (plan->mode < ILTA) return 0;
    const struct palette *p = film_palette(plan->mode);
    for (size_t n = 0; n < pixels; ++n, rgb += 3) {
        int32_t r = rgb[0], g = rgb[1], b = rgb[2];
        for (unsigned c = 0; c < 3; ++c) {
            const int16_t *m = p->mix[c];
            rgb[c] = tone(p->curve[c], r*m[0] + g*m[1] + b*m[2]);
        }
    }
    return 0;
}

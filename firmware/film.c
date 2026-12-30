#include "palette.h"

/* Derived profiles Velvia 100, Provia 100F and X-TRA 400 are CC BY-SA 4.0.
 * Source: spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm
 * Modified by M-Film and HP R707 FILM. See profiles/CHANGELOG.txt. */
static const struct palette palettes[] = {
    /* Nostalgic Neg. */
    {{{1050,5,-55},{30,985,-15},{0,85,915}},
     {{6,27,64,140,213,241,255},{7,26,59,131,201,232,252},{10,33,64,122,179,213,241}}},
    /* Eterna Cinema */
    {{{815,155,30},{65,885,50},{55,180,765}},
     {{14,39,66,128,189,218,244},{16,42,70,130,189,218,243},{21,47,75,132,188,216,240}}},
    /* Acros */
    {{{310,620,70},{310,620,70},{310,620,70}},
     {{2,19,51,134,211,239,254},{2,19,51,134,211,239,254},{2,19,51,134,211,239,254}}},
    /* Velvia 100 */
    {{{675,333,-8},{90,846,64},{52,204,744}},
     {{4,4,40,146,225,244,248},{1,9,30,139,223,238,249},{2,12,32,130,217,239,247}}},
    /* Classic Chrome */
    {{{870,170,-40},{55,895,50},{65,215,720}},
     {{3,15,43,123,199,232,253},{5,21,53,128,197,228,251},{8,30,62,129,188,219,245}}},
    /* Provia 100F */
    {{{704,278,18},{152,748,100},{106,266,628}},
     {{2,6,50,141,219,241,248},{1,12,43,137,215,234,248},{2,11,41,127,210,237,248}}},
    /* X-TRA 400 */
    {{{721,424,-145},{9,921,70},{-115,-38,1153}},
     {{13,15,39,151,227,244,250},{20,30,34,140,222,231,246},{30,30,31,143,226,232,232}}}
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

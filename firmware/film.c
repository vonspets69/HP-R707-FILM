#include "palette.h"

/* Derived profiles Velvia 100, Provia 100F and X-TRA 400 are CC BY-SA 4.0.
 * Source: spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm
 * Modified by M-Film and HP R707 FILM. See profiles/CHANGELOG.txt. */
#ifndef R707_PACKED
static
#else
/* The offline camera link reads these constants directly from ARM. */
_Static_assert(sizeof(struct palette) == 40, "Unexpected palette stride");
#endif
const struct palette palettes[] = {
    /* Nostalgic Neg. */
    {{{1080,15,-95},{75,955,-30},{35,185,780}},
     {{15,42,88,170,234,248,255},{8,24,58,136,208,235,250},{10,23,48,104,165,204,238}}},
    /* Eterna Cinema */
    {{{605,305,90},{145,690,165},{100,285,615}},
     {{30,55,83,136,188,213,238},{31,55,86,138,191,218,244},{47,78,109,161,207,227,246}}},
    /* Acros */
    {{{360,600,40},{360,600,40},{360,600,40}},
     {{2,12,39,132,219,245,254},{2,12,39,132,219,245,254},{2,12,39,132,219,245,254}}},
    /* Velvia 100 */
    {{{1180,-135,-45},{-35,1110,-75},{-30,-152,1182}},
     {{3,13,48,146,224,244,253},{2,11,45,135,217,240,252},{5,18,53,145,226,245,254}}},
    /* Classic Chrome */
    {{{805,235,-40},{110,805,85},{30,260,710}},
     {{3,12,32,108,193,227,249},{8,28,58,124,193,225,245},{14,38,66,119,174,207,239}}},
    /* Provia 100F */
    {{{885,120,-5},{45,900,55},{20,120,860}},
     {{6,35,75,148,212,235,252},{5,35,72,144,208,233,251},{6,33,67,133,197,226,249}}},
    /* X-TRA 400 */
    {{{885,255,-140},{-55,1090,-35},{-95,-50,1145}},
     {{13,19,43,122,213,242,253},{21,44,84,159,230,245,251},{33,54,78,132,195,217,238}}},
    /* Original R707 approximations of six additional film simulations. */
    /* ASTIA/SOFT */
    {{{965,75,-40},{40,946,14},{-20,65,955}},
     {{12,43,82,151,211,235,251},{10,39,75,142,205,232,250},{18,49,85,149,211,237,254}}},
    /* CLASSIC Neg. */
    {{{1085,10,-95},{-60,1020,40},{-50,225,825}},
     {{6,13,35,131,227,247,254},{16,34,62,132,203,231,247},{25,45,65,111,173,212,240}}},
    /* REALA ACE */
    {{{1020,-15,-5},{-10,1025,-15},{0,-30,1030}},
     {{1,20,52,129,206,237,255},{2,22,54,130,206,236,254},{4,25,57,131,205,234,252}}},
    /* ETERNA BLEACH BYPASS */
    {{{460,475,65},{250,620,130},{210,480,310}},
     {{0,6,26,111,218,244,253},{2,9,32,118,223,246,254},{8,16,42,128,226,247,255}}},
    /* PRO Neg. Hi */
    {{{895,130,-25},{80,870,50},{30,155,815}},
     {{3,23,56,143,218,239,252},{4,23,52,132,209,234,250},{9,27,56,125,198,226,246}}},
    /* PRO Neg. Std */
    {{{785,165,50},{125,770,105},{60,200,740}},
     {{17,49,82,142,198,225,248},{15,45,77,136,194,223,247},{18,48,78,134,190,219,245}}}
};
_Static_assert(sizeof palettes / sizeof palettes[0] == MODE_COUNT - ILTA, "Recipe count");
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

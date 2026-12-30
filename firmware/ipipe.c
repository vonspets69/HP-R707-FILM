#include "ipipe.h"
#include "palette.h"

/* Round to nearest, then absorb the row residual in the largest coefficient
 * so the film mix preserves neutral inputs exactly before composition. */
static void quantize(const int16_t *src, int32_t *dst) {
    int32_t residual = 1024;
    unsigned largest = 0;
    for (unsigned i = 0; i < 3; i++) {
        int32_t n = src[i] * 1024;
        dst[i] = (n + (n < 0 ? -500 : 500)) / 1000;
        residual -= dst[i];
        if (src[i] > src[largest]) largest = i;
    }
    dst[largest] += residual;
}

/* Apply a continuous film curve to a 12-bit ordinate. The largest product
 * before dividing by the interval width is at most 64 * 4095 * 255. */
static uint16_t curve12(const uint8_t *curve, uint32_t code) {
    static const uint8_t x[] = {0, 32, 64, 128, 192, 224, 255};
    uint32_t t = code * 255;
    unsigned i = 0;
    while (i < 5 && t > x[i+1] * 4095u) ++i;
    uint32_t delta = (t - x[i] * 4095u) * (curve[i+1] - curve[i]);
    uint32_t step = i == 5 ? (delta + 15) / 31 :
                    i == 2 || i == 3 ? (delta + 32) / 64 : (delta + 16) / 32;
    return (uint16_t)((curve[i] * 4095u + step + 127) / 255);
}

static int compose(const struct palette *p, const int16_t base[3][3],
                   int16_t matrix[3][3]) {
    for (unsigned c = 0; c < 3; ++c) {
        int32_t row[3];
        quantize(p->mix[c], row);
        for (unsigned j = 0; j < 3; ++j) {
            /* The five mixes have absolute row sums below 1500 in Q10. */
            int32_t sum = 0;
            for (unsigned k = 0; k < 3; ++k)
                sum += row[k] * base[k][j];
            /* Portable floor division like the observed arithmetic shift. */
            int32_t q = sum >= 0 ? sum / 1024 : -1 - ((-1 - sum) / 1024);
            if (q < INT16_MIN || q > INT16_MAX) return -1;
            matrix[c][j] = (int16_t)q;
        }
    }
    return 0;
}

/* Work on a private RAM image with three 130-word slots. Validate the entire
 * input before modifying anything. Expand the shared source into slots 2 and
 * 1 first so slot 0 still contains the original values for every channel. */
enum film_action film_apply_tables(const struct film_plan *plan, uint16_t *mix,
                                   uint16_t *tables, unsigned shared) {
    if (!plan || !mix || !tables || shared > 1 || (unsigned)plan->mode >= MODE_COUNT)
        return FILM_INVALID;
    const struct palette *p=film_palette(plan->mode);
    if (!p || plan->keep_raw) return FILM_ORIGINAL;
    int16_t base[3][3], matrix[3][3];
    for (unsigned c=0; c<3; c++) {
        for (unsigned k=0; k<3; k++) base[c][k]=(int16_t)mix[3*c+k];
        if (shared && c) continue;
        for (unsigned i=0; i<FILM_NODES; i++)
            if (tables[130*c+i]>4095) return FILM_INVALID;
    }
    if (compose(p,base,matrix)) return FILM_INVALID;
    for (unsigned c=3; c-- > 0;) {
        for (unsigned k=0; k<3; k++) mix[3*c+k]=(uint16_t)matrix[c][k];
        const uint16_t *source=shared ? tables : tables+130*c;
        for (unsigned i=0; i<FILM_NODES; i++)
            tables[130*c+i]=curve12(p->curve[c],source[i]);
    }
    return FILM_SEPARATE_CURVES;
}

static int prepare(const struct film_plan *plan, const struct film_pipeline *base,
                   struct film_pipeline *out, unsigned count) {
    if (!plan || !base || !out || base == out ||
        (unsigned)plan->mode >= MODE_COUNT) return -1;
    const struct palette *p = film_palette(plan->mode);
    int16_t matrix[3][3];
    for (unsigned c = 0; c < 3; ++c) {
        for (unsigned i = 0; i < FILM_NODES; ++i)
            if (base->curve[count == 1 ? 0 : c][i] > 4095) return -1;
    }
    if (p && compose(p,base->matrix,matrix)) return -1;
    for (unsigned c = 0; c < 3; ++c) {
        for (unsigned j = 0; j < 3; ++j)
            out->matrix[c][j] = p ? matrix[c][j] : base->matrix[c][j];
        for (unsigned i = 0; i < FILM_NODES; ++i) {
            uint16_t value = base->curve[count == 1 ? 0 : c][i];
            out->curve[c][i] = p ? curve12(p->curve[c], value) : value;
        }
    }
    return 0;
}

int film_prepare(const struct film_plan *plan, const struct film_pipeline *base,
                 struct film_pipeline *out) {
    return prepare(plan, base, out, 3);
}

enum film_action film_capture(const struct film_plan *plan, unsigned stock_color,
                              unsigned table_count, const struct film_pipeline *base,
                              struct film_pipeline *out) {
    if (!plan || (unsigned)plan->mode >= MODE_COUNT ||
        (table_count != 1 && table_count != 3)) return FILM_INVALID;
    if (stock_color || plan->mode < ILTA || plan->keep_raw) return FILM_ORIGINAL;
    if (prepare(plan, base, out, table_count)) return FILM_INVALID;
    return FILM_SEPARATE_CURVES;
}

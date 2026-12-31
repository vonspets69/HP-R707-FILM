#include "menu.h"

/* Keep the narrow and UTF-16 lists in the same display order. */
#define COLOR_OPTIONS(X) \
    X(NORMAL, "Full Color") X(COLOR_BW, "Black & White") X(COLOR_SEPIA, "Sepia") \
    X(ILTA, "Nostalgic Neg.") X(SATAMA, "Eterna Cinema") X(HOPEA, "Acros") X(DIA, "Velvia 100") \
    X(KATU, "Classic Chrome") X(PROVIA, "Provia 100F") X(XTRA, "X-TRA 400") \
    X(ASTIA, "ASTIA/SOFT") \
    X(CLASSIC_NEG, "CLASSIC Neg.") \
    X(REALA, "REALA ACE") \
    X(BLEACH, "ETERNA BLEACH BYPASS") \
    X(PRO_HI, "PRO Neg. Hi") \
    X(PRO_STD, "PRO Neg. Std") \
    X(COLOR_HELP, "Help...")

#define FITS_EXIF(id, text) _Static_assert(sizeof(text) <= 24, "EXIF name too long");
COLOR_OPTIONS(FITS_EXIF)
#undef FITS_EXIF

#define LABEL(id, text) [id]=text,
#define ID(id, text) id,
#define WIDE(id, text) u##text,
static const char *const labels[COLOR_ROWS] = { COLOR_OPTIONS(LABEL) };
static const unsigned char order[COLOR_ROWS] = { COLOR_OPTIONS(ID) };
#ifdef R707_LINKED_LAB
const uint16_t *const color_rows[COLOR_ROWS + 1] = { COLOR_OPTIONS(WIDE) NULL };
#endif
#undef LABEL
#undef ID
#undef WIDE
#undef COLOR_OPTIONS

unsigned menu_id(unsigned row) {
    return row < COLOR_ROWS ? order[row] : COLOR_ROWS;
}

const char *menu_label(unsigned id) {
    return id < COLOR_ROWS ? labels[id] : NULL;
}

void menu_init(struct film_menu *m) {
    if (!m) return;
    m->cursor = m->saved = NORMAL;
    m->open = 0;
}

enum menu_result menu_open_color(struct film_menu *m, unsigned selector, unsigned stock) {
    if (!m || selector != R707_COLOR_SELECTOR || stock > HP_SEPIA ||
        m->open || m->saved >= COLOR_COUNT || m->cursor >= COLOR_ROWS) return UNHANDLED;
    if (stock == HP_BW) m->saved = COLOR_BW;
    else if (stock == HP_SEPIA) m->saved = COLOR_SEPIA;
    else if (m->saved == COLOR_BW || m->saved == COLOR_SEPIA) m->saved = NORMAL;
    return menu_key(m, MENU_ENTER);
}

enum menu_result menu_key(struct film_menu *m, enum menu_event key) {
    if (!m || m->saved >= COLOR_COUNT || m->cursor >= COLOR_ROWS) return UNHANDLED;
    if (!m->open) {
        if (key != MENU_ENTER) return UNHANDLED;
        m->cursor = m->saved;
        m->open = 1;
        return REDRAW;
    }
    switch (key) {
    case MENU_UP:
    case MENU_DOWN:
        for (unsigned row = 0; row < COLOR_ROWS; ++row) {
            if (order[row] != m->cursor) continue;
            if (key == MENU_UP) row = row ? row - 1 : COLOR_ROWS - 1;
            else row = row + 1 == COLOR_ROWS ? 0 : row + 1;
            m->cursor = order[row];
            return REDRAW;
        }
        return UNHANDLED;
    case MENU_OK:
        if (m->cursor == COLOR_HELP) return SHOW_HELP;
        m->saved = m->cursor;
        m->open = 0;
        return ACCEPTED;
    case MENU_CANCEL:
        m->cursor = m->saved;
        m->open = 0;
        return CANCELLED;
    default:
        return UNHANDLED;
    }
}

int menu_color(const struct film_menu *m, enum frame_use use, struct color_selection *out) {
    if (!m || !out || (use != VIEWFINDER && use != STILL)) return -1;
    unsigned id = use == VIEWFINDER && m->open && m->cursor != COLOR_HELP ? m->cursor : m->saved;
    if (id >= COLOR_COUNT) return -1;
    out->stock = id == COLOR_BW ? HP_BW : id == COLOR_SEPIA ? HP_SEPIA : HP_FULL;
    if (film_select(&out->film, out->stock == HP_FULL ? id : NORMAL)) return -1;
    if (use == VIEWFINDER) out->film.keep_raw = 0;
    return 0;
}

int menu_plan(const struct film_menu *m, enum frame_use use, struct film_plan *out) {
    struct color_selection choice;
    if (!out || menu_color(m, use, &choice)) return -1;
    *out = choice.film;
    return 0;
}

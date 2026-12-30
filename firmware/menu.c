#include "menu.h"

static const char *const labels[COLOR_ROWS] = {
    [NORMAL]="Full Color", [RAW_JPEG]="RAW + JPEG", [ILTA]="Evening",
    [SATAMA]="Harbor", [HOPEA]="Silver", [DIA]="Slide", [KATU]="Street",
    [COLOR_BW]="Black & White", [COLOR_SEPIA]="Sepia", [COLOR_HELP]="Help..."
};

static const unsigned char order[COLOR_ROWS] = {
    NORMAL, COLOR_BW, COLOR_SEPIA, ILTA, SATAMA, HOPEA, DIA, KATU, RAW_JPEG, COLOR_HELP
};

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
    else if (m->saved >= MODE_COUNT) m->saved = NORMAL;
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

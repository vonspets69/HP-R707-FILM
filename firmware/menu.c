#include "menu.h"

static const char *const labels[MODE_COUNT] = {
    [NORMAL]="Normal", [RAW_JPEG]="RAW + JPEG", [ILTA]="Ilta",
    [SATAMA]="Satama", [HOPEA]="Hopea", [DIA]="Dia", [KATU]="Katu"
};

const char *menu_label(unsigned id) {
    return id < MODE_COUNT ? labels[id] : NULL;
}

void menu_init(struct film_menu *m) {
    if (!m) return;
    m->cursor = m->saved = NORMAL;
    m->open = 0;
}

enum menu_result menu_key(struct film_menu *m, enum menu_event key) {
    if (!m || m->saved >= MODE_COUNT || m->cursor >= MODE_COUNT) return UNHANDLED;
    if (!m->open) {
        if (key != MENU_ENTER) return UNHANDLED;
        m->cursor = m->saved;
        m->open = 1;
        return REDRAW;
    }
    switch (key) {
    case MENU_UP:
        m->cursor = m->cursor ? m->cursor-1 : MODE_COUNT-1;
        return REDRAW;
    case MENU_DOWN:
        m->cursor = m->cursor+1 == MODE_COUNT ? 0 : m->cursor+1;
        return REDRAW;
    case MENU_OK:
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

int menu_plan(const struct film_menu *m, enum frame_use use, struct film_plan *out) {
    if (!m || !out || (use != VIEWFINDER && use != STILL)) return -1;
    unsigned preview = use == VIEWFINDER && m->open;
    if (film_select(out, preview ? m->cursor : m->saved)) return -1;
    if (use == VIEWFINDER) out->keep_raw = 0;
    return 0;
}

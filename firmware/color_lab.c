/* Private R707 2.00.24 application link for the ARM emulator.
 * The bank below is simulated RAM. There is no physical I/O in this build. */
#include "menu.h"
#include "ipipe.h"

extern void hp_raw_mode(unsigned enabled);
extern void hp_list(void *view, const uint16_t *const *rows, unsigned flags);

extern const uint16_t *const color_rows[COLOR_ROWS + 1];

/* This single initialized byte travels with the lab image. No C runtime
 * startup, BSS clearing or separate scratch allocation is required. */
static uint8_t saved __attribute__((section(".data.selection"))) = NORMAL;

/* Preserve native BW and Sepia. Film and RAW share HP's Full Color. */
unsigned color_initial(unsigned native) {
    if (native == HP_FULL && saved >= RAW_JPEG && saved < MODE_COUNT) {
        for (unsigned row=0; row<COLOR_COUNT; ++row)
            if (menu_id(row)==saved) return row;
    }
    return native;
}

unsigned color_list(void *view) {
    uint16_t *fields = view;
#ifndef R707_PACKED
    fields[0x7c/2]=(uint16_t)color_initial(fields[0x7c/2]);
#endif
    hp_list(view, color_rows, 0);
    /* Match the original Color constructor after hp_list returns. */
    fields[0x70/2]=1;
    return 0;
}

static struct color_selection selection(unsigned id) {
    struct film_menu session = {id, id, 0};
    struct color_selection choice = {{NORMAL, 0}, HP_FULL};
    menu_color(&session, STILL, &choice);
    return choice;
}

unsigned color_commit(unsigned row) {
    unsigned id=menu_id(row);
    if (id >= COLOR_COUNT) return selection(saved).stock;
    struct color_selection choice=selection(id);
    saved=(uint8_t)id;
    hp_raw_mode((unsigned)choice.film.keep_raw);
    return choice.stock;
}

/* Requires exclusive CPU ownership of a stable RAM snapshot. */
enum film_action color_finish(uint16_t *bank) {
    struct color_selection choice=selection(saved);
    if (choice.stock || choice.film.mode < ILTA) return FILM_ORIGINAL;
    unsigned shared=bank[0xaa/2];
    if (shared>1) return FILM_INVALID;
    enum film_action action=film_apply_tables(&choice.film, bank+0x5e/2,
                                              bank+0xac/2, shared);
    if (action == FILM_SEPARATE_CURVES) bank[0xaa/2]=0;
    return action;
}

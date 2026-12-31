/* Private R707 2.00.24 application link for the ARM emulator.
 * The bank below is simulated RAM. There is no physical I/O in this build. */
#include "menu.h"
#include "ipipe.h"

_Static_assert(COLOR_COUNT == 16 && ILTA == 2, "Check ARM Color row bounds");
extern void hp_list(void *view, const uint16_t *const *rows, unsigned flags);

extern const uint16_t *const color_rows[COLOR_ROWS + 1];

/* This single initialized byte travels with the lab image. No C runtime
 * startup, BSS clearing or separate scratch allocation is required. */
uint8_t saved __attribute__((section(".data.selection"))) = NORMAL;

/* Store a display row. HP owns the unrelated RAW flag in Image Quality. */
unsigned color_initial(unsigned native) {
    return native == HP_FULL && saved >= 3 && saved < COLOR_COUNT ? saved : native;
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

unsigned color_commit(unsigned row) {
    if (row < COLOR_COUNT) saved=(uint8_t)row;
    return saved <= HP_SEPIA ? saved : HP_FULL;
}

/* The film rows follow the three HP rows. Only the JPEG pipeline
 * uses these tables, even when HP appends an APP7 mosaic. */
#ifndef R707_PACKED
enum film_action color_finish(uint16_t *bank) {
    if (saved < 3 || saved >= COLOR_COUNT) return FILM_ORIGINAL;
    /* Rows starting at 3 correspond to contiguous recipe IDs starting at 2. */
    struct film_plan plan = {(enum film_mode)(saved-1), 0};
    unsigned shared=bank[0xaa/2];
    if (shared>1) return FILM_INVALID;
    enum film_action action=film_apply_tables(&plan, bank+0x5e/2,
                                              bank+0xac/2, shared);
    if (action == FILM_SEPARATE_CURVES) bank[0xaa/2]=0;
    return action;
}
#endif

/* Private R707 2.00.24 application link for the ARM emulator.
 * The bank below is simulated RAM. There is no physical I/O in this build. */
#include "menu.h"
#include "ipipe.h"

extern void hp_raw_mode(unsigned enabled);
extern void hp_list(void *view, const uint16_t *const *rows, unsigned flags);

static struct film_menu session;
static struct film_pipeline original, candidate;
static uint16_t text[COLOR_ROWS][16];
static const uint16_t *rows[COLOR_ROWS + 1];

void color_start(void) {
    menu_init(&session);
}

unsigned color_list(void *view) {
    for (unsigned n=0; n<COLOR_ROWS; n++) {
        const char *label = menu_label(menu_id(n));
        unsigned j=0;
        for (; j<15 && label[j]; ++j) text[n][j]=(unsigned char)label[j];
        text[n][j]=0;
        rows[n]=text[n];
    }
    rows[COLOR_ROWS]=NULL;
    hp_list(view, rows, 0);
    return 0;
}

/* Return only an HP Color value. A separate state owns film and RAW. */
unsigned color_commit(unsigned row) {
    struct color_selection prior, choice;
    if (menu_color(&session, STILL, &prior)) return HP_FULL;
    unsigned id=menu_id(row);
    if (id >= COLOR_COUNT) return prior.stock;
    session.saved=session.cursor=id;
    if (menu_color(&session, STILL, &choice)) return prior.stock;
    hp_raw_mode((unsigned)choice.film.keep_raw);
    return choice.stock;
}

/* Consume the output of the stock ARM image setup in the emulator. */
enum film_action color_finish(volatile uint16_t *bank) {
    struct color_selection choice;
    if (menu_color(&session, STILL, &choice)) return FILM_INVALID;
    if (choice.stock || choice.film.mode < ILTA) return FILM_ORIGINAL;
    unsigned shared=bank[0xaa/2];
    if (shared>1) return FILM_INVALID;
    for (unsigned c=0;c<3;c++) {
        for (unsigned k=0;k<3;k++)
            original.matrix[c][k]=(int16_t)bank[0x5e/2+3*c+k];
        if (shared && c) continue;
        for (unsigned i=0;i<FILM_NODES;i++)
            original.curve[c][i]=bank[0xac/2+130*c+i];
    }
    enum film_action action=film_capture(&choice.film,choice.stock,shared?1:3,&original,&candidate);
    if (action != FILM_SEPARATE_CURVES) return action;
    for (unsigned c=0;c<3;c++) {
        for (unsigned k=0;k<3;k++)
            bank[0x5e/2+3*c+k]=(uint16_t)candidate.matrix[c][k];
        for (unsigned i=0;i<FILM_NODES;i++)
            bank[0xac/2+130*c+i]=candidate.curve[c][i];
    }
    bank[0xaa/2]=0;
    return action;
}

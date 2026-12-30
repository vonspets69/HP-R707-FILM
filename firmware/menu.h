#ifndef R707_MENU_H
#define R707_MENU_H
#include "film.h"

/* Adapter-owned state. Serialize UI events and the start of each frame. */
struct film_menu { unsigned saved, cursor, open; };
/* Color IDs and film_mode values are separate. Map HP effects before film_select. */
enum { COLOR_BW = 1, COLOR_SEPIA = MODE_COUNT, COLOR_COUNT, COLOR_HELP = COLOR_COUNT, COLOR_ROWS };
enum { R707_COLOR_SELECTOR = 0x56 };
enum stock_color { HP_FULL, HP_BW, HP_SEPIA };
struct color_selection { struct film_plan film; unsigned stock; };
enum menu_event { MENU_ENTER, MENU_UP, MENU_DOWN, MENU_OK, MENU_CANCEL };
enum menu_result { UNHANDLED, REDRAW, ACCEPTED, CANCELLED, SHOW_HELP };
enum frame_use { VIEWFINDER, STILL };
void menu_init(struct film_menu *m);
enum menu_result menu_open_color(struct film_menu *m, unsigned selector, unsigned stock);
enum menu_result menu_key(struct film_menu *m, enum menu_event key);
const char *menu_label(unsigned id);
unsigned menu_id(unsigned row);
int menu_color(const struct film_menu *m, enum frame_use use, struct color_selection *out);
int menu_plan(const struct film_menu *m, enum frame_use use, struct film_plan *out);
#endif

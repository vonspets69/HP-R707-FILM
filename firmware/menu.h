#ifndef R707_MENU_H
#define R707_MENU_H
#include "film.h"

/* Adapter-owned state. Serialize UI events and the start of each frame. */
struct film_menu { unsigned saved, cursor, open; };
enum menu_event { MENU_ENTER, MENU_UP, MENU_DOWN, MENU_OK, MENU_CANCEL };
enum menu_result { UNHANDLED, REDRAW, ACCEPTED, CANCELLED };
enum frame_use { VIEWFINDER, STILL };
void menu_init(struct film_menu *m);
enum menu_result menu_key(struct film_menu *m, enum menu_event key);
const char *menu_label(unsigned id);
int menu_plan(const struct film_menu *m, enum frame_use use, struct film_plan *out);
#endif

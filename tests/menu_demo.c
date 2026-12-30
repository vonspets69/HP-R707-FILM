/* Host-only bridge. The example operates on a 640 x 480 RGB8 preview. */
#include "menu.h"
#include "uyvy.h"
static struct film_menu m;
static uint8_t image[640*480*3];
unsigned char *pixels(void) {return image;}
unsigned selected(void) {return m.saved;}
unsigned cursor(void) {return m.cursor;}
unsigned opened(void) {return m.open;}
unsigned count(void) {return MODE_COUNT;}
unsigned key(unsigned k) {return menu_key(&m,k);}
int apply(unsigned use, unsigned packed) {
    struct film_plan plan;
    if(menu_plan(&m,use,&plan)) return -1;
    if (packed) return film_uyvy(&plan,image,153600,320,240,640,FILM_FULL);
    return film_row(&plan,image,640*480);
}

#include "menu.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    struct film_menu m;
    struct film_plan preview, shot;
    menu_init(&m);
    assert(!m.open && m.saved==NORMAL && !menu_label(MODE_COUNT));
    assert(menu_key(&m,MENU_UP)==UNHANDLED);
    assert(menu_key(&m,MENU_ENTER)==REDRAW);
    assert(menu_key(&m,MENU_UP)==REDRAW && m.cursor==MODE_COUNT-1);
    assert(menu_key(&m,MENU_DOWN)==REDRAW && m.cursor==NORMAL);
    assert(menu_key(&m,MENU_CANCEL)==CANCELLED);
    for(unsigned a=0;a<MODE_COUNT;a++) {
        assert(menu_label(a) && strlen(menu_label(a))<=10);
        for(unsigned b=0;b<MODE_COUNT;b++) {
            menu_init(&m);
            menu_key(&m,MENU_ENTER);
            for(unsigned k=0;k<a;k++) menu_key(&m,MENU_DOWN);
            assert(menu_key(&m,MENU_OK)==ACCEPTED && m.saved==a);
            menu_key(&m,MENU_ENTER);
            while(m.cursor!=b) menu_key(&m,MENU_DOWN);
            assert(!menu_plan(&m,VIEWFINDER,&preview) && preview.mode==b && !preview.keep_raw);
            assert(!menu_plan(&m,STILL,&shot) && shot.mode==a && shot.keep_raw==(a==RAW_JPEG));
            struct film_plan old = shot;
            assert(menu_key(&m,MENU_CANCEL)==CANCELLED && m.saved==a && !m.open);
            assert(!menu_plan(&m,VIEWFINDER,&preview) && preview.mode==a);
            menu_key(&m,MENU_ENTER);
            while(m.cursor!=b) menu_key(&m,MENU_DOWN);
            menu_key(&m,MENU_OK);
            assert(!menu_plan(&m,STILL,&shot) && shot.mode==b);
            uint8_t rgb[3]={90,120,180}, ref[3]={90,120,180};
            struct film_plan expected;
            film_select(&expected,a);
            assert(!film_row(&old,rgb,1) && !film_row(&expected,ref,1));
            assert(!memcmp(rgb,ref,3));
        }
    }
    m.cursor=MODE_COUNT;
    assert(menu_key(&m,MENU_OK)==UNHANDLED);
    assert(menu_plan(NULL,STILL,&shot)==-1 && menu_plan(&m,STILL,NULL)==-1);
    puts("49 menu transitions passed");
}

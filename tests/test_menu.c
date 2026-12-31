#include "menu.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static void check(const struct film_menu *m, enum frame_use use, unsigned id) {
    struct color_selection result;
    assert(!menu_color(m, use, &result));
    assert(result.stock == (id==COLOR_BW ? HP_BW : id==COLOR_SEPIA ? HP_SEPIA : HP_FULL));
    assert((unsigned)result.film.mode == (id==COLOR_BW || id==COLOR_SEPIA ? NORMAL : id));
    assert(result.film.keep_raw == 0);
}

int main(void) {
    const char *names[] = {"Full Color","Black & White","Sepia","Nostalgic Neg.","Eterna Cinema",
                           "Acros","Velvia 100","Classic Chrome","Provia 100F","X-TRA 400",
                           "ASTIA/SOFT", "CLASSIC Neg.", "REALA ACE", "ETERNA BLEACH BYPASS", "PRO Neg. Hi", "PRO Neg. Std"};
    unsigned ids[] = {NORMAL,COLOR_BW,COLOR_SEPIA,ILTA,SATAMA,HOPEA,DIA,KATU,PROVIA,XTRA,
                      ASTIA,CLASSIC_NEG,REALA,BLEACH,PRO_HI,PRO_STD};
    struct film_menu m;
    menu_init(&m);
    assert(!m.open && m.saved==NORMAL && !menu_label(COLOR_ROWS));
    assert(menu_id(COLOR_ROWS)==COLOR_ROWS);
    assert(menu_key(&m,MENU_UP)==UNHANDLED);
    assert(menu_key(&m,MENU_ENTER)==REDRAW);
    assert(menu_key(&m,MENU_UP)==REDRAW && m.cursor==COLOR_HELP);
    assert(menu_key(&m,MENU_OK)==SHOW_HELP && m.open && m.saved==NORMAL);
    check(&m,VIEWFINDER,NORMAL);
    assert(menu_key(&m,MENU_DOWN)==REDRAW && m.cursor==NORMAL);
    assert(menu_key(&m,MENU_CANCEL)==CANCELLED);
    for(unsigned a=0;a<COLOR_COUNT;a++) {
        assert(menu_id(a)==ids[a] && !strcmp(menu_label(ids[a]),names[a]));
        for(unsigned b=0;b<COLOR_COUNT;b++) {
            menu_init(&m);
            menu_key(&m,MENU_ENTER);
            for(unsigned k=0;k<a;k++) menu_key(&m,MENU_DOWN);
            assert(menu_key(&m,MENU_OK)==ACCEPTED && m.saved==ids[a]);
            menu_key(&m,MENU_ENTER);
            for(unsigned k=a;k!=b;k=(k+1)%COLOR_ROWS) menu_key(&m,MENU_DOWN);
            check(&m,VIEWFINDER,ids[b]);
            check(&m,STILL,ids[a]);
            struct film_plan old;
            assert(!menu_plan(&m,STILL,&old));
            assert(menu_key(&m,MENU_CANCEL)==CANCELLED && m.saved==ids[a] && !m.open);
            check(&m,VIEWFINDER,ids[a]);
            menu_key(&m,MENU_ENTER);
            for(unsigned k=a;k!=b;k=k?k-1:COLOR_ROWS-1) menu_key(&m,MENU_UP);
            assert(menu_key(&m,MENU_OK)==ACCEPTED && m.saved==ids[b]);
            check(&m,STILL,ids[b]);
            uint8_t rgb[3]={90,120,180}, ref[3]={90,120,180};
            struct film_plan expected;
            assert(!film_select(&expected,ids[a]!=COLOR_BW && ids[a]!=COLOR_SEPIA ? ids[a] : NORMAL));
            assert(!film_row(&old,rgb,1) && !film_row(&expected,ref,1));
            assert(!memcmp(rgb,ref,3));
        }
    }
    menu_init(&m);
    assert(menu_open_color(&m,0x55,HP_BW)==UNHANDLED && !m.open);
    assert(menu_open_color(&m,0x56,3)==UNHANDLED && !m.open);
    assert(menu_open_color(&m,0x56,HP_SEPIA)==REDRAW && m.cursor==COLOR_SEPIA);
    assert(menu_key(&m,MENU_DOWN)==REDRAW && m.cursor==ILTA);
    check(&m,VIEWFINDER,ILTA);
    check(&m,STILL,COLOR_SEPIA);
    assert(menu_key(&m,MENU_OK)==ACCEPTED);
    assert(menu_open_color(&m,0x56,HP_FULL)==REDRAW && m.cursor==ILTA);
    m.cursor=COLOR_ROWS;
    struct color_selection selection;
    assert(menu_key(&m,MENU_OK)==UNHANDLED);
    assert(menu_color(NULL,STILL,&selection)==-1 && menu_color(&m,STILL,NULL)==-1);
    printf("%d Capture / Color transitions passed\n", COLOR_COUNT * COLOR_COUNT);
    return 0;
}

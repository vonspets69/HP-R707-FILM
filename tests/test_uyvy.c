#include "menu.h"
#include "uyvy.h"
#include <stdio.h>
#include <assert.h>
#include <string.h>

static void check(void) {
    struct film_menu menu;
    struct film_plan plan;
    menu_init(&menu);
    menu_key(&menu,MENU_ENTER);
    for(unsigned i=0;i<COLOR_COUNT && menu.cursor!=HOPEA;i++) menu_key(&menu,MENU_DOWN);
    assert(menu_plan(&menu,VIEWFINDER,&plan)==0 && plan.mode==HOPEA);
    uint8_t frame[]={44,162,142,162,99,88,212,35,114,35};
    uint8_t old[sizeof frame];
    memcpy(old,frame,sizeof frame);
    assert(film_uyvy(&plan,frame,9,2,2,6,FILM_FULL)==-1);
    assert(film_uyvy(&plan,frame,10,3,1,6,FILM_FULL)==-1);
    assert(film_uyvy(&plan,frame,10,2,1,3,FILM_FULL)==-1);
    assert(film_uyvy(&plan,frame,10,2,SIZE_MAX,6,FILM_FULL)==-1);
    assert(film_uyvy(&plan,frame,10,2,1,6,9)==-1);
    assert(!memcmp(frame,old,sizeof frame));
    assert(!film_uyvy(&plan,frame,10,2,2,6,FILM_VIDEO));
    assert(frame[0]==128 && frame[2]==128 && frame[6]==128 && frame[8]==128);
    assert(frame[4]==99 && frame[5]==88);
    menu_key(&menu,MENU_CANCEL);
    assert(!menu_plan(&menu,STILL,&plan) && plan.mode==NORMAL);
}

/* Host-only synthetic still. Compare streaming and full-frame processing. */
static void still(void) {
    enum { W=2592,H=1952,PITCH=W*2+16 };
    static uint8_t frame[PITCH*H],row[PITCH];
    struct film_plan p;
    assert(!film_select(&p,KATU));
    for(size_t i=0;i<sizeof frame;++i) frame[i]=(uint8_t)(i*11u+(i>>12));
    assert(!film_uyvy(&p,frame,sizeof frame,W,H,PITCH,FILM_FULL));
    for(size_t y=0;y<H;++y) {
        for(size_t x=0;x<PITCH;++x) {
            size_t i=y*PITCH+x;
            row[x]=(uint8_t)(i*11u+(i>>12));
        }
        assert(!film_uyvy(&p,row,sizeof row,W,1,PITCH,FILM_FULL));
        assert(!memcmp(frame+y*PITCH,row,PITCH));
    }
}

/* Process one packed 320x240 fixture into a stream of seven results. */
int main(int argc,char **argv) {
    check();
    if(argc==1) {still(); puts("2592x1952 frame and row paths match"); return 0;}
    if(argc!=4) return 2;
    FILE *src=fopen(argv[1],"rb");
    static uint8_t input[320*240*2],out[sizeof input];
    if(!src || fread(input,1,sizeof input,src)!=sizeof input || fgetc(src)!=EOF) return 3;
    fclose(src);
    FILE *dst=fopen(argv[2],"wb");
    if(!dst) return 4;
    for(unsigned m=0;m<MODE_COUNT;m++) {
        struct film_plan plan;
        if(film_select(&plan,m)) return 5;
        memcpy(out,input,sizeof input);
        if(film_uyvy(&plan,out,sizeof out,320,240,640,
                     argv[3][0]=='1'?FILM_VIDEO:FILM_FULL)) return 6;
        if(m<ILTA) assert(!memcmp(input,out,sizeof input));
        if(fwrite(out,1,sizeof out,dst)!=sizeof out) return 7;
    }
    return fclose(dst)!=0;
}

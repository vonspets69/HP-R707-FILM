/* HP PhotoSmart R707 FILM 9. Native green tab, one vector per window.
 * Recipe byte layout follows demo/v8.S. Never use Share destination arrays. */
#include "v9_roll.h"
typedef unsigned U;
typedef unsigned short H;
typedef unsigned char B;
typedef struct Row { B dim,rest[27]; H *label; B tail[20]; } Row;
typedef struct Tab { Row **rows; U id,icons[5],title,n,pad,palette,flags,last; } Tab;
_Static_assert(sizeof(Tab)==52 && sizeof(Row)==52,"HP widget layout");
extern void *hp_alloc(U);
extern Row *hp_row(void*, U,U,U,U,U,H*,U,U,U,U);
extern void hp_draw_menu(void *);
extern void hp_send(U,U);
extern void hp_hint(void*,void*);
#define CURRENT ((volatile U *)0x0809cd28)
#define FILMS ((const H *const *)0x0809ccb4)
#define W(x) ((const H*)u##x)
enum { FILM, LENGTH, STRENGTH, WB, GRAIN, VIGNETTE, DATE, LIVE, BRACKET,
       SAVE1, GET1, SAVE2, GET2, REWIND, MODE, EXIT, COUNT };
static const H *const titles[]={
    W("Film    "), W("Shots    "), W("Strength    "), W("WB Shift    "),
    W("Grain    "), W("Vignette    "), W("Stamp    "), W("Live Preview    "), W("Bracket    "),
    W("Save C1"), W("Recall C1"), W("Save C2"), W("Recall C2"), W("Reset count..."), W("Mode    "), W("EXIT")
};
static const H *const values[]={
    W("Off"),W("On"),W("12"),W("24"),W("100%"),W("75%"),W("50%"),
    W("Zero"),W("Warm"),W("Cool"),W("Fine"),W("Bold"),W("1"),W("2"),W("HP"),W("Orange")
};
const H analog_title[]=u"FUJIFILM Analog Mode";
static U draft, digital;
U v9_glyphs[21];
static B confirm, failed;
static U norm(U r){
    U id=r&255;
    if(id<3 || id>15) r=(r&~255u)|6;
    if(((r>>8)&255)>2 || ((r>>16)&255)>2 || (r>>24&3)>2 || (r>>26&3)>2) return 6;
    return r;
}
static U cycle(U r,U shift,int d){
    U v=(r>>shift)&3;
    v=d>0?(v==2?0:v+1):(v?v-1:2);
    return (r&~(3u<<shift))|(v<<shift);
}
static H *append(H *p,const H *s) {
    while(*s) *p++=*s++;
    *p=0;
    return p;
}
void analog_refresh(Tab *t){
    if(!t->rows) return;
    unsigned busy=roll.frames!=0;
    U r=norm(busy?roll.recipe:draft);
    U g=r>>24&3,v=r>>26&3;
    U val[]={0,0,4+(r>>8&3),7+(r>>16&3),
             g?9+g:0,v?11+v:0,14+(r>>28&1),!(r>>30&1),r>>29&1};
    for(U i=0;i<t->n;++i){
        Row *row=t->rows[i];
        row->dim=i==LENGTH || (busy && i<REWIND) || (!busy && i==REWIND)
            || (roll.status==ROLL_SAVING && i!=EXIT);
        const H *s=titles[i];
        if(i==REWIND && confirm) s=W("Reset and exit?");
        H *p=append(row->label,s);
        if(i==MODE){
            const H *value=failed?
                (roll_error==1?W("SD open"):roll_error==2?W("SD write"):
                 roll_error==3?W("SD close"):roll_error==4?W("SD verify"):
                 roll_error==5?W("SD pair"):roll_error==6?W("SD seek"):W("SD error")):roll.status==ROLL_CHECK?W("Check roll"):
                roll.status==ROLL_SAVING?W("Saving"):roll.active?
                (roll.status==ROLL_END?W("End of roll"):W("On")):W("Off");
            append(p,value);
         } else if (i==LENGTH){
            U n=roll.shots;
            H buf[10]; U k=0;
            do {buf[k++]='0'+n-10*(U)(((unsigned long long)n*0xcccccccd)>>35);n=(U)(((unsigned long long)n*0xcccccccd)>>35);} while(n);
            while(k) *p++=buf[--k];
            *p=0;
        } else if (i==FILM) {
            if ((r&255)==13) p=row->label;
            append(p,FILMS[r&255]);
        } else if(i<LIVE+2) append(p,values[val[i]]);
    }
}
void analog_build(Tab *t){
    /* HP deletes the rows and frees this one vector including the trailing labels. */
    for (U j=0;j<5;j++) t->icons[j]=v9_glyphs[j];
    t->title=0x41;
    t->palette=0xa7; t->flags=1; t->last=0; t->n=0;
    Row **rows=hp_alloc(COUNT*(4+64));
    t->rows=rows;
    if(!rows) return;
    H *p=(H*)(rows+COUNT);
    for(U i=0;i<COUNT;i++,p+=32){
        U g=v9_glyphs[5+i];
        Row *row=hp_row(0,g,g,g,g,0,p,0,0,0,0);
        if(!row) break;
        rows[i]=row;
        t->n=i+1;
    }
    confirm=failed=0;
    if(!draft) draft=norm(CURRENT[0]);
    analog_refresh(t);
}
static void setfilm(U r) { draft=norm(r); }
static void adj(U i,int d){
    U r=draft;
    switch(i){
      case FILM:{
          U f=r&255;
          f=d>0?(f==15?3:f+1):(f<=3?15:f-1);
          r=(r&~255u)|f;
          break;
      }
      case LENGTH: return;
      case STRENGTH:r=cycle(r,8,d);break;
      case WB:r=cycle(r,16,d);break;
      case GRAIN:r=cycle(r,24,d);break;
      case VIGNETTE:r=cycle(r,26,d);break;
      case DATE:r^=1u<<28;break;
      case LIVE:r^=1u<<30;break;
      case BRACKET:r^=1u<<29;break;
      case SAVE1:case SAVE2:CURRENT[i==SAVE1?1:2]=r;return;
      case GET1:case GET2:r=CURRENT[i==GET1?1:2];break;
      default:return;
    }
    setfilm(r);
}
void analog_action(U *w,int d){
    int i=(int)w[0x100/4];
    Tab *t=(Tab*)w[0x110/4];
    if(i<0 || i==EXIT || !t || (U)i>=t->n){
        if (roll.active) analog_feedback();
        confirm=0; hp_send(0,0x3b); return;
    }
    if(t->rows[i]->dim) return;
    if(i!=REWIND) confirm=0;
    if(d && (i==MODE || i>=SAVE1)) return;
    failed=roll_error=0;
    if(i==MODE){
        if(!roll_open()) failed=1;
        else if(roll.active) {
            if(!(roll.shots || roll.status!=ROLL_READY ? roll_mode(0) : roll_rewind())) failed=1;
            else CURRENT[0]=digital;
        } else {
            digital=CURRENT[0];
            U r=(draft&0x1fffffffu)|(1u<<30);
            if(roll.status==ROLL_EMPTY ? !roll_load(r,1) : !roll_mode(1)) failed=1;
            else CURRENT[0]=roll.recipe;
        }
        roll_menu_trace();
    } else if (i==REWIND){
        if(confirm){
            confirm=0;
            if(!roll_rewind()) failed=1;
            else CURRENT[0]=digital;
            roll_menu_trace();
        } else confirm=1;
    } else adj(i,d?d:1);
    analog_refresh(t);
    hp_draw_menu(w);
}

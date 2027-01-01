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
enum { FILM, SD, STRENGTH, WB, GRAIN, VIGNETTE, LIVE, BRACKET,
       SAVE1, GET1, SAVE2, GET2, LENGTH, HI, SH, COLOR, RED, BLUE, CHROME, HALO, BORDER, LEAK, CLARITY, GUIDE, HIST, GATE, RECOVER, ISO, MODE, EXIT, COUNT };
static const char *const titles[]={
    "Film    ", "Recipe    ", "Strength    ", "WB Shift    ",
    "Grain    ", "Vignette    ", "Live Preview    ", "Bracket    ",
    "Save C1", "Recall C1", "Save C2", "Recall C2", "Fast Save    ", "Highlight    ", "Shadow    ", "Color    ", "Red    ", "Blue    ", "Chrome    ", "Halation    ", "Border    ", "Light Leak    ","Clarity    ","Grid    ","Last Hist    ","AF    ","AF Recovery    ","Auto ISO+    ","Mode    ", "EXIT"
};
static const H *const values[]={
    W("Off"),W("On"),W("12"),W("24"),W("100%"),W("75%"),W("50%"),
    W("Zero"),W("Warm"),W("Cool"),W("Fine"),W("Bold"),W("1"),W("2")
};
const H analog_title[]=u"FUJIFILM Analog Mode";
static U draft, digital;
U v9_glyphs[6];
extern B nav[64];
#define slot nav[6]
Film film;
B opt[8]={0,1,2,1,0,1,0,0};
static const H *const af[]={W("HP"),W("Gate"),W("Fast"),W("Fine"),W("Night")};
U quick_request;
static B quick_rows[]={FILM,SD,STRENGTH,WB,GRAIN,COLOR,EXIT};
extern void read_favorites(B *);
static B queued, failed;
static U norm(U r){
    U id=r&255;
    if(id<3 || id>15) r=(r&~255u)|6;
    if(((r>>8)&255)>2 || ((r>>16)&255)>2 || (r>>24&3)>2 || (r>>26&3)>2) return 6;
    return r & ~0xff00u;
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
extern Film *menu_film(void);
extern void stage_recipe(int);
__attribute__((section(".reviewmenu"),noinline))
static void filter_row(H *p){
    static const H names[4][20] __attribute__((section(".reviewnames")))={
        u"ACROS    Standard",u"ACROS    Yellow",u"ACROS    Red",u"ACROS    Green"};
    append(p,names[nav[11]&3]);
}
/* Only Acros moves Color to position 1. Other rows retain logical IDs. */
__attribute__((section(".reviewmenu"),noinline))
static U row_id(U j,U r){
    if((r&255)!=5 || !j || j>COLOR)return j;
    return j==1?COLOR:j-1;
}
__attribute__((section(".reviewmenu"),noinline))
void analog_refresh(Tab *t){
    if(!t->rows) return;
    unsigned busy=roll.active;
    U r=norm(busy?roll.recipe:draft);
    U g=r>>24&3,v=r>>26&3;
    U val[]={0,0,4+(r>>8&3),7+(r>>16&3),
             g?9+g:0,v?11+v:0,!(r>>30&1),r>>29&1};
    for(U j=0;j<t->n;++j){
        U i=t->n==7?quick_rows[j]:row_id(j,r);
        Row *row=t->rows[j];
        row->dim=(!opt[4] && i>=CHROME && i<=CLARITY) /* analog_action guards edits during save */;
        if(i==COLOR && (r&255)==5){filter_row(row->label);continue;}
        const char *s=titles[i];
        H *p=row->label;
        while(*s)*p++=*s++;
        *p=0;
        if(i==STRENGTH){
            unsigned n=nav[8]?nav[8]-1:5;
            if(n==10){*p++='1';n=0;*p++='0';}
            if(n)*p++='0'+n;
            *p++='0';*p++='%';*p=0;
        }else if(i==GUIDE)append(p,values[!!opt[0]]);
        else if(i==GATE)append(p,af[opt[2]]);
        else if(i>GUIDE && i<MODE)append(p,values[opt[i==ISO?5:i-GUIDE]]);
        else if(i==SD){Film *f=menu_film();append(p,f->name[0]?f->name:W("Off"));}
        else if(i>=HI && i<=CLARITY){
            int n=i>=BORDER?(film.fx[7]>>(i-BORDER))&1:film.fx[i-HI];
            if(i>=CHROME) append(p,n?W("On"):W("Off"));
            else { *p++=n<0?'-':'+'; *p++='0'+(n<0?-n:n); *p=0; }
        }else if(i==MODE){
            append(p,failed?W("SD error"):(roll.active^queued)?W("On"):W("Off"));
         } else if (i==LENGTH){
            append(p,values[!opt[4]]);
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
    U count=quick_request && roll.active?7:COUNT;
    quick_request=0;
    if(count==7 && roll.status!=ROLL_SAVING) read_favorites(quick_rows);
    Row **rows=hp_alloc(count*(4+64));
    t->rows=rows;
    if(!rows) return;
    H *p=(H*)(rows+count);
    for(U j=0;j<count;j++,p+=32){

        U g=v9_glyphs[5];
        Row *row=hp_row(0,g,g,g,g,0,p,0,0,0,0);
        if(!row) break;
        rows[j]=row;
        t->n=j+1;
    }
    failed=0;
    if(roll.active) draft=roll.recipe;
    else if(!draft) draft=norm(roll.frames?roll.recipe:0x10000005u);
    analog_refresh(t);
}
static void setfilm(U r) { draft=norm(r); }
static void adj(U i,int d){
    U r=draft;
    if(i==COLOR && (r&255)==5){nav[11]=(nav[11]+d)&3;return;}
    if(i==STRENGTH){
        int n=(nav[8]?nav[8]:6)+d;
        nav[8]=n<1?11:n>11?1:n;
        return;
    }
    if(i>=GUIDE && i<MODE){
        B *s=&opt[i==ISO?5:i-GUIDE];
        int n=*s+d;
        *s=(i==GATE)?(n<0?4:n>4?0:n):!*s;
        return;
    }
    if(i==SD){
        extern void apply_sd(int);
        apply_sd(d);
        return;
    }
    if(i>=HI && i<=CLARITY){
        if(i>=BORDER){film.fx[7]^=1<<(i-BORDER);return;}
        signed char *v=&film.fx[i-HI];int n=*v+d;
        *v=i>=CHROME?!*v:n>4?-4:n< -4?4:n;
        return;
    }
    switch(i){
      case FILM:{
          U f=r&255;
          /* Display order only. Keep the saved film byte and LUT indices. */
          static const B next[]={4,7,6,3,8,9,10,11,12,13,14,15,5};
          static const B prev[]={6,3,15,5,4,7,8,9,10,11,12,13,14};
          f=(d>0?next:prev)[f-3];
          r=(r&~255u)|f;
          break;
      }
      case LENGTH: opt[4]^=1;return;

      case WB:r=cycle(r,16,d);break;
      case GRAIN:r=cycle(r,24,d);break;
      case VIGNETTE:r=cycle(r,26,d);break;

      case LIVE:r^=1u<<30;break;
      case BRACKET:r^=1u<<29;break;
      case SAVE1:case SAVE2:CURRENT[i==SAVE1?1:2]=r;return;
      case GET1:case GET2:film.name[0]=slot=0;r=CURRENT[i==GET1?1:2];break;
      default:return;
    }
    setfilm(r);
}
void dial132(void){
    draft=roll.recipe;
    adj(FILM,1);
    if(film.name[0] && (draft&255)==5)draft&=~0xffff00u;
    CURRENT[0]=roll.recipe=draft;
}
extern int resume_recipe(U);
void toggle_mode(void){
    failed=roll_error=0;
    if(roll.status==ROLL_SAVING){queued^=1;return;}
    queued=0;
    if(!roll_open()){failed=1;return;}
    if(roll.active){
        draft=roll.recipe;
        if(!roll_mode(0)) failed=1;
        else {extern void unlock141(void);unlock141();CURRENT[0]=digital;}
    }else{
        digital=CURRENT[0];
        if(!draft) draft=norm(roll.frames?roll.recipe:0x10000005u);
        U r=draft;
        if(!(roll.frames?resume_recipe(r):roll_load(r,1))) failed=1;
    }
}
__attribute__((section(".nav"))) void finish_toggle(void){if(queued) toggle_mode();}
extern U hp_next_mode(U*),hp_prev_mode(U*);
static U step(U *head,U reverse){
    U id=*(U*)head[5];
    if(roll.active || roll.status==ROLL_SAVING) return id;
    if(id==reverse){
        if(reverse) hp_prev_mode(head);
        toggle_mode();
        return 0;
    }
    return reverse?hp_prev_mode(head):hp_next_mode(head);
}
U mode_right(U *head){return step(head,0);}
U mode_left(U *head){return step(head,1);}
__attribute__((section(".reviewmenu"))) void analog_action(U *w,int d){
    int i=(int)w[0x100/4];
    Tab *t=(Tab*)w[0x110/4];
    int row=i;
    if(t && t->n==7 && (U)i<7)i=quick_rows[i];
    if(i<0 || i==EXIT || !t || (U)row>=t->n){
        if (roll.active && roll.status==ROLL_READY && resume_recipe(roll.recipe)) analog_feedback();
        hp_send(0,0x3b); return;
    }
    if(t->rows[row]->dim) return;
    if(t->n==COUNT)i=row_id(row,roll.active?roll.recipe:draft);
    extern void nav_save(U*);nav_save(w);
    if(d && ((i>=SAVE1 && i<LENGTH)||i>=MODE)) return;
    if(i==MODE) {
        toggle_mode();

    } else if(i==SD && roll.status==ROLL_SAVING){stage_recipe(d?d:1);
    } else if(roll.status!=ROLL_SAVING){
        if(roll.active) draft=roll.recipe;
        adj(i,d?d:1);
        if(film.name[0] && (draft&255)==5)draft&=~0xffff00u;
        if(roll.active) {
            roll.recipe=draft;
            CURRENT[0]=draft;
        }
    }
    analog_refresh(t);
    hp_draw_menu(w);
}

extern int hp_fit(B*,short*,U*);
int recover_fit(B *o,short *pos,U *score){
    if(roll.active && opt[2]==3)return 0;
    if(!roll.active||!opt[3])return hp_fit(o,pos,score);
    short p=*pos;U s=*score;
    if(!hp_fit(o,&p,&s))return 0;
    if(!s||p<*(short*)(o+0x6a)||p>*(short*)(o+0x6c)){
        o[0x1e]=0;
        return 0;
    }
    *pos=p;*score=s;return 1;
}
volatile U tick[8];
H bins[32] __attribute__((section(".navdata")));
void sample_y(B *p,U w,U h){
    if(!roll.active||!opt[1]||!p)return;
    U main=w==2592 && h==1952;
    if(!main&&(w!=320||h!=240||(U)p>0xfffda7ff))return;
    for(U i=0;i<32;i++)((volatile H*)bins)[i]=0;
    for(U i=!main;i<(main?2592*1952:153600);i+=main?263:8)bins[p[i]>>3]++;
}
extern void hp_status(void*),hp_begin(void*,void*),hp_finish(void*);
extern void hp_horizontal(void*,int,int,int,int,int),hp_vertical(void*,int,int,int,int,int);
volatile U af122=100;
extern volatile U eye146,last146,right147;
extern volatile B eye_stats147[3];
__attribute__((section(".speed"))) void af_key122(U code){
    extern volatile U af122;
    if(code==0x10000020||code==0x20000001)af122=100;
    /* Live View can resume before the previous JPEG closes. Only clear a
       shutter-hidden state, never a new AF lock, on asynchronous completion. */
    if(af122==102 && (code==0x20000002 || code==0x40002040 ||
       code==0x4000c000 || code==0x4000b000 || code==0x4000d000))af122=100;
    if(code==0x28000001 || code==0x28000002 || code==0x10000020)
        eye146=last146=right147=0;
    if(code==0x28000001)af122=101;
    if(code==0x28000002)af122=102;
}

extern U focus_locked;
__attribute__((section(".reviewmenu"),noinline))
void lock_icon(void *dev){
    if(!roll.active || !focus_locked)return;
    hp_horizontal(dev,169,189,111,16,19);
    hp_horizontal(dev,175,183,105,16,7);
    hp_horizontal(dev,176,182,105,140,2);
    hp_vertical(dev,106,113,175,140,2);
    hp_vertical(dev,106,113,183,140,2);
    hp_horizontal(dev,172,186,113,140,12);
    hp_horizontal(dev,177,181,116,16,4);
    hp_vertical(dev,119,122,179,16,2);
}
__attribute__((section(".reviewmenu"),noinline))
void eye_box145(void *dev,B *win,U x,U y){
    /* Null window means the status painter already owns the drawing context. */
    if(!dev || x>296 || y>216)return;
    int cx=((x+12)*358+160)/320,cy=y+12;
    if(win)hp_begin(dev,win);
    for(int k=0;k<4;k++){
        int dx=k&1?1:-1,dy=k&2?1:-1;
        int a=cx+dx*10,b=cy+dy*10;
        hp_horizontal(dev,a-(dx>0?6:1),a+(dx>0?1:6),b-1,16,3);
        hp_vertical(dev,b-(dy>0?6:1),b+(dy>0?1:6),a-1,16,3);
        hp_horizontal(dev,a-(dx>0?5:0),a+(dx>0?0:5),b,140,1);
        hp_vertical(dev,b-(dy>0?5:0),b+(dy>0?0:5),a,140,1);
    }
    if(win)hp_finish(dev);
}
__attribute__((section(".reviewmenu"),noinline))
void frame122(void *dev){
    U a=af122;
    if(a==102)return;
    int lock=a==0, size=a==101?19:23;
    int col=lock?36:(a==100||a==101?140:20);
    for(int pass=0;pass<2;pass++){
        int n=pass?1:3, off=pass?0:1, c=pass?col:16;
        for(int i=0;i<4;i++){
            int x=179+((i&1)?size:-size);
            int y=120+((i&2)?size:-size);
            int len=lock?size:8;
            hp_horizontal(dev,x-((i&1)?len:0)-off,x+((i&1)?0:len)+off,y-off,c,n);
            hp_vertical(dev,y-((i&2)?len:0)-off,y+((i&2)?0:len)+off,x-off,c,n);
        }
    }
    if(focus_locked){lock_icon(dev);return;}
    if(lock){hp_horizontal(dev,176,182,120,36,1);hp_vertical(dev,117,123,179,36,1);}
}
__attribute__((section(".speed"))) void live_paint(B *w){
    hp_status(w);
    void *dev=*(void**)0x8365b58;
    short *r=*(short**)(w+0x38);
    if(((U*)w)[3]||((U*)w)[4]!=(357u|(239u<<16)))return;
    if(!dev||!r)return;
    extern volatile U goal147;
    U state=af122;
    U box=state==101?goal147:state==100?eye146:0;
    if(!roll.active || focus_locked)box=0;
    if(r[0]>0||r[1]>0||r[2]<357||r[3]<239){
        /* Draw only when the clip includes the complete outline. */
        if(busy129()){
            if(r[0]<=127 && r[1]<=54 && r[2]>=230 && r[3]>=185){
                hp_begin(dev,w);glass129(dev);hp_finish(dev);
            }
            return;
        }
        if(box){
            int x=(((box&65535)+12)*358+160)/320,y=(box>>16)+12;
            if(r[0]<=x-11 && r[1]<=y-11 && r[2]>=x+11 && r[3]>=y+11){
                eye_box145(dev,w,box&65535,box>>16);
                if(eye_stats147[2]<255)eye_stats147[2]++;
            }
            return;
        }
        if(r[0]<=155 && r[1]<=96 && r[2]>=203 && r[3]>=144){
            hp_begin(dev,w);frame122(dev);hp_finish(dev);
        }
        return;
    }
    hp_begin(dev,w);
    if(roll.active){
    if(opt[0]){
        /* Rule of thirds on the 358 x 240 viewport. */
        hp_vertical(dev,0,239,119,140,1);
        hp_vertical(dev,0,239,238,140,1);
        hp_horizontal(dev,0,357,80,140,1);
        hp_horizontal(dev,0,357,159,140,1);
    }
    plot_hist(dev);
    }
    if(busy129())glass129(dev);
    else if(box){
        eye_box145(dev,0,box&65535,box>>16);
        if(eye_stats147[2]<255)eye_stats147[2]++;
    }
    else frame122(dev);
    hp_finish(dev);
}
void plot_hist(void *dev){
    if(!opt[1])return;
    hp_horizontal(dev,8,141,219,16,34);
    hp_horizontal(dev,10,139,235,140,1);
    for(U i=0;i<32;i++){
        int h=bins[i]>>5;
        if(h)hp_vertical(dev,h>29?205:234-h,234,12+4*i,140,3);
    }
}

#define NAV __attribute__((section(".nav")))
/* Index 0 is the last tab + 1. Next five bytes are rows + 1.
 * Quick and full Analog are independent. Offsets 7..63 index HP lists.
 * No file I/O in key handlers. */
B nav[64] __attribute__((section(".navdata")));
NAV void transfer_nav(B *p,U write){
    for(U i=0;i<64;i++){
        if(write)p[i]=nav[i];else nav[i]=p[i];
    }
}
NAV void nav_save(U *w){
    U tab=w[63], row=w[64];
    if(tab>=4)return;
    Tab *t=(Tab*)w[66+tab];
    if(!t||!t->rows||row>=t->n||row>=254)return;
    if(tab==2 && row+1==t->n)row=0; /* EXIT -> header -> first row */
    U quick=tab==2 && t->n==7;
    /* Preserve legacy row IDs in the journal. */
    if(tab==2 && !quick && row>=LIVE)row++;
    nav[0]=tab+1;
    nav[quick?5:1+tab]=row+1;
    if(tab==2)opt[6+quick]=row;
}
NAV int nav_row(Tab *t,U tab){
    if(tab>=4||!t||!t->rows||!t->n||t->n>254)return -1;
    U quick=tab==2 && t->n==7;
    U row=nav[quick?5:1+tab]-1u;
    if(tab==2 && row>=t->n)row=opt[6+quick];
    if(tab==2 && !quick && row>LIVE)row--;
    if(row>=t->n || (tab==2 && row+1==t->n))return -1;
    Row *entry=t->rows[row];
    if(!entry||entry->dim||entry->rest[0])return -1;
    return row;
}
/* Only known option lists. Never carry focus into confirmation dialogs. */
static inline U list_index(H *w){
    U id=w[16];
    if((id>=0x67&&id<=0x6a)||(id>=0x6d&&id<=0x6f)||(id>=0x72&&id<=0x78)
       ||id==0x40||id==0x43||id==0x45||id==0x47||id==0x4b)return id-0x40+7;
    return 0;
}
NAV void nav_choice(H*w,U row){
    U ix=list_index(w);
    if(ix&&row<16&&row<=w[63])nav[ix]=row+1;
}
NAV void nav_list(H*w,U *labels){
    U ix=list_index(w);
    if(!ix||!labels||!nav[ix]||nav[ix]>16)return;
    for(U j=0;j<nav[ix];j++)if(!labels[j])return;
    w[62]=nav[ix]-1;
}

/* Keep the legacy base-ID byte for FILMS.BIN compatibility.
 * nav[6] selects the recipe. nav[8] is independent from film strength. */
__attribute__((section(".extra"))) void apply_sd(int direction){
    U previous=slot&15;
    U next=(previous+(direction>0?1:8))%9;
    if(next && load_card(next-1)){
        slot=next;
    }else{
        slot=0;

        for(U k=0;k<sizeof film;k++)((volatile B*)&film)[k]=0;
    }
}

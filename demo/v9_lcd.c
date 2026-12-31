/* Screen operations stay on the HP UI thread. Use the HP status window, its
 * paint callback, queue and timeout. No MMIO or framebuffer assumptions. */
#include "v9_roll.h"
typedef unsigned U;
typedef unsigned char B;
typedef unsigned short H;
typedef struct {short x,y,r,b;} Rect;
extern void hp_status(void *);
extern void hp_invalidate(void *,Rect *);
extern void hp_begin(void *,void *);
extern void hp_finish(void *);
extern void hp_horizontal(void*,int,int,int,int,int);
extern void hp_vertical(void*,int,int,int,int,int);
extern void hp_label(void *,Rect*,const H*,int);
extern void hp_style(void*,U);
extern void hp_bg(void*,U,U);
extern void hp_text(void*);
extern void hp_drop_label(void*,U);
extern int hp_post(B*,const U*,U);
extern int hp_timer(U*,const U*,U);
#define OFF 0x10000010u
#define LIVE 0x10000020u
#define PLAY 0x10000050u
#define STATUS 0x100000bfu
#define TIMEOUT 0x40002001u
#define MAGIC 0x4639524cu
#define SLOT(x) (*(B**)(x))
#define ROOT SLOT(0x834d274)
static U epoch,show,pending,display_off,share,blink;
U exposure,painted;
extern U hp_time(void);
extern U hp_ticks(U);
int review_timer(U *table,const U *e,U duration){
    if(roll.active){
        if((*(volatile U*)0x834aa88 & 0xf0)==0x10)
            duration=duration==1000?10:40;
        else if(duration==4000) duration=10;
    }
    return hp_timer(table,e,duration);
}
static void publish(void){
    if (!pending || !display_off || !roll.active || !ROOT) return;

    U event[]={STATUS,OFF,0,MAGIC};
    pending=0;
    hp_post(ROOT+0x144,event,25);
}
void analog_feedback(void){pending=1;publish();}
void analog_dark(void){display_off=1;publish();}
void analog_ui_event(U *e){
    U code=e[0];
    if(code==STATUS && e[3]==MAGIC){
        if(!roll.active || !display_off) {e[0]=0;return;}
        show=++epoch;
        display_off=0;
        if(roll.status!=ROLL_SAVING) roll_trace("SHOW",show,roll.used+1);
        return;
    }
    if(code==TIMEOUT && e[3]==MAGIC && (!show || show!=e[1])){e[0]=0;return;}
    if(!roll.active){show=pending=display_off=share=0;return;}
    /* The early image can arrive while StillS2 is waiting for DONE.
     * Its timeout would synthesize DONE. Advance only after HP enters
     * InstantReview with a validated early image. */
    if(code==0x1000004f && e[3] && ROOT){
        U *table=*(U**)(ROOT+0x218);
        U held=(*(volatile U*)0x834aa88 & 0xf0)==0x10;
        U timer[]={held?0x40004040u:0x40003040u,0,0,0};
        if(table) hp_timer(table,timer,10);
    }
    if(code==0x40002040 && roll.status==ROLL_SAVING && !exposure){
        exposure=hp_time();
        blink=0;
        analog_feedback();
    }
    if(code==TIMEOUT && e[3]==MAGIC && e[2]){
        blink^=1;
        pending=1;
    }
    /* A short Share tap from the dark shooting screen checks the roll.
     * Replay the original press/release pair for a hold. */
    if(code==0x28000006 && display_off){
        share=hp_time()|1;
        e[0]=0;
    }
    if(code==0x20000006 && share){
        U held=hp_time()-(share&~1u);
        share=0;
        if(!display_off || held<hp_ticks(600)){
            e[0]=0;
            if(display_off) analog_feedback();
        }else{
            hp_post(ROOT+0x144,e,25);
            e[0]=0x28000006;
        }
    }
    /* Keep warnings, storage, shutdown and AF on the original paths. */
    if((code&0xff000000)==0x10000000){
        show=display_off=0;
        if(code==LIVE || code==PLAY) {
            if(code==PLAY) pending=0;
            e[0]=OFF;e[1]=e[2]=e[3]=0;
        }
        if(code==0x10000060 || code==0x100000f2 || code==0x100000f3) pending=0;
    }
    if(code==0x28000001 || code==0x28000002) display_off=pending=0;
    /* HP STATUS replays S1 but ignores a direct S2. Route a full press
     * through the same S1 exit, preserving its S2 in the HP queue. */
    if(code==0x28000002 && show && roll.status==ROLL_READY && ROOT){
        show=0;
        hp_post(ROOT+0x144,e,25);
        e[0]=0x28000001;
    }
}
void analog_timed(void){
    if(!show || !roll.active || !ROOT) return;
    U saving=roll.status==ROLL_SAVING;
    U event[]={TIMEOUT,show,saving,MAGIC};
    U *timers=*(U**)(ROOT+0x218);
    if(timers && hp_timer(timers,event,saving?400:2000)) return;
    event[2]=0;
    hp_post(ROOT+0x144,event,25);
}
/* Actual numeric segments match the approved 120 px high layout. */
static const B masks[]={63,6,91,79,102,109,125,7,127,111};
static void digit(void *dev,int x,U n){
    U bits=masks[n];
    int y=79;
    for(int i=0;i<10;i++){
        int m=i<5?i:9-i;
        if(bits&1) hp_horizontal(dev,x+4+i,x+47-i,y+i,140,1);
        if(bits&64)hp_horizontal(dev,x+12-m,x+39+m,y+55+i,140,1);
        if(bits&8) hp_horizontal(dev,x+13-i,x+38+i,y+110+i,140,1);
        int a=y+(bits&1?3+i:0),b=y+(bits&64?57-i/2:58);
        if(bits&32)hp_vertical(dev,a,b,x+i,140,1);
        if(bits&2)hp_vertical(dev,a,b,x+51-i,140,1);
        a=y+(bits&64?62+i/2:61);b=y+(bits&8?116-i:119);
        if(bits&16)hp_vertical(dev,a,b,x+i,140,1);
        if(bits&4)hp_vertical(dev,a,b,x+51-i,140,1);
    }
}
static void pair(void *dev,int x,U n){
    U tens=n>=20?2:n>=10?1:0, units=n-10*tens;
    x+=21*((units==1)-(tens==1));
    digit(dev,x,tens);
    digit(dev,x+(units==1?20:62),units);
}
static void label(B *w,const H *s,short y){
    U child[21];
    Rect r={0,y,357,y+25};
    for(U i=0;i<21;i++)child[i]=0;
    hp_label(child,&r,s,0);
    hp_style(child,0x2081);
    hp_bg(child,0,16);
    child[10]=(U)w;
    ((H*)child)[17]=1;
    hp_text(child);
    child[10]=0;
    hp_drop_label(child,0);
}
void analog_paint(B *w){
    void *dev=SLOT(0x8365b58);
    Rect *r=(Rect*)(w+12);
    if(!show || !roll.active || !dev || r->x!=0 || r->y!=0 || r->r!=357 || r->b!=239){
        hp_status(w); return;
    }
    /* Reject partial or occluded windows rather than painting over a modal. */
    Rect *v=*(Rect**)(w+0x38);
    if(!v || v->x>0 || v->y>0 || v->r<357 || v->b<239) return;
    hp_invalidate(dev,r);
    hp_begin(dev,w);
    hp_horizontal(dev,0,357,0,16,240);
    U n=roll.used+1, total=roll.frames, id=roll.recipe&255;
    if(id>=3 && id<=15) label(w,((const H**)0x809ccb4)[id],26);
    if(roll.status==ROLL_END) label(w,(const H*)u"END OF ROLL",112);
    else if(roll.status==ROLL_CHECK) label(w,(const H*)u"CHECK ROLL",112);
    else if((total==12 || total==24) && n<=total){
        pair(dev,41,n);
        pair(dev,203,total);
        int x=189,run=0;
        for(int i=0;i<104;i++){
            hp_horizontal(dev,x,x+7,87+i,140,1);
            run+=28;
            if(run>=103){x--;run-=103;}
        }
    }
    if(roll.status==ROLL_SAVING && !blink){
        hp_horizontal(dev,173,184,215,140,8);
        hp_horizontal(dev,175,182,213,140,12);
    }
    hp_finish(dev);
    if(roll.status==ROLL_SAVING && !painted) painted=hp_time();
}

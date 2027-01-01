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
extern U quick_request;
extern B nav[64];
/* Byte 9 is outside cursor slots 0..8,10,12,14,18,46..63. */
#define AUTO_REVIEW (nav[9]==1)
#define REVIEW __attribute__((section(".review"),noinline))
static U review_down, notice;
static const H on_text[] __attribute__((section(".reviewstr")))=u"Auto Play    On";
static const H off_text[] __attribute__((section(".reviewstr")))=u"Auto Play    Off";
static U live,shooting;
static U epoch,show,pending,display_off;
extern B waiting;
static U blank129, finder129, print_down129;
static U held132,peek132,until132,leaving132;
#define PRINT_DOWN 0x28000036u
#define PRINT_UP 0x20000036u
#define DISPLAY_DOWN 0x28000007u
#define DISPLAY_UP 0x20000007u
/* Local Print is key 54, separate from Share (6), dock (26) and remote
 * Print (43). HP owns all LCD power and live sensor transitions. */
__attribute__((noinline)) static void print129(U *e){
    U code=e[0];
    if(!roll.active)blank129=0;
    if((code>>24)==0x10){
        finder129=code==OFF || code==LIVE || (code==STATUS && e[3]==MAGIC);
        if(code==LIVE)blank129=0;
    }
    if(code==PRINT_UP && print_down129){
        e[0]=print_down129==1?DISPLAY_UP:0;
        print_down129=0;
        return;
    }
    if(code!=PRINT_DOWN)return;
    if(print_down129){e[0]=0;return;}
    if(!finder129)return;
    if(roll.active && show){
        /* Exit the HP status window via its normal timeout, then keep
           the OFF state dark through saves until Live View returns. */
        blank129=1;
        print_down129=2;
        pending=display_off=0;
        e[0]=TIMEOUT;e[1]=e[2]=e[3]=0;
        return;
    }
    if(display_off==2 && roll.active){
        blank129=1;pending=display_off=0;
        print_down129=2;e[0]=0;return;
    }
    print_down129=1;
    e[0]=DISPLAY_DOWN;
}

/* Requested finder state, not a sensor or power measurement. */
__attribute__((section(".extra"))) U finder131(void){return blank129?3:live?1:2;}
U exposure,painted;
extern U hp_time(void);
extern U hp_ticks(U);
REVIEW int review_timer(U *table,const U *e,U duration){
    if(roll.active && !AUTO_REVIEW){
        if((*(volatile U*)0x834aa88 & 0xf0)==0x10)
            duration=duration==1000?10:40;
        else if(duration==4000) duration=10;
    }
    return hp_timer(table,e,duration);
}
__attribute__((section(".speed"),noinline)) static void publish(void){
    if (waiting || leaving132 || roll.status==ROLL_SAVING || blank129 || live || !pending || display_off!=1 || !roll.active || !ROOT) return;

    U event[]={STATUS,OFF,0,MAGIC};
    if(!hp_post(ROOT+0x144,event,0)){
        pending=0;
        display_off=2;
    }
}
__attribute__((section(".speed"))) void analog_feedback(void){if(!blank129 && !live){pending=1;publish();}}
void analog_dark(void){if(!display_off)display_off=1;publish();}
extern void dial132(void);
static void live_dial(U*);
static U dial_start;
__attribute__((section(".nav"),noinline)) static void remember_film(void){dial_start=roll.recipe;}
REVIEW void movie132(U *e){
    U down=e[0]==0x2800002e;
    e[0]=0;
    U repeat=held132;
    held132=down;
    if(!down || repeat || !finder129 || !roll.active || roll.status!=ROLL_READY)return;
    U now=hp_time();
    if(!notice && until132 && (int)(until132-now)>0)dial132();
    notice=0;
    until132=now+480;
    if(live && !show){live_dial(e);return;}
    if(blank129){blank129=0;peek132=display_off=1;}
    if(show){
        e[0]=TIMEOUT;
        e[1]=e[2]=e[3]=0;
    }else analog_feedback();
}
__attribute__((noinline)) static void restart_live(U *e){
        /* Restart HP preview only after a changed film. Queue the original
           LIVE first so a full queue leaves the finder running. */
        if(roll.active && dial_start!=roll.recipe &&
           roll.status==ROLL_READY && ROOT &&
           !hp_post(ROOT+0x144,e,0)){
            e[0]=OFF;blank129=1;
        }
        until132=0;
}
REVIEW static int auto_key(U *e){
    if(e[0]==DISPLAY_UP && review_down){
        review_down=0;e[0]=0;return 1;
    }
    if(e[0]!=DISPLAY_DOWN || !roll.active || !shooting)return 0;
    e[0]=0;
    if(review_down)return 1;
    review_down=1;
    if(roll.status!=ROLL_READY || waiting || leaving132)return 1;
    nav[9]=!AUTO_REVIEW;
    notice=1;
    until132=hp_time()+480;
    if(live && !show)live_dial(e);
    else if(show){
        e[0]=TIMEOUT;
        e[1]=e[2]=e[3]=0;
    }else{
        if(blank129){blank129=0;peek132=display_off=1;}
        analog_feedback();
    }
    return 1;
}
/* The shutter owns S1. Mode only changes the native focus selector. */
extern void hp_focus141(void *,U);
extern volatile U af122;
static U lock_down,focused,held_s1;
U focus_locked;
extern volatile U ccd_stats[8];
U ccd_before[10];
REVIEW static void sample_before(U slot){
    for(U i=0;i<4;i++)ccd_before[slot+i]=ccd_stats[2*i+1];
    ccd_before[slot+4]=hp_time();
}
static U *focus_node(B *controller){
    if(!controller)return 0;
    H *params=*(H**)(controller+20);
    if(!params || (params[2]&0xf0))return 0;
    return *(U**)(controller+44);
}
REVIEW void unlock141(void){
    B *controller=ROOT?SLOT(ROOT+0x1b0):0;
    U *p=focus_locked?focus_node(controller):0;
    if(p && *p==4)hp_focus141(controller,0);
    focus_locked=held_s1=focused=0;
}
__attribute__((section(".eye147"),noinline)) static void latch147(U code){
    extern volatile U eye146,seen147,goal147,latched147;
    if(code==0x28000001){
        U eye=eye146;
        U *node=eye && live && ROOT?focus_node(SLOT(ROOT+0x1b0)):0;
        goal147=node && !*node && !focus_locked && roll.status==ROLL_READY &&
            *(volatile U*)0x08348db8u-seen147<=60?eye:0;
        if(goal147)latched147++;
    }else if(code==0x20000001 || code==PLAY || code==0x10000060)goal147=0;
}
REVIEW void instant141(U *e){
    U code=e[0];
    if(code==0x2000003b && lock_down){lock_down=0;e[0]=0;return;}
    if(!roll.active){focused=held_s1=focus_locked=0;return;}
    if(code==0x28000001 || code==0x28000002)sample_before(code==0x28000001?0:5);
    if(code==0x28000001){held_s1=1;focused=0;}
    latch147(code);
    if(code==0x20000001){
        if(held_s1 && af122==0)focused=1;
        held_s1=0;
    }
    if(code==0x28000002 && held_s1 && af122==0)focused=1;
    if(code==0x28000003 || code==0x28000004 || code==0x28000013 ||
       code==PLAY || code==0x10000060)focused=held_s1=0;
    if(code==0x2000003b){e[0]=0;return;}
    if(code!=0x2800003b && !(focus_locked && code==LIVE))return;
    B *controller=ROOT?SLOT(ROOT+0x1b0):0;
    U *p=focus_node(controller);
    if(focus_locked && (!p || *p!=4))focus_locked=0;
    if(code==LIVE)return;
    e[0]=0;
    if(lock_down)return;
    lock_down=1;
    if(!p || (!shooting && !held_s1) || waiting || leaving132 || roll.status!=ROLL_READY)return;
    if(focus_locked){
        hp_focus141(controller,0);
    }else{
        if(*p!=0 || !(held_s1?af122==0:focused))return;
        hp_focus141(controller,4);
    }
    p=focus_node(controller);
    focus_locked=p && *p==4;
    focused=held_s1=0;
}
void analog_ui_event(U *e){
    if(auto_key(e))return;
    /* Route physical keys before Print generates synthetic DISPLAY.
       B3 is HP Share, with the original finder as return destination. */
    if(shooting && e[0]==0x28000006){
        quick_request=0;
        e[0]=0x10000060;e[1]=0xb3;e[2]=live?LIVE:OFF;e[3]=0;
    }
    /* HP STATUS eats OK. Use the same menu payload as dark OK. */
    if(e[0]==0x28000008 && show && !peek132){
        e[0]=0x10000060;e[1]=0xb0;e[2]=OFF;e[3]=0;
    }
    if(e[0]==LIVE && live){
        if(peek132 && show){live_dial(e);return;}
        restart_live(e);
    }
    if(e[0]==PLAY || e[0]==0x10000060 || e[0]==PRINT_DOWN || e[0]-0x28000001u<2){
        notice=until132=0;
        if(peek132){peek132=0;blank129=!live;}
    }
    /* HP STATUS exits through OFF and requeues S1. Keep that OFF
       from immediately pushing another STATUS in front of the shutter. */
    if(show && (e[0]-0x28000001u<2))leaving132=1;
    if(e[0]-0x20000001u<2){
        leaving132=0;
        publish();
    }else if(e[0]==LIVE ||
       e[0]==PLAY || e[0]==0x10000060)leaving132=0;
    /* A delayed counter must not take finder keys back from the menu. */
    if(e[0]==STATUS && e[3]==MAGIC && (waiting || leaving132 || roll.status==ROLL_SAVING || blank129 || live || !roll.active || display_off!=2)){e[0]=0;return;}
    print129(e);
    U code=e[0];
    extern void af_key122(U);af_key122(code);
    /* HP owns the viewfinder selection even before Analog is enabled. */
    if((code>>24)==0x10){
        shooting=code==LIVE || code==OFF || (code==STATUS && e[3]==MAGIC);
        if(code!=0x10000060)quick_request=0;
    }
    if(code==LIVE){
        if(!live)remember_film();
        live=1;
        pending=show=display_off=0;
        return;
    }
    /* OFF and HP dark_entry may arrive in either order. Never clear
       the observed dark screen on the second half of this transition. */
    if(code==OFF){
        live=show=0;
        /* OFF is authoritative even when HP skips dark_entry on return
           from playback, Setup or a capture. Queue only one status window. */
        if(!roll.active || blank129){pending=display_off=0;return;}
        /* Save the return destination without posting STATUS mid-series. */
        if(leaving132 || waiting || roll.status==ROLL_SAVING){display_off=1;return;}
        if(display_off!=2){display_off=1;pending=1;}
        publish();
        return;
    }
    if(code==STATUS && e[3]==MAGIC){

        pending=0;
        show=++epoch;
        display_off=0;

        return;
    }
    if(code==TIMEOUT && e[3]==MAGIC){
        extern void end_dial(U*);
        end_dial(e);return;
    }
    if(!roll.active){show=pending=display_off=0;return;}
    /* The early image can arrive while StillS2 is waiting for DONE.
     * Its timeout would synthesize DONE. Advance only after HP enters
     * InstantReview with a validated early image. */
    if(!AUTO_REVIEW && code==0x1000004f && e[3] && ROOT){
        U *table=*(U**)(ROOT+0x218);
        U held=(*(volatile U*)0x834aa88 & 0xf0)==0x10;
        U timer[]={held?0x40004040u:0x40003040u,0,0,0};
        if(table) hp_timer(table,timer,10);
    }
    if(code==0x40002040 && roll.status==ROLL_SAVING && !exposure){
        exposure=hp_time();
        /* No UI request on the exposure path. */
    }
    /* Keep warnings, storage, shutdown and AF on the original paths. */
    if((code&0xff000000)==0x10000000){
        show=display_off=0;
        if(code==PLAY) pending=0;
        if(code==0x10000060 || code==0x100000f2 || code==0x100000f3) pending=0;
    }
    if(code-0x28000001u<2) display_off=pending=0;
    /* HP STATUS replays S1 but ignores a direct S2. Route a full press
     * through the same S1 exit, preserving its S2 in the HP queue. */
    if(code==0x28000002 && show && roll.status==ROLL_READY && ROOT){
        show=0;
        if(!hp_post(ROOT+0x144,e,0))e[0]=0x28000001;
    }
}
__attribute__((section(".speed"))) void analog_timed(void){
    if(!show || peek132!=1 || !ROOT || roll.status!=ROLL_READY)return;
    U event[]={TIMEOUT,show,2,MAGIC};
    U *timers=*(U**)(ROOT+0x218);
    int left=until132-hp_time();
    if(timers && left>0 && hp_timer(timers,event,(left*1000u+239)/240)){peek132=2;return;}
    /* No free timer: close once instead of spinning on the UI queue. */
    until132=0;
    hp_post(ROOT+0x144,event,0);
}
/* The previous window may own the one HP timeout slot. Recheck
   the current deadline before returning to the dark finder. */
__attribute__((section(".banner"))) void end_dial(U *e){
    if(show && peek132 && e[2]==2){
        if((int)(until132-hp_time())<=0){
            blank129=!live;notice=peek132=show=pending=0;return;
        }
        peek132=1;analog_timed();
    }
    e[0]=0;
}
/* Actual numeric segments match the approved 120 px high layout. */
static const B masks[] __attribute__((section(".navdata")))={63,6,91,79,102,109,125,7,127,111};
static void digit(void *dev,int x,U n,int scale){
    U bits=masks[n];
    int width=52>>scale;
    int height=60>>scale;
    int t=1+(8>>scale);
    int y=139-height;
    for(int i=0;i<3;i++)
        if(bits&(i==0?1:i==1?64:8)) hp_horizontal(dev,x+2,x+width-3,y+i*height-t/2,140,t);
    for(int i=0;i<2;i++){
        if(bits&(i?16:32)) hp_vertical(dev,y+2,y+height-2,x,140,t);
        if(bits&(i?4:2)) hp_vertical(dev,y+2,y+height-2,x+width-t,140,t);
        y+=height;
    }
}
static void number(void *dev,int center,U n){
    U digits[10],k=0;
    do {digits[k++]=n-10*(U)(((unsigned long long)n*0xcccccccd)>>35);n=(U)(((unsigned long long)n*0xcccccccd)>>35);} while(n);
    if(k==1) digits[k++]=0;
    int shift=k<=2?0:k<=5?1:2;
    int x=center-((int)(k*62-10)>>(shift+1));
    while(k){digit(dev,x,digits[--k],shift);x+=62>>shift;}
}
__attribute__((section(".nav"),noinline)) static void label(B *w,const H *s,short y){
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
/* Use HP's status window with explicit Live View return, independent
   of the size and frequency of live overlay dirty rectangles. */
__attribute__((section(".banner"),noinline)) static void live_dial(U *e){
    e[0]=STATUS;e[1]=LIVE;e[2]=0;e[3]=MAGIC;
    if(!peek132)peek132=1;
    show=++epoch;
}
REVIEW static void review_title(B *w){
    if(notice && (int)(until132-hp_time())<=0)notice=0;
    label(w,notice?(AUTO_REVIEW?on_text:off_text):(const H*)u"FUJIFILM Analog Mode",1);
}
__attribute__((section(".speed"))) void analog_paint(B *w){
    void *dev=SLOT(0x8365b58);
    Rect *r=(Rect*)(w+12);
    if(blank129 || !show || !roll.active || !dev || r->x!=0 || r->y!=0 || r->r!=357 || r->b!=239){
        hp_status(w); return;
    }
    /* Reject partial or occluded windows rather than painting over a modal. */
    Rect *v=*(Rect**)(w+0x38);
    if(!v || v->x>0 || v->y>0 || v->r<357 || v->b<239) return;
    /* Leave the last painted counter intact while HP owns capture. */
    if(leaving132 || waiting || roll.status==ROLL_SAVING)return;
    hp_invalidate(dev,r);
    hp_begin(dev,w);
    hp_horizontal(dev,0,357,0,16,240);
    review_title(w);
    U id=roll.recipe&255;
    if(id>=3 && id<=15) label(w,((const H**)0x809ccb4)[id],26);
    if(roll.status==ROLL_CHECK) label(w,(const H*)u"CHECK ROLL",112);
    else {
        /* HP 0x1c2290 updates the playback count and quality-based
           still capacity together. Never call FileManager from paint. */
        const B *info=ROOT?SLOT(ROOT+0x1a4):0;
        if(info){
            U used=*(const volatile U*)(info+0x34);
            U left=*(const volatile U*)(info+0x88);
            number(dev,80,used);
            number(dev,276,used+left);
        }
        for(int i=0;i<104;i++) hp_horizontal(dev,188-i/5,195-i/5,87+i,140,1);
    }
    plot_hist(dev);
    hp_finish(dev);

}

/* One white glyph, centered on the 358x240 viewport. HP line primitives
 * only, no frame allocation, I/O, sleeps or extra timer queue. */
__attribute__((section(".speed"),noinline))
void glass129(void *dev){
    U tick=hp_time();
    U phase=(U)(((unsigned long long)tick*0x88888889u)>>38)&3;
    hp_horizontal(dev,127,230,54,16,132);
    for(int half=0;half<2;half++){
        int sign=half?1:-1;
        hp_horizontal(dev,135,222,116+sign*56,140,8);
        for(int k=0;k<26;k++){
            int y=119+sign*(2*k+1);
            int x=k<20?5+((k*3)>>1):35;
            hp_horizontal(dev,179-x,184-x,y,140,2);
            hp_horizontal(dev,173+x,178+x,y,140,2);
            int sand=half?(k-21+(int)phase*4)*2:((k<20-(int)phase*4)?x-10:0);
            if(half && k<20 && (k+phase)%4<2)sand=2;
            if(sand>0 && k<24)hp_horizontal(dev,179-sand,178+sand,y,140,2);
        }
    }
}

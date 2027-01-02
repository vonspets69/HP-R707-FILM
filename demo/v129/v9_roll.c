/* FILM 9, R707 2.00.24. Never open HP's photographs for writing.
 * The UI task owns the journal. The writer only collects evidence for
 * the current JPEG, before HP sends its completion message. */
#include "v9_roll.h"

typedef unsigned U;
typedef unsigned char B;
typedef U Stream;
#define E (0x08000000u - 0x2984u)
#define FN(off, ret, ...) ((ret (*)(__VA_ARGS__))(E + (off)))
#define fopen  FN(0x33464, Stream *, const char *, const char *)
#define fread  FN(0x1b70d8, U, void *, U, U, Stream *)
#define hp_open FN(0x15dcc, int, const char *, U, U)
#define hp_read FN(0x15e64, int, int, void *, U)
#define hp_write FN(0x15ecc, int, int, const void *, U)
#define hp_close FN(0x16008, int, int)
#define hp_seek FN(0x15f34, int, int, int, int)
#define fclose FN(0x32ec0, int, Stream *)
#define CURRENT (*(volatile U *)0x0809cd28)
#define MAGIC 0x32413952u  /* R9A2 */
extern void analog_ui_event(U *);

typedef struct {
    U size, write_ticks;
} Proof;
typedef struct {
    U version,registered,prod,parts,wait,throttle,writes,gap,prior_commit;
    U requested,forwarded,accepted,overlap,queued,replayed,recipe,level;
    U first_part;
} Stats;
typedef struct { U bytes; unsigned short duration,wait,cache,request,signal,receive; } Part;
typedef struct {Part part[12];unsigned short taps[32];U phase[24];U start,command,ack,timeout,first_wait,requested,finished,attempts;} Trace;
_Static_assert(sizeof(Trace)==384,"telemetry body");
typedef struct {
    Proof jpg;
    U owner,token,bound,error,closed,final;
    U tick[8],first_write,last_write,closing;
    Stats perf; Trace trace;
} Shot;
#define RAM __attribute__((section(".flight")))
#define SPEED __attribute__((section(".speed"),noinline))
_Static_assert(sizeof(Shot)==532,"bounded tracking record");
static RAM volatile Shot flights[4];
static volatile U oldest,writing,capturing;

static U count,pass,stamp,replay_stamp;
#define EXT144 __attribute__((section(".review144"),noinline))
static RAM volatile unsigned short split143[4][5];
SPEED void mark143(U k){
    if(count && k<5){
        U dt=*(volatile U*)0x08348db8u-flights[capturing].tick[2];
        if(dt<65534)split143[capturing][k]=dt+1;
    }
}
static B armed;
B waiting;
static volatile B releases130;
/* Protect one extra complete tap during a save. Limit extra queue use
   even when the UI task cannot consume any further events. */
#ifdef WAITDIAG
static void wd_input_edge(void);
#endif
U shutter130(U app,U key){
#ifdef WAITDIAG
    if(key==0x28000002 && roll.active)wd_input_edge();
#endif
    if(key==0x20000001 && roll.active && roll.status==ROLL_SAVING &&
       releases130<2){
        releases130++;
        return 1;
    }
    return FN(0x1bf5a0,U,U,U)(app,key);
}
static U previous_commit;
volatile U af_tick125 RAM;
static RAM U half125;
static RAM volatile Trace *producer125;

extern B nav[];
static __attribute__((section(".bank131"))) Film bank[9];
static U staged,bank_ok;
static RAM U ring121;
extern U finder131(void);
#define UYVY 0x59565955u
#define YUYV 0x56595559u
#define LANE_CODE EXT144 __attribute__((target("thumb")))
#include "lane144.h"
static inline __attribute__((always_inline)) int eye_mag(int v){return v<0?-v:v;}
#include "alt145.h"
static RAM LaneCheck lanes144,colour145;
static RAM U trusted155;
static RAM U later145[7],tails145,freed146;
static RAM volatile unsigned short worker145[4][4];
static RAM U absent145;
extern volatile U af122;
extern U focus_locked;
RAM volatile U eye146,seen147,goal147;
static RAM volatile U applied147,windows147;
RAM volatile U latched147,aimed154;
#define NOW147 (*(volatile U *)0x08348db8u)
/* HP Focus.cpp passes x,w,y,h in full sensor units. Move only the
   centred normal AF rectangle. Preserve size, sampling mode and readback. */
__attribute__((section(".fav"),noinline))
void aim147(unsigned short *p){
    windows147++;
    U g=goal147;
    if(!g || af122!=101 || !roll.active || focus_locked || NOW147-seen147>480)return;
    U w=p[1],h=p[3];
    /* HP requests 678 at 966 before its CCD setter rounds up to 688.
       Centre the final hardware span, keeping the requested size intact. */
    U pair=p[0]|(w<<16);
    if((pair!=(966u|(678u<<16)) && pair!=(960u|(688u<<16))) ||
       !h || h>960 || 2*p[2]+h-1966>4)return;
    /* Keep a left-edge eye inside the full-width HP window. */
    U x=8*(g&65535);
    x=x<224?0:x-224;
    U y=984+8*((g>>16)+12-120)-h/2;
    if(x>1920 || y>1968-h)return;
    p[0]=x;p[2]=y;
    aimed154=g;
    applied147++;
}
RAM volatile U last146,right147;
RAM volatile B eye_stats147[3]; /* scans, stable pairs, paint calls, saturate at 255 */
/* Sample local contrast around each potential eye. */
__attribute__((section(".fav"),noinline))
static U band148(const volatile B *v,int c){
    /* Local eyelid contrast. Accept one shaded temple, but require
       a dark band wider than a specular dot and light skin above/below. */
    int l=v[-8],r=v[8],up=v[-8960],down=v[7680];
    int flank=v[-20]>v[20]?v[-20]:v[20];
    int vertical=up<down?up:down;
    if(vertical<c+36 || flank<c+32 || (l>c+32 && r>c+32))return 0;
    int score=up+down+flank-3*c;
    return score>160?score:0;
}
/* Odd-byte luma only. Require a dark neighbourhood and brighter
   flanks inside the eye than outside. Reject isolated dark pixels. */
__attribute__((section(".pre153small"),noinline))
static U small153(const volatile B *v,int c){
    int l=v[-8],r=v[8],m=l<r?l:r;
    if(m<150 || v[3840]<c+30 || l+r<v[-18]+v[18])return band148(v,c);
    return m-c;
}
static SPEED U column147(const volatile B *q){
    U peak=0;
    for(U y=34;y<=170;y+=4){
        const volatile B *v=q+y*640;
        int c=*v,l=v[-12],r=v[12];
        if(c>=115 && (l-c<20 || r-c<20))continue;
        int core=v[-2]+v[2]+v[-640]+v[640];
        if(core>4*c+330)continue;
        U score=c<115?small153(v,c):0;
        if(!score){
            int a=v[-3840],b=v[3840];
            if(l-c<20 || r-c<20 || a-c<16 || b-c<16 ||
               l+r-v[-20]-v[20]<24 || core+64>=l+r+a+b)continue;
            score=((l<r?l:r)+(a<b?a:b)-2*c)>>1;
        }
        if(score>(peak>>8))peak=(score<<8)|y;
    }
    return peak;
}
__attribute__((section(".pre153near"),noinline)) static int near147(U a,U b){
    return eye_mag((int)(a&65535)-(int)(b&65535))<=8 &&
           eye_mag((int)(a>>16)-(int)(b>>16))<=8;
}
/* Sparse face template anchored by both eyes. Three columns over
   the cheeks and nose, at three heights below the eye line. With
   span <=124 and y<=170 the last sample is at most row 230.
   Do not keep a frame pointer or use the template alone for AF. */
static RAM B face155[9];
static LANE_CODE int follow155(const volatile B *p,U box,U right,U old,U prev){
    U x=(box&65535)+12,span=(right&65535)-x;
    U step=span>>3;
    U y=((box>>16)+12+(right>>16))>>1;
    B sample[9];
    int lo=255,hi=0,delta=0;
    for(U i=0;i<9;i++){
        int v=p[(y+step*(2+i/3))*640+2*x+(i%3)*(span&~1u)+1];
        sample[i]=v;
        if(v<lo)lo=v;
        if(v>hi)hi=v;
        delta+=eye_mag(v-face155[i]);
    }
    int match=0;
    if(old && delta<=9*35){
        match=near147(box,old) && near147(right,prev);
        /* Permit a larger translation only on a distinctive face
           with a close appearance match and similar eye spacing. */
        if(!match && hi-lo>=24 && delta<=9*16 &&
           eye_mag((int)(x-12-(old&65535)))<=20 &&
           eye_mag((int)((box>>16)-(old>>16)))<=16 &&
           eye_mag((int)(span-(prev&65535)+(old&65535)+12))<=8)
            match=1;
    }
    if(match || !eye146 || NOW147-seen147>120)
        for(U i=0;i<9;i++)face155[i]=sample[i];
    return match;
}
static LANE_CODE void detect146(const volatile B *p,U id,U fmt,U alt){
    if(!roll.active || roll.status!=ROLL_READY || count || af122!=100 ||
       focus_locked || fmt==YUYV || alt==YUYV){
        eye146=last146=right147=0;return;
    }
    if(id&1)return;
    if(eye_stats147[0]<255)eye_stats147[0]++;
    /* Last 31 columns, each holding only a peak score and its row.
       A lag of 7..31 samples gives a horizontal span of 28..124 pixels. */
    U old=last146,r=right147;
    U peaks[32],best=0,box=0,right=0;
    for(U i=0;i<71;i++){
        U x=20+i*4,peak=column147(p+2*x+1);
        peaks[i&31]=peak;
        if(!peak)continue;
        U y=peak&255,score=peak>>8;
        for(U d=7;d<=31 && d<=i;d++){
            U other=peaks[(i-d)&31];
            U row=other&255,s=other>>8;
            U tilt=eye_mag((int)y-(int)row);
            if(!s || tilt>12 || tilt*5>4*d || s>=score*3 || score>=s*3)continue;
            if(p[(row+y)*320+2*x-4*d+1]<90)continue;
            U weight=(score<s?score:s);
            if(weight<=tilt*6)continue;
            weight-=tilt*6;
            U candidate=x-4*d-12+((row-12)<<16),second=x+(y<<16);
            /* Prefer a consistent moving pair over an isolated stronger edge. */
            if(old && near147(candidate,old) && near147(second,r))weight*=2;
            if(weight>best){
                best=weight;right=second;box=candidate;
            }
        }
    }
    /* LUMENA-style visual coast. A skipped measurement or an isolated
       jump must not renew the 250 ms focus eligibility deadline. */
    U match=box && follow155(p,box,right,old,r);
    if(!match && eye146 && NOW147-seen147<=120)return;
    eye146=match?box:0;
    last146=box;right147=right;
    if(eye146){
        seen147=NOW147;
        if(eye_stats147[1]<255)eye_stats147[1]++;
    }
}
/* Optional ENRAW switch. Retain the first check and every successful
   open. Skip a repeat miss only in the same Analog Fast Save session. */
SPEED Stream *raw145(const char *path,const char *mode){
    int fast=roll.active && !opt[4];
    if(fast && absent145)return 0;
    Stream *fd=fopen(path,mode);
    absent145=fast && !fd;
    return fd;
}
SPEED void worker_mark145(U owner,U k){
    if(!owner || k>=4)return;
    U now=*(volatile U*)0x08348db8u;
    for(U i=0;i<4;i++)if(flights[i].owner==owner){
        U dt=now-flights[i].perf.registered;
        if(dt<65534)worker145[i][k]=dt+1;
        break;
    }
}
/* Display handoff only. The caller has validated the descriptor and
   sampled the unmodified slot. Never keep its address across calls. */
static LANE_CODE void outline149(volatile U *dst,U fmt,U alt){
    U state=af122;
    if((alt|fmt)!=UYVY || !roll.active || focus_locked || state==102 ||
       roll.status!=ROLL_READY || count || waiting)return;
    U box=state==100?eye146:goal147;
    U n=box?24:44;
    U x=box?(box&65535):138,y=box?(box>>16):98;
    if((x&1) || x>296 || y>216)return;
    /* HP result 0 alone cannot establish that the current S1 moved
       the focus window. Require the exact target from this press. */
    U color=0xeb80eb80;
    if(!state && (!box || aimed154==box))color=0x91229136;
    if(state && state!=101 && state!=100)color=0x515a51f0;
    if(box && eye_stats147[2]<255)eye_stats147[2]++;
    dst+=y*160+(x>>1);
    U edge=n/2-1;
    volatile U *bottom=dst+160*(n-1);
    for(U k=0;k<8;k++){
        U j=k&3,t=(k>>2)*160;
        dst[t+j]=dst[t+edge-j]=bottom[(int)j-(int)t]=bottom[(int)(edge-j)-(int)t]=color;
        dst[k*160]=dst[k*160+edge]=bottom[-(int)k*160]=bottom[(int)edge-(int)k*160]=color;
    }
}
/* Measured v14.0-14.2 layout only. Compare adjacent same-colour
 * samples two pixels apart. Record totals, never pixels or addresses. */
#define FACE155 __attribute__((section(".fav"),noinline,target("thumb")))
FACE155 U measure143(U *s,const U *d){
    U a=d[1];
    if(s[1]>2 || s[2]!=7 || s[3] || s[4] || s[5]!=153692 ||
       s[6]!=640 || s[7]!=256 || s[8]!=1 || s[9]!=0x00f00140 ||
       s[10] || a<0x10000 || a>0xfffda000 || a!=d[-2] || (a&31)){
        eye146=last146=right147=0;
        trusted155=0;
        if(s[2]==7){lane143(&lanes144,0,3,0);lane143(&colour145,0,3,0);}
        return 0;
    }
    const volatile B *p=(const volatile B*)a;
    U even=0,odd=0;
    for(U y=15;y<240;y+=30)for(U x=16;x<320;x+=32){
        const volatile B *q=p+y*640+x*2;
        int e=q[0]-q[4],o=q[1]-q[5];
        even+=e<0?-e:e;odd+=o<0?-o:o;
    }
    U packed=0x80008000u|(odd<<16)|even;
    U fmt=lane143(&lanes144,s[0],s[1],packed);
    U alt=alternation145(&colour145,s[0],s[1],p);
    detect146(p,s[0],fmt,alt);
    /* Brief display-only grace on low texture. A contradictory order
       cancels it immediately. Never change the logged votes or AF input. */
    U order=fmt|alt;
    if(!roll.active || focus_locked)trusted155=0;
    else if(order)trusted155=order==UYVY?s[0]:0;
    else if(trusted155 && s[0]-trusted155<=8)order=UYVY;
    outline149((volatile U*)a,order,alt);
    s[1]|=(fmt==YUYV?1u:fmt==UYVY?2u:0u)<<8;
    s[1]|=(alt==YUYV?1u:alt==UYVY?2u:0u)<<10;
    return packed;
}
#define FRONT flights[oldest]
#define WR flights[writing]
#define CAP flights[capturing]
typedef struct {
    U magic, seq, id;
    Roll state;
    Film profile;
    U timing[8];
    B options[8]; U write_ticks,bytes; B navigation[64]; U first_write,last_write,closing; Stats stats; U reserved[23]; B spare[144];
    U checksum;
} Record;
_Static_assert(sizeof(Record) == 512, "journal sector");
/* Released sound data. Do not assign the linker any bytes in this range. */
#define slots ((Record *)(E + 0x142518))

volatile Roll roll;
volatile U eye138[24];
RAM volatile U trace148[5];

static U opened, journal_id, head, head_crc;

extern void transfer_nav(B*,U);


static U crc(U c, const void *buf, U len) {
    static const U t[] = {
        0x00000000, 0x1db71064, 0x3b6e20c8, 0x26d930ac,
        0x76dc4190, 0x6b6b51f4, 0x4db26158, 0x5005713c,
        0xedb88320, 0xf00f9344, 0xd6d6a3e8, 0xcb61b38c,
        0x9b64c2b0, 0x86d3d2d4, 0xa00ae278, 0xbdbdf21c
    };
    const B *p = buf;
    c = ~c;
    while (len--) {
        c ^= *p++;
        c = t[c & 15] ^ (c >> 4);
        c = t[c & 15] ^ (c >> 4);
    }
    return ~c;
}
static int valid(U r, U n) {
    return n == 1 && (r & 255) - 3 <= 12 &&
           ((r >> 8) & 255) <= 2 && ((r >> 16) & 255) <= 2 &&
           !(r & 0x80000000) && ((r >> 24) & 3) < 3 && ((r >> 26) & 3) < 3;
}
/* Never resume a failed v9.1 activation on upgrade. */
static const char file[2][16] = {"B:\\R94FILMA.DAT", "B:\\R94FILMB.DAT"};
unsigned char roll_error;
static int remember_io(int rc){return rc;}
extern U hp_time(void),hp_ticks(U);
#ifdef WAITDIAG
    #include "waitdiag.h"
#endif
extern U exposure,painted;
extern Film film;
/* Only the latest two sectors are retained. The writer timestamps are
 * copied at JPEG completion, never written to a separate file. */
static __attribute__((noinline)) void sync_times(Record *p,int save){
    if(save){p->first_write=FRONT.first_write;p->last_write=FRONT.last_write;p->closing=FRONT.closing;}
    else{FRONT.first_write=p->first_write;FRONT.last_write=p->last_write;FRONT.closing=p->closing;}
}
extern int hp_post(B*,const U*,U);
#define REPLAY 0x46393139u
static __attribute__((noinline)) void sync_stats(Record *p,int save){
    U *q=(U*)&p->stats;
    volatile U *a=(volatile U*)&FRONT.perf;
    for(U i=0;i<sizeof(Stats)/4;i++){
        if(save)q[i]=a[i];else a[i]=q[i];
    }
}
static SPEED void setup125(volatile Shot *s){
    volatile U *p=s->trace.phase;
    p[0]=half125;p[1]=af_tick125;half125=af_tick125=0;
    extern U focus_locked;
    p[2]=roll.recipe;p[3]=0x4500u|(opt[2]<<1)|((focus_locked!=0)<<4)|(!opt[4]);p[4]=previous_commit;
    p[5]=film.fx[5]&255;p[6]=film.fx[6]&255;p[7]=(film.fx[7]&255)|0x8000|((applied147&127)<<8);
    if((roll.recipe&255)==5)p[7]|=0x41000000u|((nav[11]&3u)<<16);
}
static void promote145(void);
__attribute__((noinline,section(".fav"))) static void start_shot(void){
    U ix=(oldest+count)&3;
    U pending_tick=CAP.perf.queued;
    volatile Shot *s=&flights[ix];
    volatile U *a=(volatile U*)s;
    for(U i=0;i<sizeof(Shot)/4;i++)a[i]=0;
    for(U j=0;j<5;j++)split143[ix][j]=0;
    for(U j=0;j<4;j++)worker145[ix][j]=0;
    setup125(s);
    /* Low byte counts observed physical S2 events. High bits record
       native BurstS2 and tracking depth when the reservation was made. */
    s->trace.requested=((count+1)<<24)|(finder131()<<17);
    if(stamp && !count && !replay_stamp) {
        s->trace.taps[0]=0;
        s->trace.requested++;
    }
    s->perf.version=129;
    s->perf.prior_commit=previous_commit;
    s->perf.recipe=nav[6];s->perf.level=nav[8];
    s->perf.replayed=replay_stamp;replay_stamp=0;
    s->tick[1]=stamp;
    s->tick[2]=hp_time();
    s->tick[0]=hp_ticks(1000);
    if(count){
        CAP.perf.accepted=s->tick[2];
        CAP.perf.overlap=!CAP.closed;
        CAP.tick[3]=exposure;CAP.tick[4]=painted;
    }else writing=ix;
    freed146=0;
    capturing=ix;
    count++;
    exposure=painted=0;
    CURRENT=roll.recipe;
    roll.status=ROLL_SAVING;
    releases130=0;
    /* A second physical tap may arrive after forwarding but before STILL. */
    if(pass && waiting==1){
        s->perf.queued=pending_tick;
    }else armed=waiting=0;
    if(!waiting && tails145)promote145();
    pass=0;
}
/* Four outstanding photos at most. Only HP supplies actual buffers. */
static SPEED int available127(void){
    /* Admit at most one more ordinary still. Never manufacture an HP
       buffer. A verified full-ring commit also frees one slot before the next open. */
    if(count>=2 && ((!FRONT.token && !(count==3 && freed146 && FRONT.owner)) || FRONT.closed || FRONT.error ||
       FRONT.owner==CAP.owner || hp_time()-CAP.tick[2]<120))return 0;
    if(count==3){
        volatile Shot *middle=&flights[(oldest+1)&3];
        if(!middle->owner || middle->owner==CAP.owner || middle->error)return 0;
    }
    return count && count<4 && !pass && !staged && exposure && CAP.owner &&
           CAP.perf.registered && !CAP.error && !CAP.closed;
}
static SPEED int fresh127(void){
    return roll.active && !staged && hp_time()-CAP.perf.queued<=480;
}
/* Queue behind the active head without replacing an earlier tap.
 * Each tap retains its own original two second deadline. */
static EXT144 void promote145(void){
    while(!waiting && tails145){
        U tap=later145[0];
        tails145--;
        for(U j=0;j<tails145;j++)later145[j]=later145[j+1];
        CAP.perf.queued=tap;
#ifdef WAITDIAG
        wd_begin(tap);
#endif
        if(fresh127()){waiting=armed=1;return;}
#ifdef WAITDIAG
        wd_end(4,hp_time());
#endif
    }
}
static EXT144 int follow(U app,U *e){
    U code=e[0];
    /* Retire at the first UI turn after expiry, even without a free slot.
       A delayed replay is rechecked separately, never extend the deadline. */
    if(waiting==1 && !fresh127()){
#ifdef WAITDIAG
        wd_end(4,hp_time());
#endif
        waiting=0;
        promote145();
#ifdef WAITDIAG
        if(!count)wd_flush();
#endif
    }
    /* If a subsequent complete tap is already queued, do not stall it
       behind an unacknowledged grant. Never retry the original grant. */
    if(pass && count && waiting==1 && armed && code!=0x10000040 &&
       code!=0x28000002 && hp_time()-stamp>=60 && fresh127()){
        pass=0;replay_stamp=0;
        if((CAP.trace.phase[6]&0xff00)!=0xff00)CAP.trace.phase[6]+=256;
    }
    if(code==0x28000001){half125=hp_time();af_tick125=0;}
    if(code==REPLAY){
        e[0]=0;
        int overlap=count && roll.status==ROLL_SAVING && available127();
        if(waiting==2 && fresh127() && (overlap || (!count && roll.status==ROLL_READY))){
            U up[]={0x20000002,0,0,0};
            if(!hp_post((B*)app+0x144,up,0)){
                e[0]=0x28000002;replay_stamp=stamp=hp_time();
#ifdef WAITDIAG
                wd_end(2,stamp);
#endif
                if(overlap){
                    CAP.perf.forwarded=stamp;
                    waiting=armed=0;pass=1;return 1;
                }
            }else{
                /* Failed to reserve key-up. No key-down was issued. */
                waiting=1;return 0;
            }
        }
#ifdef WAITDIAG
        if(!e[0])wd_end(fresh127()?3:4,hp_time());
#endif
        waiting=0;
        if(!e[0])promote145();
#ifdef WAITDIAG
        if(!e[0])wd_flush();
#endif
        if(!count && !e[0] && roll.status==ROLL_READY)analog_feedback();
        return 0;
    }
    if(code==0x20000002 && count)armed=1;
    if(code==0x28000002){
        U now=hp_time();
        /* HP did not issue STILL for a previous forward. Only a NEW
           released/repressed S2 may reclaim the grant. Never synthesize a
           shot on timeout or mistake the matching STILL for a new press. */
        if(count && pass && armed && now-stamp>=60){
            pass=0;replay_stamp=0;
            promote145();
            if((CAP.trace.phase[6]&0xff00)!=0xff00)CAP.trace.phase[6]+=256;
        }
#ifdef WAITDIAG
        if(roll.active)wd_dequeue(now);
#endif
        if(count && roll.status==ROLL_SAVING){
            /* Coalesce short repeat trains without extending the two-second
               deadline. Keep a separate saturating repeat counter. */
            if(waiting && now-(tails145?later145[tails145-1]:CAP.perf.queued)<12){
                if((CAP.trace.requested&0xff00)!=0xff00)CAP.trace.requested+=256;
                return 0;
            }
            U i=CAP.trace.requested&255;
            /* 14-bit offset from this reservation. 0 first, 1 direct,
               2 pending, 3 rejected. No extra storage I/O on press. */
            U dt=now-CAP.tick[1];
            U reason=!armed?3:waiting?(tails145<7?2:3):available127()?1:2;
            if(i<32)CAP.trace.taps[i]=(dt>=16383?16383:dt)|(reason<<14);
            if(i<255)CAP.trace.requested++;

        }
        if(count && armed && roll.status==ROLL_SAVING){
            CAP.perf.requested=now;
            if(waiting){
                if(tails145<7)later145[tails145++]=now;
                armed=0;
                return 0;
            }
            if(available127()){
                CAP.perf.forwarded=now;
#ifdef WAITDIAG
                wd_end(5,now);
#endif
                waiting=0;pass=1;
            }else{
                CAP.perf.queued=now;waiting=1;armed=0;
#ifdef WAITDIAG
                wd_begin(now);
#endif
                return 0;
            }
        }else if(!count)waiting=tails145=0;
        else return 0;
        replay_stamp=0;stamp=now;armed=0;
    }
    if(code==0x10000050 || code==0x10000060 || (code>>24==0x28 && code>0x28000002)){
#ifdef WAITDIAG
        wd_end(3,hp_time());
#endif
        waiting=armed=pass=tails145=0;
#ifdef WAITDIAG
        if(!count && diag.used)wd_flush();
#endif
    }
    return pass && count && count<4 && roll.status==ROLL_SAVING;
}
static SPEED void dispatch(U app){
#ifdef WAITDIAG
    if(waiting==1 && !fresh127())wd_end(4,hp_time());
#endif
    if(waiting==1 && fresh127() && (roll.status==ROLL_READY || available127())){
        U msg[]={REPLAY,0,0,0};
        if(!hp_post((B*)app+0x144,msg,0))waiting=2;
        return; /* queue full: retry on another UI event while fresh */
    }
    waiting=armed=pass=tails145=0;
}
/* Time units are HP ticks. 0xffff marks a missing event, 0xfffe saturation. */
#define CLOCK121 (*(volatile U *)0x08348db8u)
static SPEED volatile Shot *producer128(void);
SPEED void stamp125(U index,U value){
    if(!count)return;
    volatile Trace *t=index>=15 && producer125 ? producer125 : &producer128()->trace;
    t->phase[index]=value?value:CLOCK121;
}
SPEED U quality125(U q){
    if(producer125)producer125->phase[19]=q+1;
    return FN(0x2226a8,U,U)(q);
}
volatile U event121 RAM, notice121 RAM;
static RAM volatile Part *volatile sample121;
static RAM volatile U origin121;
static inline U elapsed121(U d){return d>=65534?65534:d;}
SPEED U desc121(U a,U b,U c,U d){
    if(sample121 && a){
        U stream=*(U*)(a+12);
        if(stream){
            U channel=*(U*)(stream+8);
            if(channel)event121=*(U*)(channel+24);
        }
    }
    U t=CLOCK121;
    U rc=FN(0x2b00c0,U,U,U,U,U)(a,b,c,d);
    volatile Part *p=sample121;
    if(p){
        p->receive=elapsed121(CLOCK121-t);
        if(notice121)p->signal=elapsed121(notice121-origin121);
        notice121=0;
    }
    return rc;
}
SPEED U command122(U a,U b,U c,U d){
    volatile Trace *t=producer125?producer125:&WR.trace;
    if(sample121)t->command=CLOCK121;
    U rc=FN(0x2aff9c,U,U,U,U,U)(a,b,c,d);
    if(sample121)t->ack=CLOCK121;
    return rc;
}
SPEED U wait121(U e,U timeout){
    volatile Part *p=(e==event121)?sample121:0;
    U t=CLOCK121;
    if(p){
        volatile Trace *tr=producer125?producer125:&WR.trace;
        if(!tr->attempts)tr->first_wait=t;
        tr->timeout=timeout;
        tr->attempts++;
    }
#ifdef WAITDIAG
    volatile Interval *wd=p?wd_part(p,t):0;
#endif
    U rc=FN(0x348468,U,U,U)(e,timeout);
#ifdef WAITDIAG
    if(wd){
        U end=CLOCK121;
        wd->end=end;
        /* Parts 0..2 carry capture milestones. Later parts distinguish
           time waiting for the HP signal from scheduler wake-up latency. */
        if((wd->tag&65535)>=0x301 && notice121 && end-notice121<=end-t)
            wd->tag|=elapsed121(end-notice121+1)<<16;
    }
#endif
    if(p)p->wait=elapsed121(CLOCK121-t);
    return rc;
}
SPEED U cache121(void){
    U t=CLOCK121;
    U rc=FN(0x2857c,U,void)();
    if(sample121)sample121->cache=elapsed121(CLOCK121-t);
    return rc;
}
SPEED U request121(U a,U b){
    /* Submit the next strip before accounting for it. Keep the original
       descriptor, cache barrier and end-of-stream test in HP code. */
    U now=CLOCK121;
    U rc=FN(0x2b0084,U,U,U)(a,b);
    if(sample121)sample121->request=elapsed121(now-origin121);
    return rc;
}
static SPEED void log121(void){
    volatile Shot *s=&FRONT;
    /* The other journal RAM slot is idle after verified commit. It is
       cleared by store or re-read by fetch before journal use. Assemble
       the sector here once instead of reserving four header copies. */
    volatile U *w=(volatile U*)&slots[(head^1)&1];
    const volatile U *body=(const volatile U*)&s->trace;
    for(U i=0;i<96;i++)w[31+i]=body[i];
    w[0]=0x39323152;w[1]=head;w[2]=roll.shots;
    w[3]=s->jpg.size;w[4]=s->jpg.write_ticks;
    for(U i=0;i<8;i++)w[5+i]=s->tick[i];
    w[13]=s->first_write;w[14]=s->last_write;w[15]=s->closing;
    volatile U *stats=(volatile U*)&s->perf;
    for(U i=1;i<=16;i++)if(i!=8)w[15+i-(i>8)]=stats[i];
    /* Phase words 3 and 6 retain their low settings bytes. */
    w[98]|=(U)split143[oldest][3]<<16;
    w[101]|=(U)split143[oldest][4]<<16;
    w[99]=(w[99]&65535)|((U)worker145[oldest][0]<<16);
    w[114]=(w[114]&65535)|((U)worker145[oldest][1]<<16);
    w[116]=(w[116]&65535)|((U)worker145[oldest][2]<<16);
    w[117]=(w[117]&65535)|((U)worker145[oldest][3]<<16);
    w[127]=crc(0,(const void*)w,508);
#ifdef WAITDIAG
    wd_save(w);
#else
    const char *path="B:\\R129LOG.BIN";
    int fd=hp_open(path,1,0);
    if(fd<0)fd=hp_open(path,0x101,0);
    if(fd<0)return;
    int end=hp_seek(fd,0,2);
    if(end>=0)end=hp_seek(fd,0,1);
    if(end>=0 && end<=16384){
        int pos=end==16384?ring121*512:end&~511;
        if(hp_seek(fd,pos,0)>=0)hp_write(fd,(const void*)w,512);
    }
    hp_close(fd);
#endif
}
static SPEED volatile Shot *producer128(void){
    U i=oldest;
    for(U n=1;n<count && n<4 && flights[i].trace.finished;n++)i=(i+1)&3;
    return &flights[i];
}
SPEED U produce121(U a,U b,U c,U d){
    volatile Shot *sht=producer128();
    U k=sht->perf.parts;
    volatile Part *p=roll.status==ROLL_SAVING && k<12 ? &sht->trace.part[k]:0;
    if(p){
        if(!k){sht->trace.start=origin121=CLOCK121;notice121=event121=0;}
        p->signal=p->request=65535;
    }
    producer125=p?&sht->trace:0;
    sample121=p;
    U s=hp_time();
    U rc=FN(0x21926c,U,U,U,U,U)(a,b,c,d);
    sample121=0;producer125=0;
    if(p && rc==1)sht->trace.finished=CLOCK121;
    if(rc || k>=11)event121=notice121=0;
    if(roll.status==ROLL_SAVING){
        U duration=hp_time()-s;
        if(p){
            p->duration=elapsed121(duration);
            if(d>=0x10000 && !(d&3))p->bytes=*(U*)d;
        }
        sht->perf.prod+=duration;
        if(!k)sht->perf.first_part=duration;
        sht->perf.parts++;
    }
    return rc;
}
U receive121(U a,U b,U c){
    U s=hp_time();
    U rc=FN(0x4880,U,U,U,U)(a,b,c);
    if(roll.status==ROLL_SAVING)WR.perf.wait+=hp_time()-s;
    return rc;
}
U throttle121(U n){
    U s=hp_time();
    /* Yield one 240 Hz tick under queue pressure. Keep HP's limit and recheck. */
    U rc=FN(0x2ee8,U,U)(roll.status==ROLL_SAVING && n==10 ? 4 : n);
    if(roll.status==ROLL_SAVING)WR.perf.throttle+=hp_time()-s;
    return rc;
}
static SPEED void mark_write(U now){
    if(WR.jpg.size && now-WR.last_write>WR.perf.gap)WR.perf.gap=now-WR.last_write;
    WR.perf.writes++;
}
static SPEED int valid_film(Film *f){
    if(crc(0,f,sizeof(Film)-4)!=f->check||!valid(f->recipe,1)||!f->name[0]||f->name[15])return 0;
    for(U i=0;i<8;i++)if(f->fx[i]<-4||f->fx[i]>4)return 0;
    for(U i=0;i<15;i++)if(f->name[i]>126)return 0;
    return 1;
}
static SPEED void cache_bank(void){
    if(bank_ok)return;
    int fd=hp_open("B:\\FILMS.BIN",0,0);
    if(fd<0)return;
    int ok=hp_read(fd,bank+1,384)==384;
    if(hp_close(fd)||!ok)return;
    for(U i=1;i<=8;i++)if(!valid_film(&bank[i]))return;
    bank_ok=1;
}
SPEED void stage_recipe(int dir){
    if(!bank_ok || pass)return;
    U k=staged?staged-1:nav[6];
    k=dir>0?(k>=8?0:k+1):(k?k-1:8);
    staged=k+1;
    waiting=tails145=0;
}
EXT144 Film *menu_film(void){return staged?&bank[staged-1]:&film;}
static SPEED void apply_stage(void){
    if(staged){
        nav[6]=staged-1;
        film=bank[staged-1];
        staged=0;
    }
}
int load_card(U index){
    cache_bank();
    Film f;
    int fd=hp_open("B:\\FILMS.BIN",0,0);
    if(fd<0) return 0;
    int ok=hp_seek(fd,index*sizeof f,0)>=0 && hp_read(fd,&f,sizeof f)==sizeof f;
    if(hp_close(fd)||!ok||crc(0,&f,sizeof f-4)!=f.check||!valid(f.recipe,1)||!f.name[0]||f.name[15]) return 0;
    for(U i=0;i<8;i++)if(f.fx[i]<-4||f.fx[i]>4)return 0;
    for(U i=0;i<15;i++)if(f.name[i]>126)return 0;
    film=f;
    return 1;
}
/* 1 present and valid, 0 could not open, -1 bad contents. */
static int fetch(U slot) {
    int fd = hp_open(file[slot], 0, 0);
    if (fd < 0) { remember_io(fd); return 0; }
    Record *p = &slots[slot];
    /* v9.1 hardware appended a second sector to A. Read the final complete
     * sector, including when a driver forces appending after a seek. */
    int end=remember_io(hp_seek(fd,0,2));
    if(end==0) end=remember_io(hp_seek(fd,0,1));
    int ok=end>=512 && !(end&511) && remember_io(hp_seek(fd,end-512,0))>=0 &&
           remember_io(hp_read(fd,p,512))==512;
    int ended=hp_close(fd);
    if (ended) { remember_io(ended); return -1; }
    if (!ok || p->magic != MAGIC || !p->id ||
        (p->seq & 1) != slot || crc(0, p, 508) != p->checksum)
        return -1;
    Roll *r = &p->state;
    if (!r->status) return !r->active && !r->used && !r->frames ? 1 : -1;
    return valid(r->recipe,r->frames) && r->active<=1 && r->status==ROLL_READY ? 1:-1;
}
static int blocked(void) {
    roll.status = ROLL_CHECK;
    return 0;
}
static EXT144 void save148(Record *p){
    U *q=(U*)(p->spare+68);
    if(!q[0] && trace148[0]){
        for(U j=0;j<5;j++)q[j+1]=trace148[j];
        q[6]=0x38314145; /* EA18, absent third HP sample only */
    }
}
static int store(U seq, int create, int proof, const volatile Roll *next) {
    U slot = seq & 1;
    Record *p = &slots[slot];
    for (U i = 0; i < 512; i++) ((volatile B *)p)[i] = 0;
    p->magic = MAGIC;
    p->id = journal_id;
    p->seq = seq;
    p->state = *next;
    p->profile=film;
    p->spare[0]=(ring121+proof)&31;
    for(U k=0;k<3;k++)p->spare[1+k]=eye_stats147[k];
    extern void lv_copy140(U*);
    lv_copy140(&p->reserved[1]);
    p->reserved[3]|=((latched147&255)<<8)|((windows147&255)<<16)|(applied147<<24);
    extern void ccd_copy(U*);
    ccd_copy(&p->reserved[14]);
    p->reserved[0]=0x38335945; /* EY38 */
    for(U k=0;k<24;k++)((U*)(p->spare+4))[k]=eye138[k];
    save148(p);
    for(U k=0;k<8;k++)p->options[k]=opt[k];
    transfer_nav(p->navigation,1);
    sync_times(p,1);sync_stats(p,1);
    p->write_ticks=FRONT.jpg.write_ticks; p->bytes=FRONT.jpg.size;
    for(U i=0;i<8;i++) p->timing[i]=FRONT.tick[i];
    U sum = p->checksum = crc(0, p, 508);
    /* Reopen for writing, explicitly position at the last record. */
    int fd = hp_open(file[slot], create ? 0x101 : 1, 0);
    if (fd < 0) { remember_io(fd); roll_error=1; return blocked(); }
    int end=remember_io(hp_seek(fd,0,2));
    if(end==0) end=remember_io(hp_seek(fd,0,1));
    if(end<0 || (end&511) || (create ? end!=0 : end<512) ||
       remember_io(hp_seek(fd,create?0:end-512,0))<0) {
        hp_close(fd); roll_error=6; return blocked();
    }
    int ok = remember_io(hp_write(fd,p,512)) == 512;
    int close_result=hp_close(fd);
    if (!ok) { roll_error=2; return blocked(); }
    if (close_result) { remember_io(close_result); roll_error=3; return blocked(); }
    if (fetch(slot) != 1 || p->checksum != sum) {
        roll_error=4; return blocked();
    }
    head = seq;
    head_crc = sum;
    return 1;
}
static int persist(int proof, const volatile Roll *next) {
    U slot = head & 1;
    if (head == ~0u || !journal_id || fetch(slot) != 1 ||
        slots[slot].checksum != head_crc) {
        roll_error=5; return blocked();
    }
    return store(head + 1, 0, proof, next);
}

static __attribute__((noinline)) int commit(void){
    roll.mean=roll.mean?((3*roll.mean+FRONT.jpg.size))>>2:FRONT.jpg.size;
    roll.shots++;
    roll.used=(B)roll.shots;
    Roll saved=roll;
    saved.status=ROLL_READY;
    if(!persist(1,&saved))return 0;
    if(count==1)roll.status=ROLL_READY;
    return 1;
}
SPEED int roll_open(void) {
    if (opened) return roll.status != ROLL_CHECK || roll.active;
    cache_bank();
    int a = fetch(0), b = fetch(1);
    opened = 1;
    if (!a && !b) return 1;
    if (a==1 && b==0 && !slots[0].seq && !slots[0].state.status) return 1;
    if (a != 1 || b != 1 || slots[0].id != slots[1].id) {
        roll_error=5; opened=0; return 0;
    }
    U i = slots[1].seq > slots[0].seq;
    Record *p = &slots[i];
    if (p->seq - slots[!i].seq != 1) { roll_error=5; opened=0; return 0; }
    journal_id = p->id;
    head = p->seq;
    head_crc = p->checksum;
    roll = p->state;
    film=p->profile;
    ring121=p->stats.version==129?(p->spare[0]&31):0;
    for(U k=0;k<8;k++)opt[k]=p->options[k]<((const B[]){5,2,5,2,2,2,32,7})[k]?p->options[k]:0;
    transfer_nav(p->navigation,0);
    extern B nav[];
    roll.recipe&=~0xff00u;
    if(p->stats.version<119)nav[8]=nav[8]<=5?((const B[]){6,1,4,6,9,11})[nav[8]]:6;
    if(nav[8]>11)nav[8]=0;

    sync_times(p,0);sync_stats(p,0);FRONT.perf.version=129;
    FRONT.jpg.write_ticks=p->write_ticks;FRONT.jpg.size=p->bytes;
    for(U k=0;k<8;k++)FRONT.tick[k]=p->timing[k];
    film.name[15]=0;
    if (roll.active) CURRENT = roll.recipe;
    return 1;
}
int roll_load(U recipe, U frames) {
    if (!roll_open() || roll.status != ROLL_EMPTY || !valid(recipe, frames)) return 0;
    roll_error=0;
    /* Initialise empty records first. Never publish an active in-memory
     * roll to the capture path before the final metadata readback. */
    if (!journal_id) {
        int a=fetch(0);
        if (fetch(1) || a<0 || (a && (slots[0].seq || slots[0].state.status))) {
            roll_error=5; goto cancel;
        }
        journal_id = a ? slots[0].id : (FN(0x2f1c,U,void)() | 1);
        if ((!a && !store(0,1,0,&roll)) || !store(1,1,0,&roll)) goto cancel;
    }
    Roll next = {recipe,frames,0,1,ROLL_READY};
    if (!persist(0,&next)) goto cancel;
    roll=next;
    CURRENT = recipe;
    return 1;
cancel:
    opened=journal_id=head=head_crc=0;
    roll.recipe=roll.frames=roll.used=roll.active=roll.status=0;
    return 0;
}
int roll_mode(int on) {
    if (roll.status == ROLL_SAVING || roll.status == ROLL_EMPTY) return 0;
    if (roll.status == ROLL_CHECK) {
        if (on) return 0;
        roll.active = 0;
        return 1;
    }
    Roll next=roll;
    next.active=!!on;
    if (!persist(0,&next)) return 0;
    roll=next;
    if (on) CURRENT = roll.recipe;
    return 1;
}
int resume_recipe(U recipe){
    Roll next=roll;
    next.recipe=recipe;
    next.active=1;
    next.status=ROLL_READY;
    if(!persist(0,&next)) return 0;
    roll=next;
    CURRENT=recipe;
    return 1;
}
extern void finish_toggle(void);
/* Preserve the native caller's arguments and return values in every hook.
 * A generator registered on the ordinary StillS2 path owns this reservation. */
void roll_register(U generator, U callback) {
    if (roll.active && roll.status == ROLL_SAVING) {
        if (CAP.owner) CAP.error = 1;
        else {CAP.owner = generator;CAP.perf.registered=hp_time();}
    }
    FN(0x201c2c, void, U, U)(generator, callback);
}
SPEED U roll_begin(U writer, U manager, U *out, U p, U q, U r) {
    for(U i=0;i<4;i++){
        if(flights[i].owner && (U)out==flights[i].owner+0xa9c){writing=i;break;}
    }
    if(WR.owner && (U)out==WR.owner+0xa9c) WR.tick[5]=hp_time();
    U result = FN(0x1f31c8, U, U, U, U *, U, U, U)(writer, manager, out, p, q, r);
    if (WR.owner && (U)out == WR.owner + 0xa9c) {
        if (result || !*out || WR.token) WR.error = 1;
        else { WR.bound = manager; WR.token = *out; }
    }
    return result;
}
/* HP little-endian APP1 layout verified on HPIM4212..4215.
   Gather only the tag and rational, including across chunk boundaries.
   No JPEG changes or additional card I/O. */
static RAM U exif144[4][5];
static EXT144 void exposure144(const B *src,U off,U n,U ix){
    if(off>=1082 || n>0x2000000)return;
    U *v=exif144[ix];
    for(U k=0;k<2;k++){
        U lo=k?1074:470,hi=k?1082:482;
        if(off>=hi || off+n<=lo)continue;
        B *dst=(B*)v+(k?12:0);
        for(U j=off>lo?off:lo;j<hi && j<off+n;j++)dst[j-lo]=src[j-off];
    }
    if(off<1082 && off+n>=1082 && v[0]==0x0005829a && v[1]==1 &&
       v[2]==1062 && v[4]==100000 && v[3] && v[3]<=0xffffff)
        flights[ix].trace.phase[5]|=v[3]<<8;
}
U roll_write(U m, U t, const B *p, U n) {
    U before=hp_time();
    U result = FN(0x1d53a4, U, U, U, const B *, U)(m, t, p, n);
    if (WR.token && t == WR.token && m == WR.bound && !WR.error) {
        if (result || n > 0x2000000 - WR.jpg.size || WR.closed ||
            (!WR.jpg.size && (n < 2 || p[0] != 255 || p[1] != 216))) WR.error = 1;
        else {
            if(WR.jpg.size<1082)exposure144(p,WR.jpg.size,n,writing);
            mark_write(before);
            if(!WR.jpg.size)WR.first_write=before;
            WR.last_write=hp_time();
            WR.jpg.write_ticks+=WR.last_write-before;
            WR.jpg.size += n;
        }
    }
    return result;
}
/* At this BL R1 still points at FileManager's live slot (stride 16). */
int roll_close(U fd, const U *slot) {
    int matched = WR.token && slot[3] == WR.token;
    if(matched)WR.closing=hp_time();
    int result = FN(0x16008, int, U)(fd);
    if (matched) {
        if (result || WR.closed) WR.error = 1;
        WR.tick[6]=hp_time();
        WR.closed = 1;
    }
    return result;
}
__attribute__((section(".nav"))) int roll_rename(U from, U to) {
    int result = FN(0x160a8, int, U, U)(from, to);
    if (result && WR.token && to == WR.token + 0x14) WR.error = 1;
    return result;
}
U roll_finish(U m, U t, U p, U q, U r) {
    U result = FN(0x1d01b4, U, U, U, U, U, U)(m, t, p, q, r);
    if (WR.token && t == WR.token && m == WR.bound && !WR.error) {
        /* HP has released its lock but the caller still owns this object.
         * Query uses a 256-byte path. Keep it separate from the journal. */
        char path[256];
        U size = 0;
        if (!result && WR.closed && WR.jpg.size >= 4 &&
            !FN(0x1d2b2c, U, U, U, char *, U, U *)(m,t,path,0,&size) && size == WR.jpg.size) {
            for (U i = 0; i < 40; i++) {
                if (!path[i]) { WR.final = 1; break; }
            }
        }
    }
    return result;
}

static SPEED void complete120(U app,U code){
    FRONT.tick[7]=hp_time();
    if(count==1){CAP.tick[3]=exposure;CAP.tick[4]=painted;}
    if(code!=0x4000c000 || FRONT.error || !FRONT.final){
        blocked();waiting=pass=staged=tails145=0;return;
    }
    /* Keep verified journal commit before reusing a freed slot. */
    if(count==1)apply_stage();
    if(!commit()){blocked();waiting=pass=staged=tails145=0;return;}
    FRONT.trace.phase[20]=CLOCK121;
    log121();
    ring121=(ring121+1)&31;
    FRONT.owner=FRONT.token=0;
    freed146=count==4;
    if(--count){
        previous_commit=hp_time()-FRONT.tick[7];
        oldest=(oldest+1)&3;
        if(!WR.owner)writing=oldest; /* retain second owner even before its FileManager open */
        if(waiting==1 && available127())dispatch(app);
        roll.status=ROLL_SAVING;
        return;
    }
    previous_commit=hp_time()-FRONT.tick[7];
    finish_toggle();
    /* Keep an already posted S2 ahead of any counter window. */
    if(waiting!=2)dispatch(app);
#ifdef WAITDIAG
    wd_flush();
#endif
    if(roll.active && !waiting)analog_feedback();
}
/* Runs after dequeue and before HP takes the UI lock. No card calls from a
 * key callback or FileManager lock. Never swallow a key-up or HP error. */
SPEED void roll_dequeue(U app, U *event) {
    FN(0x1bd420, void, U, U *)(app, event);
    /* Camera Mode Btn (59), both edges. Do not wake the mode picker. */
    extern void instant141(U*);
    instant141(event);
    extern void movie132(U*);
    if((event[0]&~0x08000000u)==0x2000002e){movie132(event);return;}
    int native=follow(app,event);
    U code = event[0];
    if (!opened && (code == 0x10000010 || code == 0x10000020)) roll_open();
    if (roll.active) {
        int ready = roll.status == ROLL_READY || native;
        if (code == 0x28000001 || code == 0x28000002) CURRENT = roll.recipe;

        if (code == 0x28000002 && !ready) event[0] = 0;
        /* v12.8 camera crash. Restore the pre-v12.8 BurstS2 block.
           Never translate burst payloads into a synthetic still. */
        if (code == 0x10000040) {
            if (ready) start_shot();
            if (!ready) event[0] = 0;
        } else if (code == 0x10000041 || (code == 0x10000042 && !ready) ||
                   code - 0x10000045u <= 4) {
            event[0] = 0;
        } else if (roll.status == ROLL_SAVING &&
                   (code == 0x4000c000 || code == 0x4000b000 || code == 0x4000d000) &&
                   count && (FRONT.token ? event[1] == FRONT.token : FRONT.owner != 0)) {
            complete120(app,code);
        }
    }
    analog_ui_event(event);
    /* Registration may follow a tap. Retry on the UI task, never from
       the JPEG producer or a FileManager callback. */
    if(waiting==1 && ((armed && available127()) ||
       (!count && roll.status==ROLL_READY)))dispatch(app);
}

/* Only HP's 5 MP planar frame with alternating Cb/Cr rows. */
/* Only the left strip is modified. Gain is zero beyond x=448. */
__attribute__((noinline,section(".review154"))) static void leak_only(B *l,B *v){
    for(int y=0;y<1952;y++,l+=2592,v+=5184){
        for(int x=0;x<=448;x++){
            int f=(512-x)*(512-x)>>12;
            l[x]+=((255-l[x])*f)>>7;
            v[x]+=((255-v[x])*f)>>8;
        }
    }
}
static const B squares125[13] __attribute__((section(".sq125")))={0,1,4,9,16,25,36,49,64,81,100,121,144};
static SPEED void halo125(B *l,B *v){
    if(*l<=236 || (l[-8]>236 && l[8]>236 && l[-20736]>236 && l[20736]>236))return;
    l-=11*2592;v-=11*5184;
    for(int j=-11;j<=11;j++,l+=2592,v+=5184){
        int z=144-squares125[j<0?-j:j];
        for(int i=-11;i<=11;i++){
            int w=z-squares125[i<0?-i:i];
            if(w>0 && l[i]<220)v[i]+=((255-v[i])*w)>>11;
        }
    }
}
static SPEED void chrome125(B *l,B *u){
    for(int y=0;y<1952;y++,u+=5184,l+=2592){
        B *v=u+2592;
        for(int x=0;x<2592;x++){
            int a=u[x]-128,b=v[x]-128;
            if(a*a+b*b>1600)l[x]-=l[x]>>3;
        }
    }
}
static SPEED void sparse125(B *l,B *v){
    for(int y=16;y<1936;y+=8){
        B *row=l+y*2592,*red=v+y*5184;
        for(int x=16;x<2576;x+=8)if(row[x]>236)halo125(row+x,red+x);
    }
}
void spatial10(U *p){
    if(!roll.active)return;
    int chrome=film.fx[5],halo=film.fx[6],flags=film.fx[7],border=flags&1;
    if(p[5]!=2592||p[6]!=1952||p[3]!=(2592u|(5184u<<16))||
       (p[4]&65535)!=5184||!p[0]||!p[1]||p[2]!=p[1]+2592||p[0]>0xffb2cbff||p[1]>0xff6597ff)return;
    extern void sample_y(B*,U,U);
    if(opt[1])sample_y((B*)p[0],2592,1952);
    extern B nav[];
    if(!opt[4]||!(chrome|halo|flags)||(film.name[0]&&nav[8]==1))return;
    if((roll.recipe&255)==5){chrome=halo=0;flags&=~2;}
    if(!(chrome|halo|flags))return;
    if(!flags && !chrome)return sparse125((B*)p[0],(B*)p[2]);
    if(!flags && !halo)return chrome125((B*)p[0],(B*)p[1]);
    if(!chrome&&!halo && flags==2)return leak_only((B*)p[0],(B*)p[2]);
    if(!chrome&&!halo && flags==4){
        extern void clarity(B*);
        clarity((B*)p[0]);
        return;
    }
    for(int y=0;y<1952;y++){
        B *l=(B*)p[0]+y*2592,*u=(B*)p[1]+y*5184,*v=u+2592;
        for(int x=0;x<2592;x++){
            if(!chrome&&!halo && flags==1 && x==28 && y>=28 && y<1924)x=2564;
            if(border && (y<28||y>=1924||x<28||x>=2564)){
                l[x]=16;u[x]=v[x]=128;continue;
            }
            if((flags&4) && x>12 && x<2579 && y>12 && y<1939){
                int avg=(l[x-12]+l[x+12]+l[x-31104]+l[x+31104])>>2;
                int t=l[x]+(((int)l[x]-avg)>>2);
                l[x]=t<0?0:t>255?255:t;
            }
            if((flags&2) && x<512){
                int f=(512-x)*(512-x)>>12;
                l[x]+=((255-l[x])*f)>>7;
                v[x]+=((255-v[x])*f)>>8;
            }
            if(chrome){
                int a=u[x]-128,b=v[x]-128;
                int sat=a*a+b*b;
                if(sat>1600) l[x]-=l[x]>>3;
            }
            if(halo && !(x&7) && !(y&7) && x>=16 && x<2576 && y>=16 && y<1936 && l[x]>236){
                halo125(l+x,v+x);
            }
        }
    }
}

/* Six one-based menu rows in ASCII. Reject actions and duplicate entries. */
__attribute__((section(".fav"))) void read_favorites(B *rows){
    B data[13];
    int fd=hp_open("B:\\FAV6.TXT",0,0);
    if(fd<0)return;
    int n=hp_read(fd,data,13);
    if(hp_close(fd)||n<12)return;
    U seen=0;
    for(U i=0;i<6;i++){
        U a=data[2*i]-48,b=data[2*i+1]-48;
        U k=a*10+b-1;
        if(a>2||b>9||k==6||k>=28||(k>=9&&k<=13)||(seen&(1u<<k)))return;
        seen|=1u<<k;data[i]=k-(k>6);
    }
    for(U i=0;i<6;i++)rows[i]=data[i];
}


/* Separate timings for the HP preview callback and optional 0x980 path.
 * Store ticks+1 per halfword, zero means absent. */
static RAM U preview_start127;
SPEED void preview127(U k){
    U now=CLOCK121;
    if(!k){preview_start127=now;return;}
    if(!count)return;
    volatile Trace *t=&producer128()->trace;
    U dt=now-preview_start127;
    if(dt>65534)dt=65534;
    t->phase[23]|=(dt+1)<<(k==1?0:16);
}

/* Match copied descriptors by the exact graphic payload as well as geometry.
 * Non-bitmap fallback calls must bypass this check before dereferencing. */
SPEED int stock_af128(const U *p){
    if(!p || ((U)p&3))return 0;
    const U *base;
    if(p[0]==0x00110811)base=(const U*)(E+0x15f3b8);
    else if(p[0]==0x000b0811)base=(const U*)(E+0x1612a8);
    else return 0;
    if((p[1]&65535)!=28)return 0;
    for(U i=0;i<6;i++)if(p[3]==base[4*i+3])return 1;
    return 0;
}

int busy129(void){
    return roll.active && roll.status==ROLL_SAVING && !available127();
}

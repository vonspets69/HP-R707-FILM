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
    U magic, seq, id;
    Roll state;
    Film profile;
    U timing[8];
    B options[8]; U write_ticks,bytes; B navigation[64],spare[320];
    U checksum;
} Record;
_Static_assert(sizeof(Record) == 512, "journal sector");
/* Released sound data. Do not assign the linker any bytes in this range. */
#define slots ((Record *)(E + 0x142518))

volatile Roll roll;

static U opened, journal_id, head, head_crc;
static Proof jpg;
extern void transfer_nav(B*,U);
static volatile U owner, token, bound, error, closed, final;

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
extern U exposure,painted;
extern Film film;
/* Only the latest two sectors are retained. The writer timestamps are
 * copied at JPEG completion, never written to a separate file. */
extern volatile U tick[8];
int load_card(U index){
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
    if(end>=0) end=remember_io(hp_seek(fd,0,1));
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
static int store(U seq, int create, int proof, const volatile Roll *next) {
    U slot = seq & 1;
    Record *p = &slots[slot];
    for (U i = 0; i < 512; i++) ((volatile B *)p)[i] = 0;
    p->magic = MAGIC;
    p->id = journal_id;
    p->seq = seq;
    p->state = *next;
    p->profile=film;
    for(U k=0;k<8;k++)p->options[k]=opt[k];
    transfer_nav(p->navigation,1);
    p->write_ticks=jpg.write_ticks; p->bytes=jpg.size;
    for(U i=0;i<8;i++) p->timing[i]=tick[i];
    U sum = p->checksum = crc(0, p, 508);
    /* Reopen for writing, explicitly position at the last record. */
    int fd = hp_open(file[slot], create ? 0x101 : 1, 0);
    if (fd < 0) { remember_io(fd); roll_error=1; return blocked(); }
    int end=remember_io(hp_seek(fd,0,2));
    if(end>=0) end=remember_io(hp_seek(fd,0,1));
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
static int checkpoint(int proof) { return persist(proof,&roll); }
U remaining=~0u;
static void estimate(void){
    U bytes=0, size=roll.mean, count=0;
    remaining=~0u;
    if(!size || FN(0x1d21ac,int,U,U*,U)(bound,&bytes,0)) return;
    for(int i=31;i>=0;i--){
        if((bytes>>i)>=size){bytes-=size<<i;count|=1u<<i;}
    }
    remaining=count;
}
static int commit(void){
    roll.mean=roll.mean?((3*roll.mean+jpg.size))>>2:jpg.size;
    roll.shots++;
    roll.used=(B)roll.shots;
    roll.status=ROLL_READY;
    estimate();
    return checkpoint(0);
}
int roll_open(void) {
    if (opened) return roll.status != ROLL_CHECK || roll.active;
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
    for(U k=0;k<8;k++)opt[k]=p->options[k]<((const B[]){5,2,5,2,2,2,31,7})[k]?p->options[k]:0;
    transfer_nav(p->navigation,0);
    jpg.write_ticks=p->write_ticks;jpg.size=p->bytes;
    for(U k=0;k<8;k++)tick[k]=p->timing[k];
    film.name[15]=0;
    if (roll.active) CURRENT = roll.recipe;
    estimate();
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
    remaining=~0u;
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
__attribute__((section(".nav"))) void roll_register(U generator, U callback) {
    if (roll.active && roll.status == ROLL_SAVING) {
        if (owner) error = 1;
        else owner = generator;
    }
    FN(0x201c2c, void, U, U)(generator, callback);
}
U roll_begin(U writer, U manager, U *out, U p, U q, U r) {
    if(owner && (U)out==owner+0xa9c) tick[5]=hp_time();
    U result = FN(0x1f31c8, U, U, U, U *, U, U, U)(writer, manager, out, p, q, r);
    if (owner && (U)out == owner + 0xa9c) {
        if (result || !*out || token) error = 1;
        else { bound = manager; token = *out; }
    }
    return result;
}
U roll_write(U m, U t, const B *p, U n) {
    U before=hp_time();
    U result = FN(0x1d53a4, U, U, U, const B *, U)(m, t, p, n);
    if (token && t == token && m == bound && !error) {
        if (result || n > 0x2000000 - jpg.size || closed ||
            (!jpg.size && (n < 2 || p[0] != 255 || p[1] != 216))) error = 1;
        else {
            jpg.write_ticks+=hp_time()-before;
            jpg.size += n;
        }
    }
    return result;
}
/* At this BL R1 still points at FileManager's live slot (stride 16). */
int roll_close(U fd, const U *slot) {
    int matched = token && slot[3] == token;
    int result = FN(0x16008, int, U)(fd);
    if (matched) {
        if (result || closed) error = 1;
        tick[6]=hp_time();
        closed = 1;
    }
    return result;
}
__attribute__((section(".nav"))) int roll_rename(U from, U to) {
    int result = FN(0x160a8, int, U, U)(from, to);
    if (result && token && to == token + 0x14) error = 1;
    return result;
}
U roll_finish(U m, U t, U p, U q, U r) {
    U result = FN(0x1d01b4, U, U, U, U, U, U)(m, t, p, q, r);
    if (token && t == token && m == bound && !error) {
        /* HP has released its lock but the caller still owns this object.
         * Query uses a 256-byte path. Keep it separate from the journal. */
        char path[256];
        U size = 0;
        if (!result && closed && jpg.size >= 4 &&
            !FN(0x1d2b2c, U, U, U, char *, U, U *)(m,t,path,0,&size) && size == jpg.size) {
            for (U i = 0; i < 40; i++) {
                if (!path[i]) { final = 1; break; }
            }
        }
    }
    return result;
}

/* Runs after dequeue and before HP takes the UI lock. No card calls from a
 * key callback or FileManager lock. Never swallow a key-up or HP error. */
void roll_dequeue(U app, U *event) {
    FN(0x1bd420, void, U, U *)(app, event);
    U code = event[0];
    if (!opened && (code == 0x10000010 || code == 0x10000020)) roll_open();
    if (roll.active) {
        int ready = roll.status == ROLL_READY;
        if (code == 0x28000001 || code == 0x28000002) CURRENT = roll.recipe;
        if(code==0x28000002 && ready) tick[1]=hp_time();
        if (code == 0x28000002 && !ready) event[0] = 0;
        if (code == 0x10000040) {
            if (ready) {
                exposure=painted=0;
                tick[2]=hp_time();
                tick[0]=hp_ticks(1000);
                tick[5]=tick[6]=0;
                owner = token = bound = error = closed = final = 0;
                jpg.size = jpg.write_ticks = 0;
                CURRENT = roll.recipe;
                roll.status = ROLL_SAVING;
            }
            if (!ready) event[0] = 0;
        } else if (code == 0x10000041 || (code == 0x10000042 && !ready) ||
                   code - 0x10000045u <= 4) {
            event[0] = 0;
        } else if (roll.status == ROLL_SAVING &&
                   (code == 0x4000c000 || code == 0x4000b000 || code == 0x4000d000) &&
                   (token ? event[1] == token : owner != 0)) {
            tick[7]=hp_time();
            tick[3]=exposure;
            tick[4]=painted;
            if (code != 0x4000c000 || error || !final || !commit())
                blocked();
            owner=token=0;
            finish_toggle();
            if(roll.active) analog_feedback();
        }
    }
    analog_ui_event(event);
}

/* Only HP's 5 MP planar frame with alternating Cb/Cr rows. */
/* Only the left strip is modified. Gain is zero beyond x=448. */
__attribute__((noinline,section(".fav"))) static void leak_only(B *l,B *v){
    for(int y=0;y<1952;y++,l+=2592,v+=5184){
        for(int x=0;x<=448;x++){
            int f=(512-x)*(512-x)>>12;
            l[x]+=((255-l[x])*f)>>7;
            v[x]+=((255-v[x])*f)>>8;
        }
    }
}
void spatial10(U *p){
    if(!roll.active)return;
    int chrome=film.fx[5],halo=film.fx[6],flags=film.fx[7],border=flags&1;
    if(p[5]!=2592||p[6]!=1952||p[3]!=(2592u|(5184u<<16))||
       (p[4]&65535)!=5184||!p[0]||!p[1]||p[2]!=p[1]+2592||p[0]>0xffb2cbff||p[1]>0xff6597ff)return;
    extern void sample_y(B*,U,U);
    if(opt[1])sample_y((B*)p[0],2592,1952);
    if(!opt[4]||!(chrome|halo|flags))return;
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
                if(l[x-8]>236 && l[x+8]>236 && l[x-20736]>236 && l[x+20736]>236)continue;
                for(int j=-12;j<=12;j++) for(int i=-12;i<=12;i++){
                    int z=144-i*i-j*j;
                    if(z>0 && l[x+i+j*2592]<220){
                        B *red=v+x+i+j*5184;
                        *red+=((255-*red)*z)>>11;
                    }
                }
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
        if(a>2||b>9||k>=28||(k>=9&&k<=13)||(seen&(1u<<k)))return;
        seen|=1u<<k;data[i]=k;
    }
    for(U i=0;i<6;i++)rows[i]=data[i];
}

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
    U size, crc;
    char name[40];
} Proof;
typedef struct {
    U magic, seq, id;
    Roll state;
    Proof proof;
    B spare[440];
    U checksum;
} Record;
_Static_assert(sizeof(Record) == 512, "journal sector");
/* Released sound data. Do not assign the linker any bytes in this range. */
#define slots ((Record *)(E + 0x142518))

volatile Roll roll;
static U opened, journal_id, head, head_crc;
static Proof jpg;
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
static int eof(Stream *f) {
    B b;
    return !fread(&b, 1, 1, f) && (f[3] & 0x0c000000) == 0x04000000;
}
static int valid(U r, U n) {
    return (n == 12 || n == 24) && (r & 255) - 3 <= 12 &&
           ((r >> 8) & 255) <= 2 && ((r >> 16) & 255) <= 2 &&
           !(r & 0xa0000000) && ((r >> 24) & 3) < 3 && ((r >> 26) & 3) < 3;
}
/* Never resume a failed v9.1 activation on upgrade. */
static const char file[2][16] = {"B:\\R93FILMA.DAT", "B:\\R93FILMB.DAT"};
unsigned char roll_error;
static U io_result,io_errno;
static int remember_io(int rc) {
    io_result=rc;
    io_errno=0;
    if(rc<0) {
        U *p=FN(0x15924,U*,void)();
        if(p) io_errno=*p;
    }
    return rc;
}
/* 48 ASCII bytes per event, bounded to 1024 lines. Only from the UI
 * thread AFTER closing the journal. No image identifiers or contents. */
extern U hp_time(void);
extern U hp_ticks(U);
extern U exposure, painted;
void roll_trace(const char *tag,U a,U b) {
    const char *path="B:\\R93LOG.TXT";
    U stamp=hp_time();
    char row[48];
    int fd=hp_open(path,0,0);
    int existing=fd>=0;
    if(existing) {
        int n=hp_read(fd,row,4);
        if(hp_close(fd) || n!=4 || row[0]!='R' || row[1]!='9' || row[2]!='3' || row[3]!=' ') return;
    }
    fd=hp_open(path,existing?1:0x101,0);
    if(fd<0) return;
    int end=hp_seek(fd,0,2);
    if(end>=0) end=hp_seek(fd,0,1);
    if(end>=0 && end<48*1024 && (!existing || end>0) && (existing || end==0)) {
        U fields[]={stamp, (roll.status<<24)|(roll.active<<16)|(roll.frames<<8)|roll.used, a,b};
        row[0]='R'; row[1]='9'; row[2]='3'; row[3]=' ';
        for(U i=0;i<4;i++){
            row[4+i]=tag[i];
            row[8+9*i]=' ';
            U v=fields[i];
            for(U k=0;k<8;k++,v>>=4) row[16+9*i-k]="0123456789ABCDEF"[v&15];
        }
        row[44]=row[45]=' '; row[46]='\r'; row[47]='\n';
        hp_write(fd,row,48);
    }
    hp_close(fd);
}
void roll_menu_trace(void) {
    static const char tags[][5]={"MODE","OPEN","WRIT","CLOS","VRFY","PAIR","SEEK"};
    roll_trace(tags[roll_error<=6?roll_error:0],io_result,io_errno);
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
    return valid(r->recipe, r->frames) && r->active <= 1 &&
           r->used <= r->frames && (r->status == ROLL_END) == (r->used == r->frames) &&
           r->status <= ROLL_END && (r->status != ROLL_SAVING || r->active) ? 1 : -1;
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
    if (proof) {
        p->proof.size = jpg.size;
        p->proof.crc = jpg.crc;
        for (U i = 0; i < sizeof jpg.name; i++) p->proof.name[i] = jpg.name[i];
    }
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
        slots[slot].checksum != head_crc || fetch(!slot) != 1 ||
        slots[!slot].seq != head - 1 || slots[!slot].id != journal_id) {
        roll_error=5; return blocked();
    }
    return store(head + 1, 0, proof, next);
}
static int checkpoint(int proof) { return persist(proof,&roll); }
static int picture(int recovery) {
    /* Exact output from the bound writer, including SOI, every APP block
     * and the final scan. Read-only and bounded even on corrupt media. */
    const char *prefix = "B:\\DCIM\\";
    for (U i = 0; prefix[i]; i++) if (jpg.name[i] != prefix[i]) return 0;
    if (jpg.name[39] || jpg.size < 4 || jpg.size > 0x2000000) return 0;
    /* Normal close already checked the writer, final name and byte count.
     * Only replay of a journal proof needs a complete second CRC pass. */
    if (!recovery) return 1;
    Stream *f = fopen(jpg.name, "rb");
    if (!f) return 0;
    U remaining = jpg.size, hash = 0;
    while (remaining) {
        U n = remaining > 1024 ? 1024 : remaining;
        if (fread(slots, 1, n, f) != n) break;
        hash = crc(hash, slots, n);
        remaining -= n;
    }
    int ok = !remaining && hash == jpg.crc && eof(f);
    return !fclose(f) && ok;
}
static int commit(int recovery) {
    if (!picture(recovery)) return blocked();
    roll.used++;
    roll.status = roll.used == roll.frames ? ROLL_END : ROLL_READY;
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
    if (roll.active) CURRENT = roll.recipe;
    if (roll.status != ROLL_SAVING) return 1;
    /* Without a complete proof, never infer success from the latest JPEG. */
    jpg.size = p->proof.size;
    jpg.crc = p->proof.crc;
    for (U k = 0; k < sizeof jpg.name; k++) jpg.name[k] = p->proof.name[k];
    return commit(1);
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
int roll_rewind(void) {
    if (!journal_id || roll.status == ROLL_SAVING) return 0;
    Roll next={0};
    if (!persist(0,&next)) return 0;
    roll=next;
    return 1;
}

/* Preserve the native caller's arguments and return values in every hook.
 * A generator registered on the ordinary StillS2 path owns this reservation. */
void roll_register(U generator, U callback) {
    if (roll.active && roll.status == ROLL_SAVING) {
        if (owner) error = 1;
        else owner = generator;
    }
    FN(0x201c2c, void, U, U)(generator, callback);
}
U roll_begin(U writer, U manager, U *out, U p, U q, U r) {
    U result = FN(0x1f31c8, U, U, U, U *, U, U, U)(writer, manager, out, p, q, r);
    if (owner && (U)out == owner + 0xa9c) {
        if (result || !*out || token) error = 1;
        else { bound = manager; token = *out; }
    }
    return result;
}
U roll_write(U m, U t, const B *p, U n) {
    U result = FN(0x1d53a4, U, U, U, const B *, U)(m, t, p, n);
    if (token && t == token && m == bound && !error) {
        if (result || n > 0x2000000 - jpg.size || closed ||
            (!jpg.size && (n < 2 || p[0] != 255 || p[1] != 216))) error = 1;
        else {
            jpg.crc = crc(jpg.crc, p, n);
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
        closed = 1;
    }
    return result;
}
int roll_rename(U from, U to) {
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
            for (U i = 0; i < sizeof jpg.name; i++) {
                jpg.name[i] = path[i];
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
        int ready = roll.status == ROLL_READY && roll.used < roll.frames;
        if (code == 0x28000001 || code == 0x28000002) CURRENT = roll.recipe;
        if (code == 0x28000002 && !ready) event[0] = 0;
        if (code == 0x10000040) {
            if (ready) {
                exposure=painted=0;
                owner = token = bound = error = closed = final = 0;
                jpg.size = jpg.crc = 0;
                CURRENT = roll.recipe;
                roll.status = ROLL_SAVING;
                ready = checkpoint(0);
                roll_trace("SHOT",hp_ticks(1000),roll_error);
            }
            if (!ready) event[0] = 0;
        } else if (code == 0x10000041 || (code == 0x10000042 && !ready) ||
                   code - 0x10000045u <= 4) {
            event[0] = 0;
        } else if (roll.status == ROLL_SAVING &&
                   (code == 0x4000c000 || code == 0x4000b000 || code == 0x4000d000) &&
                   (token ? event[1] == token : owner != 0)) {
            U done=hp_time();
            if (code != 0x4000c000 || error || !final || !checkpoint(1) || !commit(0))
                blocked();
            if(exposure) roll_trace("TIME",exposure,painted);
            roll_trace("JPEG",done,(roll_error<<24)|(error<<16)|(closed<<8)|final);
            owner = token = 0;
            analog_feedback();
        }
    }
    analog_ui_event(event);
}

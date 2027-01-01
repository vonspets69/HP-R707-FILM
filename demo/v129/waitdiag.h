/* WAITDIAG only. Producer and UI own disjoint ranges. Neither writes
   to storage from the wait hook. A tick key is local to one batch. */
#define WD __attribute__((section(".reviewwd"),noinline))
#define WD_DATA __attribute__((section(".reviewwddata")))
typedef struct {U key,start,end,tag;} Interval;
typedef struct {U magic,hz,n,lost;Interval v[62];U last_seq,last_tick,reserved,checksum;} WaitPage;
_Static_assert(sizeof(WaitPage)==1024,"two sectors");
static WD_DATA Interval requests146[48];
static WD_DATA struct {
    WaitPage page;
    U rows[5][128],pos[5],used;
    volatile U jpeg,overflow;
    U requests,active;
} diag;
static WD_DATA volatile U wd_input[16],wd_seen;
static WD_DATA U wd_read;
static WD void wd_input_edge(void){
    U n=wd_seen;
    wd_input[n&15]=*(volatile U*)0x08348db8u;
    wd_seen=n+1;
}
/* HP can coalesce edges. Pair only a unique observation. */
static WD void wd_dequeue(U now){
    U n=wd_seen;
    U delta=n-wd_read;
    if(delta>16){diag.page.lost+=delta-16;wd_read=n-16;}
    while(wd_read!=n){
        U t=wd_input[wd_read++&15];
        if(diag.requests==48){diag.page.lost++;continue;}
        Interval *p=&requests146[diag.requests++];
        p->key=now;p->start=t;p->end=delta==1?now:0;p->tag=delta==1?6:7;
    }
}
static WD volatile Interval *wd_part(volatile Part *part,U tick){
    /* Snapshot the owner by the part address, not the current writer. */
    for(U i=0;i<4;i++){
        volatile Shot *s=&flights[i];
        U off=(U)part-(U)s->trace.part;
        if(off>=sizeof(s->trace.part))continue;
        if(diag.jpeg>=48){diag.overflow++;return 0;}
        volatile Interval *p=&diag.page.v[diag.jpeg++];
        p->key=s->tick[1];p->start=tick;p->end=0;
        U k=off/sizeof(Part);
        p->tag=1|(k<<8);
        if(k<3)p->tag|=(U)split143[i][k]<<16;
        return p;
    }
    diag.overflow++;
    return 0;
}
static WD void wd_end(U why,U now){
    if(!diag.active)return;
    Interval *p=&requests146[diag.active-48];
    p->end=now;p->tag=why;
    diag.active=0;
}
static WD void wd_begin(U now){
    wd_end(5,now);
    if(diag.requests>=48){diag.page.lost++;return;}
    diag.active=48+diag.requests++;
    Interval *p=&requests146[diag.active-48];
    p->key=CAP.tick[1];p->start=now;p->end=0;p->tag=2;
}
static WD void wd_save(volatile U *w){
    U n=diag.used;
    if(n>=5){diag.page.lost++;return;}
    for(U i=0;i<128;i++)diag.rows[n][i]=w[i];
    diag.pos[n]=ring121;diag.used=n+1;
    diag.page.hz=w[5];diag.page.last_seq=w[1];diag.page.last_tick=w[6];
}
static WD void wd_write(const char *path,const void *data,U size,U slot){
    int fd=hp_open(path,1,0);
    if(fd<0)fd=hp_open(path,0x101,0);
    if(fd<0)return;
    if(hp_seek(fd,0,2)>=0){
        int end=hp_seek(fd,0,1);
        if(end>=0 && (U)end<=32*size){
            U pos=(U)end==32*size?slot*size:(U)end&~(size-1);
            if(hp_seek(fd,pos,0)>=0)hp_write(fd,data,size);
        }
    }
    hp_close(fd);
}
static WD void wd_flush(void){
    if(count || waiting || pass || !diag.used)return;
    wd_end(3,hp_time());
    for(U j=0;j<diag.used;j++)wd_write("B:\\R129LOG.BIN",diag.rows[j],512,diag.pos[j]);
    WaitPage *p=&diag.page;
    p->magic=0x34314457;p->lost+=diag.overflow;
    U slot=diag.pos[diag.used-1];
    p->n=diag.jpeg;
    for(U j=0;j<diag.requests;j++){
        if(p->n==62){
            p->checksum=crc(0,p,1020);
            wd_write("B:\\R141WAIT.BIN",p,1024,(slot+16)&31);
            p->n=p->lost=0;
        }
        volatile U *to=(volatile U*)&p->v[p->n++];
        volatile U *from=(volatile U*)&requests146[j];
        for(U k=0;k<4;k++)to[k]=from[k];
    }
    p->checksum=crc(0,p,1020);
    wd_write("B:\\R141WAIT.BIN",p,1024,diag.pos[diag.used-1]);
    diag.used=diag.jpeg=diag.requests=diag.overflow=p->lost=0;
}

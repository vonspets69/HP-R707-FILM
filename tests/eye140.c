/* Offline candidate, no motor or HP task calls. Caller must hold a
   verified readable frame for the duration of this synchronous call. */
/* Select the first luminance byte once, without repacking frames. */
#define LUMA_OFFSET 0
#define UYVY 0x59565955u
#define YUYV 0x56595559u
#include "joint134.c"
typedef struct {
 const B *pixels;
 U bytes,width,height,pitch,format,stamp,now,id,idle,flags,kind,offset;
} Input;
typedef struct {Joint tracker; U last,sequence,valid,format;} Session;
typedef struct {U x,y,w,h;} Area;
#define LANE_CODE
#include "../demo/v129/lane144.h"
int eye140(Session *s,const Input *f,Area *out){
 Joint *t=&s->tracker;
 if(!f || !f->idle || !f->pixels || f->width!=320 || f->height!=240 ||
    f->pitch!=640 || (f->format!=UYVY && f->format!=YUYV) || f->bytes<153600 ||
    f->bytes>153692 || f->flags!=256 || f->kind!=1 || f->offset ||
    ((U)f->pixels&3) ||
    (U)f->pixels>0xfffda800u || f->now-f->stamp>48){
    s->valid=0;
    joint134(t,0,0,0,0);
    return 0;
 }
 if(s->valid){
    U dt=f->stamp-s->last;
    if(f->id==s->sequence || dt<48 || dt>0x7fffffffu)return 0;
    if(dt>96 || s->format!=f->format)joint134(t,0,0,0,0);
 }
 s->last=f->stamp;s->sequence=f->id;s->valid=1;
 s->format=f->format;
 joint134(t,f->pixels+(f->format==UYVY),f->stamp,1,0);
 int x=t->xy[0],y=t->xy[1];
 if(!out || !t->locked || t->miss || !t->sharp || t->tracked!=f->stamp ||
    x<12 || y<12 || x>308 || y>228)return 0;
 /* Do not replace a custom HP crop with an unrelated target. Only
    accept an explicit full-frame coordinate system or a containing ROI. */
 U left=(x-12)&~1,top=(y-12)&~1;
 if(out->x>left || out->y>top || out->w>320-out->x || out->h>240-out->y ||
    left+24>out->x+out->w || top+24>out->y+out->h)return 0;
 out->x=left;out->y=top;out->w=out->h=24;
 return 1;
}

#include "../demo/v129/alt145.h"

/* Offline bridge from the synchronous LV45 slot word to the tracker.
   Caller must pass the word for this exact buffer, never a saved DAT
   word for a new frame. Disagreement or stale data clears the lock. */
int eye145(Session *s,const Input *f,Area *out,U slotword){
 U a=(slotword>>8)&3,b=(slotword>>10)&3;
 if(!f || (slotword&255)>2 || slotword>>12 || !b || b==3 || (a && a!=b))
    return eye140(s,0,out);
 Input live=*f;
 live.format=b==2?UYVY:YUYV;
 return eye140(s,&live,out);
}

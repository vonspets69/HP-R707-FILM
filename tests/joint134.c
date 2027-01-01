/* Offline ARM9 pipeline. Caller supplies a fresh frame at 5 Hz.
   Do not send these decisions directly to the lens or the HP queue. */
#include "pre133.c"
#include "pair132.c"
#define mag eye_mag
#include "eye131.c"
#undef mag
typedef struct {
 int xy[2],locked,sharp;
 State af;
 B ref[256];
 int candidate[4],pending;
 U seen,tracked;
 signed char dx,dy,other_x,other_y,miss;
} Joint;
_Static_assert(sizeof(Joint)<=512,"tracking state");
static int predict(int d){return d>4?4:d< -4?-4:d;}
int joint134(Joint *s,const B *im,U now,U mode,U result){
 if(!mode || !im){
  s->pending=s->miss=0;
  s->locked=0;
  return pre133(&s->af,0,now,0,0);
 }
 /* Skip duplicate samples before running either search. A result or
    cancellation must be handled immediately, even in the same tick. */
 if(!result && s->af.valid && now-s->af.last<48)return 0;
 if(!result && s->pending && now-s->seen<48)return 0;
 if(!s->locked && !s->af.active && !s->af.verify){
  int pair[4];
  if(pair132(im,pair)){
   /* Two fresh, geometrically consistent pairs before changing ROI. */
   int valid=s->pending && now-s->seen>=48 && now-s->seen<=96;
   for(int k=0;k<4;k++){
    if(mag(pair[k]-s->candidate[k])>6)valid=0;
    s->candidate[k]=pair[k];
   }
   s->seen=now;
   s->pending=!valid;
   if(!valid)return 0;
   int j=mag(pair[0]-160)<=mag(pair[2]-160)?0:2;
   s->xy[0]=pair[j];s->xy[1]=pair[j+1];
   s->other_x=pair[2-j]-pair[j];
   s->other_y=pair[3-j]-pair[j+1];
   s->miss=0;
   for(int k=0;k<256;k++)
    s->ref[k]=im[(s->xy[1]-8+(k>>4))*640+2*(s->xy[0]-8+(k&15))+LUMA_OFFSET];
   pre133(&s->af,0,now,0,0);
   s->locked=1;s->tracked=now;s->dx=s->dy=0;
  }else s->pending=0;
 }
 if(!s->locked)return pre133(&s->af,im,now,1,result);
 int x=s->xy[0],y=s->xy[1];
 /* Bridge one missed frame with at most eight pixels of prediction. Retry the last
    measured location on a reversal. Never focus from prediction alone. */
 U gap=now-s->tracked;
 int steps=s->miss==1 && gap>=96 && gap<=120?2:(gap>=48 && gap<=72);
 int predicted=steps && (s->dx||s->dy);
 if(predicted){s->xy[0]+=steps*s->dx;s->xy[1]+=steps*s->dy;}
 int found=gap<=144 && eye131(im,s->ref,s->xy,&s->sharp);
 if(!found && predicted){
  s->xy[0]=x;s->xy[1]=y;
  found=eye131(im,s->ref,s->xy,&s->sharp);
 }
 /* A single missed sample is never a new AF request. After two
    misses require two fresh matches at the other eye's expected
    position. Reset sharpness history across any switch. */
 if(!found && gap<=144 && !s->af.active && !s->af.verify){
  if(!s->miss){
   s->miss=1;s->af.stable=0;s->af.n=0;s->af.last=now;
   s->sharp=0;
   return 0;
  }
  int alt[2]={x+s->other_x,y+s->other_y};
  if(eye131(im,s->ref,alt,&s->sharp)){
   if(s->miss==1){
    s->candidate[0]=alt[0];s->candidate[1]=alt[1];
    s->miss=2;s->af.last=now;
    return 0;
   }
   if(mag(alt[0]-s->candidate[0])<=4 && mag(alt[1]-s->candidate[1])<=4){
    s->xy[0]=alt[0];s->xy[1]=alt[1];
    s->other_x=-s->other_x;s->other_y=-s->other_y;
    s->tracked=now;s->miss=0;
    pre133(&s->af,0,now,0,0);
    return 0;
   }
  }
 }
 if(!found){
  s->miss=0;s->locked=0;
  return pre133(&s->af,0,now,0,0);
 }
 /* Refresh the relative eye position from a local match. Keep the
    primary sharpness score isolated and reject implausible geometry. */
 if(gap && !s->af.active && !s->af.verify){
  int alt[2]={s->xy[0]+s->other_x,s->xy[1]+s->other_y},unused;
  if(search_eye(im,s->ref,alt,&unused,4)){
   int w=alt[0]-s->xy[0],h=alt[1]-s->xy[1];
   if(mag(w)>=32 && mag(w)<=88 && mag(h)<=12 && 6*mag(h)<=mag(w)
      && mag(w-s->other_x)<=4 && mag(h-s->other_y)<=4){
    s->other_x=w;s->other_y=h;
   }
  }
 }
 s->miss=0;s->tracked=now;
 s->dx=predict(s->xy[0]-x);s->dy=predict(s->xy[1]-y);
 /* Do not hunt during fast movement across the frame. */
 if(!s->af.active && !s->af.verify && (mag(s->xy[0]-x)>3 || mag(s->xy[1]-y)>3)){
  s->af.stable=0;s->af.last=now;
  return 0;
 }
 return pre133(&s->af,im,now,2+s->sharp,result);
}

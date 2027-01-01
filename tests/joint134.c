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
 U seen;
} Joint;
int joint134(Joint *s,const B *im,U now,U mode,U result){
 if(!mode || !im){
  s->pending=0;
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
   for(int k=0;k<256;k++)
    s->ref[k]=im[(s->xy[1]-8+(k>>4))*640+2*(s->xy[0]-8+(k&15))+1];
   pre133(&s->af,0,now,0,0);
   s->locked=1;
  }else s->pending=0;
 }
 if(!s->locked)return pre133(&s->af,im,now,1,result);
 int x=s->xy[0],y=s->xy[1];
 if(!eye131(im,s->ref,s->xy,&s->sharp)){
  s->locked=0;
  return pre133(&s->af,0,now,0,0);
 }
 /* Do not hunt during fast movement across the frame. */
 if(!s->af.active && !s->af.verify && (mag(s->xy[0]-x)>3 || mag(s->xy[1]-y)>3)){
  s->af.stable=0;s->af.last=now;
  return 0;
 }
 return pre133(&s->af,im,now,2+s->sharp,result);
}

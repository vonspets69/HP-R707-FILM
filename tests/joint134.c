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
} Joint;
int joint134(Joint *s,const B *im,U now,U mode,U result){
 if(!mode || !im){
  s->locked=0;
  return pre133(&s->af,0,now,0,0);
 }
 if(!s->locked && !s->af.active && !s->af.verify){
  int pair[4];
  if(pair132(im,pair)){
   int j=mag(pair[0]-160)<=mag(pair[2]-160)?0:2;
   s->xy[0]=pair[j];s->xy[1]=pair[j+1];
   for(int k=0;k<256;k++)
    s->ref[k]=im[(s->xy[1]-8+(k>>4))*640+2*(s->xy[0]-8+(k&15))+1];
   pre133(&s->af,0,now,0,0);
   s->locked=1;
  }
 }
 if(!s->locked)return pre133(&s->af,im,now,1,result);
 if(!eye131(im,s->ref,s->xy,&s->sharp)){
  s->locked=0;
  return pre133(&s->af,0,now,0,0);
 }
 return pre133(&s->af,im,now,2+s->sharp,result);
}

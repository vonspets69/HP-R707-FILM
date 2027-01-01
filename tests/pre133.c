#ifndef LUMA_OFFSET
#define LUMA_OFFSET 1
#endif
/* Offline decision probe. No calls into HP, no exposure or lens writes.
   Tick unit 1/240 s. Input is a fresh, packed 320x240 UYVY frame.
   mode=1 only if Live View idle, no shutter, save or UI operation.
   mode=2+edge sum for a tracked 16x16 patch.
   result: 0 pending, 1 AF completed, 2 failed. Return 1 asks, -1 cancels. */
typedef unsigned U;
typedef unsigned char B;
typedef struct {
 U last,peak,age,a,b,n,stable,attempt,pre,fails,active,verify,valid;
 B grid[144];
} State;
static int mag(int a){return a<0?-a:a;}
static U mid(U a,U b,U c){
 if(a>b){U t=a;a=b;b=t;}
 return c<a?a:c>b?b:c;
}
int pre133(State *s,const B *im,U now,U mode,U result){
 if(!mode || mode>2+480*255 || !im){
  U cancel=s->active;
  s->valid=s->active=s->verify=s->stable=s->n=s->peak=0;
  return cancel?-1:0;
 }
 if(s->active){
  if(result==2 || now-s->attempt>=720){
   s->active=0;s->fails++;s->n=s->stable=0;
   return result==2?0:-1;
  }
  if(result!=1)return 0;
  s->active=0;s->verify=1;s->n=s->stable=0;s->last=now;
  return 0;
 }
 if(s->valid && now-s->last<48)return 0;
 if(s->valid && now-s->last>144)s->n=s->stable=s->peak=s->verify=0;
 s->valid=1;s->last=now;
 U score=0,motion=0;
 /* A tracked 16x16 patch has 480 edges versus 4512 in the central
    region. Its coordinates are already motion compensated. */
 if(mode>1)score=(mode-2)*9;
 else for(int y=0;y<48;y++){
  const B *p=im+(96+y)*640+136*2+LUMA_OFFSET;
  for(int x=0;x<48;x++,p+=2){
   if(x)score+=mag(*p-p[-2]);
   if(y)score+=mag(*p-p[-640]);
   if(!((x|y)&3)){
    int k=(y>>2)*12+(x>>2);
    if(s->n)motion+=mag(*p-s->grid[k]);
    s->grid[k]=*p;
   }
  }
 }
 U m=mid(s->a,s->b,score);
 s->a=s->b;s->b=score;
 if(s->n<3)s->n++;
 if(s->n<3)return 0;
 if(s->verify){
  s->verify=0;
  if(m>s->pre+s->pre/8 && m>=13536){s->fails=0;s->peak=m;s->age=now;}
  else s->fails++;
  return 0;
 }
 if(m>s->peak || now-s->age>=2880){
  s->peak=m;s->age=now;s->stable=0;
  if(s->fails>=2 && now-s->attempt>=2880)s->fails=0;
  return 0;
 }
 if(motion>144*6 || s->peak<13536 || m*100>=65*s->peak || m<4512){
  s->stable=0;return 0;
 }
 if(!s->stable){s->stable=now;return 0;}
 if(now-s->stable<96 || (s->pre && now-s->attempt<480) || s->fails>=2)return 0;
 s->active=1;s->attempt=now;s->pre=m;s->stable=0;return 1;
}

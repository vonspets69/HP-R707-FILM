#ifndef LUMA_OFFSET
#define LUMA_OFFSET 1
#endif
/* Offline ARM9 probe. Inputs are a verified 320x240 UYVY frame and
 * a manually seeded 16x16 luminance patch. No device or lens access. */
typedef unsigned char B;
static int mag(int x){return x<0?-x:x;}
static int search_eye(const B *frame,const B *ref,int *xy,int *sharp,int radius){
    int x=xy[0],y=xy[1],sum=0,lo=255,hi=0;
    *sharp=0;
    if(x<8||x>312||y<8||y>232)return 0;
    for(int k=0;k<256;k++){
        int a=ref[k];sum+=a;
        if(a<lo)lo=a;
        if(a>hi)hi=a;
    }
    if(hi-lo<35)return 0;
    /* Scores >=4096 cannot win or invalidate a valid best <=3840
       with the required margin of 256. Reuse 15 columns on each shift. */
    int bx=x,by=y,best=4096,runner=4096;
    int left=x-radius<8?8:x-radius,right=x+radius>312?312:x+radius;
    for(int j=y-radius;j<=y+radius;j++){
        if(j<8||j>232)continue;
        const B *p=frame+640*(j-8)+2*(left-8)+LUMA_OFFSET;
        int mean=0;
        for(int v=0;v<16;v++)for(int u=0;u<16;u++)mean+=p[640*v+2*u];
        for(int i=left;i<=right;i++,p+=2){
            if(i!=left)for(int v=0;v<16;v++)mean+=p[640*v+30]-p[640*v-2];
            int delta=(mean>>8)-(sum>>8),score=0;
            /* Score the central eight rows first. All terms are nonnegative. */
            for(int k=0;k<16 && score<runner;k++){
                int v=(k+4)&15;
                for(int u=0;u<16;u++)score+=mag(p[640*v+2*u]-ref[16*v+u]-delta);
            }
            if(score<best){runner=best;best=score;bx=i;by=j;}
            else if(score<runner)runner=score;
        }
    }
    if(best>3840||runner-best<256)return 0;
    const B *p=frame+640*(by-8)+2*(bx-8)+LUMA_OFFSET;
    int g=0;
    for(int v=0;v<16;v++)for(int u=0;u<16;u++){
        int k=640*v+2*u;
        if(u)g+=mag(p[k]-p[k-2]);
        if(v)g+=mag(p[k]-p[k-640]);
    }
    xy[0]=bx;xy[1]=by;*sharp=g;
    return 1;
}

int eye131(const B *frame,const B *ref,int *xy,int *sharp){
    return search_eye(frame,ref,xy,sharp,6);
}

/* Offline ARM9 probe. Inputs are a verified 320x240 UYVY frame and
 * a manually seeded 16x16 luminance patch. No device or lens access. */
typedef unsigned char B;
static int mag(int x){return x<0?-x:x;}
int eye131(const B *frame,const B *ref,int *xy,int *sharp){
    int x=xy[0],y=xy[1],sum=0,lo=255,hi=0;
    *sharp=0;
    if(x<8||x>312||y<8||y>232)return 0;
    for(int k=0;k<256;k++){
        int a=ref[k];sum+=a;
        if(a<lo)lo=a;
        if(a>hi)hi=a;
    }
    if(hi-lo<35)return 0;
    int bx=x,by=y,best=999999,runner=999999;
    for(int j=y-6;j<=y+6;j++)for(int i=x-6;i<=x+6;i++){
        if(i<8||i>312||j<8||j>232)continue;
        const B *p=frame+640*(j-8)+2*(i-8)+1;
        int mean=0,score=0;
        for(int v=0;v<16;v++)for(int u=0;u<16;u++)mean+=p[640*v+2*u];
        int delta=(mean>>8)-(sum>>8);
        for(int v=0;v<16;v++)for(int u=0;u<16;u++)
            score+=mag(p[640*v+2*u]-ref[16*v+u]-delta);
        if(score<best){runner=best;best=score;bx=i;by=j;}
        else if(score<runner)runner=score;
    }
    if(best>3840||runner-best<256)return 0;
    const B *p=frame+640*(by-8)+2*(bx-8)+1;
    int g=0;
    for(int v=0;v<16;v++)for(int u=0;u<16;u++){
        int k=640*v+2*u;
        if(u)g+=mag(p[k]-p[k-2]);
        if(v)g+=mag(p[k]-p[k-640]);
    }
    xy[0]=bx;xy[1]=by;*sharp=g;
    return 1;
}

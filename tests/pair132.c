#ifndef LUMA_OFFSET
#define LUMA_OFFSET 1
#endif
/* Offline ARM9 frontal eye-pair candidate search in a 320x240 UYVY frame.
   Return a candidate only. No lens or camera access. */
typedef unsigned char B;
static int abs_i(int a){return a<0?-a:a;}
static inline __attribute__((always_inline)) int score(const B *p){
    int c=p[-2]+p[0]+p[2]+p[-640]+p[640];
    int l=p[-10]+p[-12],r=p[10]+p[12];
    /* Require brighter horizontal flanks than the outer surround. */
    if(l+r-2*(p[-18]+p[18])<80)return 0;
    int flank=(l<r?l:r)*5-c*2;
    int vertical=(p[-3200]+p[3200])*5-c*2;
    if(flank<310||vertical<200||abs_i(l-r)>140)return 0;
    return flank+vertical;
}
int pair132(const B *image,int *out){
    int best=0,second=0,x=0,y=0,d=0,h=0;
    for(int j=12;j<228;j+=2)for(int i=10;i<280;i+=2){
        const B *p=image+640*j+2*i+LUMA_OFFSET;
        if(p[0]>135)continue;
        int a=score(p);
        if(!a)continue;
        for(int w=32;w<=88 && i+w<=310;w+=2)for(int t=-12;t<=12;t+=2){
            if(6*abs_i(t)>w || j+t<8 || j+t>232)continue;
            const B *q=p+2*w+640*t;
            if(q[0]>135)continue;
            int b=score(q);
            if(!b)continue;
            int s=a+b-abs_i(a-b)-20*abs_i(t);
            if(s>best){
                if(abs_i(i-x)>8||abs_i(j-y)>8||abs_i(i+w-x-d)>8||abs_i(j+t-y-h)>8)second=best;
                best=s;x=i;y=j;d=w;h=t;
            }else if(s>second && (abs_i(i-x)>8||abs_i(j-y)>8||abs_i(i+w-x-d)>8||abs_i(j+t-y-h)>8))second=s;
        }
    }
    if(!best||best-second<best/6)return 0;
    out[0]=x;out[1]=y;out[2]=x+d;out[3]=y+h;
    return 1;
}

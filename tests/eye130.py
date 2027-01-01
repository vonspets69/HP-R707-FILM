"""Offline prototype. Seed an eye manually. No lens control or camera I/O."""
import numpy as np

def patch(y,x,v):
    return y[v-8:v+8,x-8:x+8].astype(np.int16)

def track(y,seed,xy):
    # Fixed template avoids learning a background patch during occlusion.
    assert y.shape==(240,320) and seed.shape==(16,16)
    if int(seed.max()-seed.min())<35:return None
    x,v=xy
    scores=[]
    ref=seed-int(seed.sum()//256)
    for j in range(max(8,v-6),min(232,v+6)+1):
        for i in range(max(8,x-6),min(312,x+6)+1):
            p=patch(y,i,j)
            scores.append((int(abs(p-int(p.sum()//256)-ref).sum()),i,j))
    if not scores:return None
    best,i,j=min(scores)
    if best>256*15 or any(s<=best+256*2 and max(abs(i-a),abs(j-b))>2 for s,a,b in scores):return None
    p=patch(y,i,j)
    sharp=int(abs(np.diff(p,axis=0)).sum()+abs(np.diff(p,axis=1)).sum())
    return (i,j),sharp

if __name__=='__main__':
    def frame(x,v,light=0):
        j,i=np.mgrid[:240,:320]
        y=np.full((240,320),135)
        y[(i-x)**2+4*(j-v)**2<63]=215
        y[(i-x)**2+(j-v)**2<13]=54
        y[v-1,x+1]=230
        return (y+light).astype('uint8')
    xy=(160,120)
    seed=patch(frame(*xy),*xy)
    for k in range(1,21):
        pos=(160+4*k,120-2*k)
        xy,sharp=track(frame(*pos,k),seed,xy)
        assert xy==pos and sharp>0
    assert track(np.full((240,320),135,dtype='uint8'),seed,xy) is None
    assert track(frame(50,45),seed,xy) is None
    print('20 synthetic shifts with brightness drift, occlusion and lost target OK')

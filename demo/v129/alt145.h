/* Independent 4:2:2 test on a known colourful calibration scene.
   Chrominance alternates U,V,U,V while Y stays spatially correlated.
   Reject ambiguity. An alternating black/white grating can alias this
   signal, so never use it alone for lens control. */
LANE_CODE U alternation145(LaneCheck *c,U id,U slot,const volatile B *p){
 U sum[2]={0,0};
 if(!p || slot>2)return lane143(c,0,3,0);
 for(U y=15;y<240;y+=30)for(U x=16;x<320;x+=32){
  for(U k=0;k<2;k++){
   const volatile B *q=p+y*640+x*2+k;
   int cross=eye_mag(q[0]-q[2])+eye_mag(q[4]-q[6]);
   int same=eye_mag(q[0]-q[4])+eye_mag(q[2]-q[6]);
   if(cross>same+12)sum[k]+=(cross-same)>>1;
  }
 }
 /* Even chroma supports odd luminance, and vice versa. */
 if(sum[0]+sum[1]<800 || (sum[0]<sum[1]?sum[0]:sum[1])*4>sum[0]+sum[1])
    return lane143(c,id,slot,0x80008000);
 return lane143(c,id,slot,0x80008000|sum[1]|(sum[0]<<16));
}

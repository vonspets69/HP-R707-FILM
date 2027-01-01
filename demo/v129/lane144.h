/* LV43 diagnostic for a monochrome calibration target only. Never
   infer the format from a single presentation or arbitrary scenery.
   An inconclusive sample clears that slot. Require two complete
   rotations' worth of consistent votes across distinct slots. */
typedef struct {U last,format,visits[3];} LaneCheck;
LANE_CODE U lane143(LaneCheck *c,U id,U slot,U packed){
 if(slot>=3 || !id || (packed&0x80008000u)!=0x80008000u){
    c->last=c->format=c->visits[0]=c->visits[1]=c->visits[2]=0;
    return 0;
 }
 if(c->last==id)return 0;
 if(id-c->last>30)c->visits[0]=c->visits[1]=c->visits[2]=0;
 c->last=id;
 U even=packed&32767,odd=(packed>>16)&32767;
 U hi=even>odd?even:odd,lo=even>odd?odd:even;
 if(hi>80*255 || hi<80*4 || 2*hi<3*lo){
    c->visits[slot]=0;
    return 0;
 }
 U fmt=even>odd?YUYV:UYVY;
 if(c->format!=fmt){
    c->visits[0]=c->visits[1]=c->visits[2]=0;
    c->format=fmt;
 }
 if(c->visits[slot]<2)c->visits[slot]++;
 return c->visits[0]+c->visits[1]+c->visits[2]==6?fmt:0;
}

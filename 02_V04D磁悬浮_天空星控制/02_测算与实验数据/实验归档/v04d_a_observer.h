/* A feedback computation for recorded, restrained or empty-base inputs.
 * No current command, actuator driver, peripheral access or live arm path.
 * Coordinates below are approximate micrometre-equivalents, using 35 mm
 * sensitivities. The point used as a reference is the second 28 mm record.
 * This is NOT a verified mechanical centre or an actuator calibration. */
#ifndef V04D_A_OBSERVER_H
#define V04D_A_OBSERVER_H
#include "v04d_signal.h"
#include "v04d_placement.h"
typedef struct {
 VfPlacement z;
 int previous[2],slope16[2],was_near;
} VaState;
typedef struct {
 int x,y,w[4],near_z;
} VaResult;
static void va_init(VaState* s){
 s->z.consecutive=0;s->z.entries=0;s->was_near=0;
 for(int i=0;i<2;i++){s->previous[i]=0;s->slope16[i]=0;}
}
static inline int va_abs(int x){return x<0?-x:x;}
static inline int va_rdiv(int x,int d){return x<0?-((-x+d/2)/d):(x+d/2)/d;}
static inline int va_limit(int x,int bound){return x>bound?bound:(x< -bound?-bound:x);}
/* One sample per millisecond. 12 ms low-pass on the difference term.
 * This observer runs even when a fault has disabled all physical operation;
 * its computed suggestions are stored only in the measurement log. */
static void va_step(VaState* s,const vu16 v[3],unsigned int tick,VaResult* r){
 int dx=(int)v[0]-8395,dy=(int)v[1]-8345;
 int invalid=(v[0]<4400||v[0]>13800||v[1]<4400||v[1]>13800);
 r->near_z=vf_tag(&s->z,v[2],invalid,tick)==VF_NEAR_PROFILE;
 r->x=va_limit(va_rdiv(-8142*dx+800*dy,100),30000);
 r->y=va_limit(va_rdiv(2127*dx-9940*dy,100),30000);
 if(!r->near_z){
  s->was_near=0;
  for(int j=0;j<4;j++)r->w[j]=0;
  return;
 }
 int pd[2];
 for(int k=0;k<2;k++){
  int q=k?r->y:r->x;
  if(!s->was_near)s->slope16[k]=0;
  else s->slope16[k]=va_rdiv(12*s->slope16[k]+16*(q-s->previous[k]),13);
  s->previous[k]=q;
  /* P plus lead; data-only scale of 200 counts per estimated mm. */
  pd[k]=va_rdiv(q+va_rdiv(12*s->slope16[k],16),5);
 }
 s->was_near=1;
 vf_a_mix(pd[0],pd[1],r->w);
 int div=va_abs(r->w[0]);
 if(va_abs(r->w[1])>div)div=va_abs(r->w[1]);
 if(div>1000)for(int k=0;k<4;k++)r->w[k]=va_rdiv(1000*r->w[k],div);
}
#endif

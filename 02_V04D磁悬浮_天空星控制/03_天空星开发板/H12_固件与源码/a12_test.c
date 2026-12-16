/* Pure control/state tests. No peripherals, no device link. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define V04D_A12 1
#include "a12_logic.h"
static unsigned ms=0;
static int step(A12 *s,VaResult *r,unsigned k,unsigned vm,unsigned flags){
 return a12_next(s,r,++ms,k,vm,a12_in_band(vm),vm<35,flags);
}
static void repeat(A12 *s,VaResult *r,unsigned n,unsigned key,unsigned bus){
 for(unsigned k=0;k<n;k++)assert(!step(s,r,key,bus,0));
}
static void prep(A12 *s,VaResult *r){
 ms=0;memset(s,0,sizeof(*s));repeat(s,r,220,0,2);assert(s->state==PLACE);
 repeat(s,r,200,1,1354);assert(s->state==PLACE);
 repeat(s,r,160,0,1354);assert(s->state==READY);
 repeat(s,r,500,1,1354);assert(s->state==PRESS);
 repeat(s,r,35,0,1354);assert(s->state==WAKE);
 repeat(s,r,3,0,1354);
}
int main(void){
 VaResult v={0}; v.near_z=1; A12 s={0};
 repeat(&s,&v,200,0,1650);assert(s.state==STOP);
 s=(A12){0};ms=0;repeat(&s,&v,200,0,0);v.near_z=0;
 repeat(&s,&v,1000,0,1354);repeat(&s,&v,500,1,1354);repeat(&s,&v,500,0,1354);assert(s.state==PLACE);
 v.near_z=1;
 for(int a=-1000;a<=1000;a+=125)for(int b=-1000;b<=1000;b+=125){
  v.x=800;v.w[0]=a;v.w[1]=b;prep(&s,&v);
  int totals[4]={0};
  for(int i=0;i<ACTIVE_MS;i++){
   int cmd=step(&s,&v,0,1354,0);
   if(cmd){
    int j=va_abs(cmd)-4;
    assert(j>=0&&j<=3 && !(i&1) && (j%2)==((i>>2)&1));
    assert(cmd*(j<2?1:-1)*v.w[j%2]>0);
    totals[j]+=cmd<0?-1:1;
   }
  }
  assert(totals[0]==-totals[2]&&totals[1]==-totals[3]);
  assert(totals[0]==a*24/1000&&totals[1]==b*24/1000);
  assert(s.issued<=MAX_PULSES);
  repeat(&s,&v,1,0,1354);assert(s.state==STOP&&s.flags==POSITION);
  repeat(&s,&v,300,1,1354);repeat(&s,&v,800,0,1354);assert(s.state==STOP);
 }
 for(int k=0;k<ACTIVE_MS;k++)for(int bad=0;bad<9;bad++){
  v.near_z=1;v.x=0;prep(&s,&v);
  for(int i=0;i<k;i++)step(&s,&v,0,1354,0);
  if(bad==0)v.near_z=0;
  if(bad==1)v.x=1500;
  assert(!step(&s,&v,bad==2,bad==3?1650:bad==4?0:1354,bad>=5?1u<<(bad-5):0));
  assert(s.state==STOP&&s.flags!=0&&!a12_gate(&s));
  repeat(&s,&v,20,0,1354);assert(s.state==STOP);
 }
 vu16 raw[43];VfHistory h;VfOut o;VaState ctl;va_init(&ctl);
 for(int i=0;i<43;i++)raw[i]=(i<24||i>=39)?2100:(i>=36?1354:2);
 vf_init(&h);vf_update_range(&h,raw,0,BUS_MIN,BUS_MAX,&o);assert(!o.flags);
 raw[35]=188;vf_update_range(&h,raw,0,BUS_MIN,BUS_MAX,&o);
 assert(o.flags==VF_I&&o.med[3]==2);
 raw[35]=3;raw[37]=1650;vf_update_range(&h,raw,0,BUS_MIN,BUS_MAX,&o);
 assert(o.flags==(VF_I|VF_VM)&&o.med[4]==1354);
 vu16 ref[]={8395,8345,8828};
 va_step(&ctl,ref,1,&v);
 v.near_z=1;v.x=v.y=0;prep(&s,&v);
 /* The same off-bus median in WAKE or PRESS is a hard stop. */
 memset(&o,0,sizeof(o));o.med[2]=53;
 assert(a12_standby(&s,1,&o,0)==VF_I);
 for(int i=0;i<5;i++){
   memset(&s,0,sizeof(s));memset(&o,0,sizeof(o));s.state=PLACE;
   o.med[2]=53;o.peak[2]=53;o.med[4]=1;o.peak[4]=2;
   assert(!a12_standby(&s,77397,&o,0)&&s.hold==1000&&s.idle_event==77397);
   o.med[2]=3;
   if(i==0){
    for(unsigned j=0;j<1000;j++){
     assert(!a12_standby(&s,77398+j,&o,0));
     assert(!a12_next(&s,&v,77398+j,0,1,0,1,0));
     assert(s.state==PLACE&&s.hold==999-j);
    }
    o.med[2]=53;o.peak[4]=1354;assert(!a12_standby(&s,80000,&o,0)&&s.hold==1000);
   }else{
    if(i==1){o.med[2]=53;o.peak[4]=o.med[4]=1354;}
    if(i==2)o.med[2]=53;
    if(i==3)o.flags=VF_I;
    assert(a12_standby(&s,77398,&o,i==4)==VF_I);
   }
 }
 assert(a12_in_band(1354)&&!a12_in_band(710));
 assert(!a12_in_band(BUS_MAX+1)&&!a12_in_band(BUS_MIN-1));
 assert(WIDTH_US*126<=60*63);
 /* Exact pre-energisation event. No arm below the operating band.
  * A raw peak trip always dominates this off-state qualification. */
 const vu16 evt[15]={5,0,3,3,4,3,43,3,55,2,4,3,402,402,402};
 for(int mode=0;mode<6;mode++){
  memset(&s,0,sizeof(s));s.state=mode==0||mode==5?PLACE:mode==1?READY:mode==2?PRESS:mode==3?WAKE:DRIVE;
  memcpy(&raw[24],evt,sizeof(evt));if(mode==5)raw[31]=188;
  vf_init(&h);vf_update_range(&h,raw,0,0,4095,&o);
  unsigned stop=a12_standby(&s,280850,&o,0);
  assert(stop==(mode<=1?0:VF_I));
  assert(!a12_next(&s,&v,280850,0,402,0,0,stop));
  if(mode<=1)assert(s.hold==1000 && s.state==PLACE);
  else assert(s.state==STOP);
 }
 const vu16 live[15]={36,6,4,1,0,2,58,7,57,2,1,4,1346,1342,1345};
 memcpy(raw+24,live,sizeof live);
 vf_init(&h);vf_update_range(&h,raw,0,0,4095,&o);
 assert(!o.flags&&o.med[2]==57&&o.med[4]==1345);
 for(int mode=0;mode<8;mode++){
  memset(&s,0,sizeof s);s.state=READY;
  if(mode==1)s.state=PRESS;
  if(mode==2)s.state=WAKE;
  if(mode==3)s.state=DRIVE;
  if(mode==4)s.issued=1;
  if(mode==5)s.n=1;
  VfOut x=o;if(mode==6)x.med[0]=50;
  unsigned stop=a12_standby(&s,350722,&x,mode==7);
  assert(!a12_next(&s,&v,350722,mode==7,x.med[4],1,0,stop));
  if(mode)assert(s.state==STOP&&s.flags==VF_I);
  else{
   assert(s.state==PLACE&&s.hold==1000&&s.idle_event==350722);
   assert(a12_standby(&s,350723,&x,0)==VF_I);
   x.med[2]=2;
   for(unsigned t=1;t<=1149;t++){
    unsigned flag=a12_standby(&s,350722+t,&x,0);
    assert(!flag&&!a12_next(&s,&v,350722+t,0,x.med[4],1,0,flag));
    assert(s.state==(t==1149?READY:PLACE)&&!a12_gate(&s)&&!s.issued);
   }
   ms=350722+1149;
   repeat(&s,&v,500,0,1354);assert(s.state==READY&&!s.issued);
  }
 }
 /* Interrupted KEY must not sum unrelated high samples. */
 for(unsigned mode=0;mode<3;mode++){
  memset(&s,0,sizeof s);s.state=READY;ms=0;
  if(mode==0){
   for(int i=0;i<4;i++){repeat(&s,&v,100,1,1354);repeat(&s,&v,5,0,1354);}
  }else repeat(&s,&v,mode==1?1501:250,1,1354);
  repeat(&s,&v,35,0,1354);
  if(mode==2)assert(s.state==WAKE);
  else assert(s.state==STOP&&s.flags==VF_KEY&&!s.issued);
 }
 puts("PASS 289 signed pairs; 1728 in-run fault injections; off/empty/retrigger/raw J7/overvoltage");
 return 0;
}

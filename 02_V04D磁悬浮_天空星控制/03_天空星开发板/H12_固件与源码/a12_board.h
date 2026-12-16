/* A12 for an independently restrained fixture only. One local trigger per boot.
 * SWD status 0x20000400, final 1024 frames at 0x20006000. No serial receiver. */
typedef u32 u;
#define R(a) REG(a)
#include "v04d_acquire.h"
#include "a12_logic.h"
#include "a12_pulse.h"
#define M ((volatile u32*)0x20000400u)
#define LOG ((volatile vu16*)0x20006000u)
#define RECORD 40u
#define A12_MAGIC 0x48313231u
#ifdef A12_DRY
#define ID_A12 0x48445231u
#else
#define ID_A12 A12_MAGIC
#endif
/* All log samples except I_on are taken with all IN pins inactive.
 * PE7 is awake only during WAKE and supervised DRIVE. KEY aborts a run. */
static char *field(char *q,unsigned n){*q++=',';return num(q,n);}
static void save_frame(u32 ms,const A12 *s,const VfOut *o,const VaResult *r,
                       const Sense *p,const vu16 *raw,int cmd,u32 ticks,u32 before){
 volatile vu16 *w=LOG+RECORD*((ms-1)&TRACE_MASK);
 w[0]=ms;w[1]=s->state;w[2]=s->flags;w[3]=cmd;
 for(int i=0;i<3;i++)w[4+i]=o->hall4[i];
 w[7]=r->x;w[8]=r->y;w[9]=r->w[0];w[10]=r->w[1];w[11]=o->med[4];
 w[12]=p->base;w[13]=p->ip;w[14]=p->t1;w[15]=p->t2;w[16]=p->vm;
 w[17]=p->start;w[18]=p->pins;w[19]=p->pins>>16;
 w[20]=p->end;w[21]=ticks;w[22]=before;w[23]=s->n;
 for(u32 i=0;i<4;i++){w[24+i]=raw[39+i];w[28+i]=o->peak[i];w[35+i]=o->med[i];}
 for(u32 i=0;i<3;i++)w[32+i]=raw[36+i];
 w[39]=s->hold;
}
static void halt_safe(void){for(;;)force_off();}
void reset(void){
 __asm volatile("cpsid i");
 setup();MB[0]=0;
 for(u32 i=0;i<88;i++)M[i]=0;
 if(init_adc()||(REG(RCU+8)&0xfcfcu)!=0){M[3]=VF_INIT;halt_safe();}
 /* ADC0 already calibrated at operating speed. */
 tick();tick();tick();
 if(vm_adc_init()){M[3]=VF_INIT;halt_safe();}
 M[87]=REG(VMON_ADC+0x34);
 M[84]=REG(ADC+0x10); M[85]=REG(ADC+0xc); M[86]=REG(ADC+0x304);
 if((M[84]>>27&7u)!=2u||(M[85]&0xfff)!=0x492||(M[86]&(7u<<16))!=0){M[3]=VF_INIT;halt_safe();}
 VaState va;va_init(&va);
 VfHistory hist;vf_init(&hist);
 A12 s;for(u32 i=0;i<sizeof s;i++)((volatile unsigned char*)&s)[i]=0;
 u32 clean=0,ms=0,tx=0,length=0,ended=0,last=0;char buf[128];
 for(;;){
  while(!(REG(ST)&BIT(16))){}
  ms++;u32 begin=15999-REG(ST+8);
  unsigned before=s.state,gate=a12_gate(&s)?GATE:0;
  u32 f=a12_inputs(gate);
  u32 keydown=BUTTON;
  if(gate&&(f||keydown))force_off();
  vu16 raw[43];VfOut out;VaResult res;
  vf_scan(raw);
  f|=a12_inputs(gate);
  if(begin>500)f|=VF_TIME;
  /* Enforce the full raw operating window on every committed frame.
   * The unarmed window accepts power ramping only. */
#ifdef A12_DRY
  vf_update_range(&hist,raw,f,0,100,&out);
#else
  unsigned committed=before==PRESS||gate;
  vf_update_range(&hist,raw,f,committed?BUS_MIN:0,committed?BUS_MAX:4095,&out);
#endif
  va_step(&va,out.hall4,ms,&res);
  unsigned vm=out.med[4],valid=a12_in_band(raw[36])&&a12_in_band(raw[37])&&a12_in_band(raw[38]);
  if(vm>BUS_MAX||out.peak[4]>1500)f|=VF_VM;
  keydown|=BUTTON;
  f|=out.flags;
  if(!f)f|=a12_standby(&s,ms,&out,keydown);
  if(s.idle_event==ms||(!s.flags&&f)){
   u32 a=(s.idle_event==ms)?32:48;
   M[a]=ms;
   for(u32 i=0;i<15;i++)M[a+i+1]=raw[24+i];
  }
  M[27]=s.hold;
  M[28]=s.idle_event;
  /* A fresh continuous second of valid raw bus samples before acceptance.
   * No power-up start and no remote command path. */
  if(!valid||f||s.hold)clean=0;
  else if(clean<1000u)clean++;
  if((before==PLACE||before==READY)&&clean<1000u)valid=0;
  M[29]=clean;
  if(ms>=0xfff00000u)f|=EXPIRED;
  int cmd=a12_next(&s,&res,ms,keydown,vm,valid,vm<35&&out.peak[4]<100,f);
  /* Preserve why readiness dropped. Report all three raw values even if
   * the median is in band. Stats start on first in-band bus median. */
  if(a12_in_band(vm)&&!M[64]){M[64]=ms;M[68]=4095;}
  if(M[64]&&a12_in_band(vm)&&!ended){
   M[65]++;
   for(unsigned i=36;i<39;i++){
    if(M[68]>raw[i])M[68]=raw[i];
    if(M[69]<raw[i])M[69]=raw[i];
   }
   if(!valid)M[66]++;
   if(s.state==READY)M[67]++;
  }
  if(before==READY&&s.state==PLACE){
   M[70]++;M[71]=ms;M[72]=valid;M[73]=res.near_z;
   for(u32 i=0;i<3;i++)M[74+i]=raw[36+i];
   M[77]=res.x;M[78]=res.y;M[79]=s.x0;M[80]=s.y0;
  }
  Sense sense;
  for(u32 i=0;i<sizeof sense;i++)((volatile unsigned char*)&sense)[i]=0;
#ifdef A12_DRY
  /* Only in SRAM timing test, on an empty board with J1 off. Gate is
   * physically kept low. Sweep the mux and timer in each direction. */
  if(!s.flags&&ms>=350&&ms<862&&!(ms&1)&&!keydown&&vm<35&&s.state==PLACE&&!s.hold){
   unsigned idx=(ms-350)/2;cmd=(4+(int)(idx%4))*((idx&4)?-1:1);
  }
#else
  if(s.state==WAKE&&before==PRESS){
   if(BUTTON||a12_inputs(0)||!valid||f)a12_trip(&s,VF_PINS,ms);
   else REG(E+0x18)=ENABLE;
  }
  if(!a12_gate(&s))force_off();
  if(cmd&&(s.state!=DRIVE||!valid||f||!(REG(E+16)&ENABLE))){
   a12_trip(&s,LIMIT,ms);cmd=0;
  }
#endif
  if(cmd){
   unsigned rc=one_shot(cmd,&sense);
   if(sense.start)s.n++;
   if(rc)a12_trip(&s,rc,ms);
  }
  if(!a12_gate(&s))force_off();
  unsigned check=a12_inputs(a12_gate(&s)?GATE:0);
  if(check){force_off();a12_trip(&s,check,ms);}
  if(s.state>=FINISHED&&!ended)ended=ms;
  if(ms%128==0){
   char *q=buf;*q++='H';*q++='1';*q++='2';
   q=field(q,ms);q=field(q,s.hold&&s.state==PLACE?8:s.state);q=field(q,s.flags);
   q=field(q,vm);q=field(q,out.hall4[0]);q=field(q,out.hall4[1]);q=field(q,out.hall4[2]);
   q=field(q,s.n);q=field(q,REG(E+16)>>7&1);q=field(q,(REG(D+16)>>8)&15);
   q=field(q,keydown);q=field(q,M[9]);*q++='\r';*q++='\n';
   tx=0;length=(unsigned)(q-buf);
  }
  if(tx<length&&(REG(UART)&BIT(7)))REG(UART+4)=(unsigned char)buf[tx++];
  if(!ended||ms-ended<=250){
   save_frame(ms,&s,&out,&res,&sense,raw,cmd,15999-REG(ST+8),before);
   last=ms;
  }
  M[1]=ms;M[2]=s.state;M[3]=s.flags;M[4]=vm;M[5]=s.n;M[6]=last;
  M[7]=ended;M[8]=s.first;M[10]=out.hall4[2];M[11]=PINMASK;
  M[12]=s.first_ms;M[13]=s.issued;M[14]=(REG(D+16)>>8)&15;
  M[15]=out.hall4[0];M[16]=out.hall4[1];M[17]=keydown;
  for(u32 i=0;i<4;i++){M[i+18]=raw[39+i];M[i+22]=out.med[i];}
  M[0]=ID_A12;
  u32 end=15999-REG(ST+8);
  if(end>M[9])M[9]=end;
  if((REG(ST)&BIT(16))||end<=begin||end>15600){
   force_off();a12_trip(&s,VF_TIME,ms);M[26]++;M[2]=s.state;M[3]=s.flags;
  }
#ifdef A12_DRY
  if(ms>=1000){force_off();__asm volatile("dsb\n bkpt #0");halt_safe();}
#endif
 }
}

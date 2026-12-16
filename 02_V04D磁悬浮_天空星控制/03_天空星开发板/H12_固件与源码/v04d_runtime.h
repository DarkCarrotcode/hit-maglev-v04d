/* Read-only 1 kHz front end. PE7 and all eight bridge commands stay LOW.
 * No J1 in this executable. 12 V is a target for calibration, not an enable.
 * KEY remains preview-only. After a fault, passive logging continues; the
 * first fault and raw readings are preserved until reset. */
typedef u32 u;
#define R(a) REG(a)
#include "v04d_acquire.h"
#ifdef VF_PLACEMENT_LOG
#include "v04d_placement.h"
#endif
#define META ((volatile u32*)0x20000100u)
#define TRIP ((volatile vu16*)0x20000200u)
#define STAGE ((volatile u32*)0x20006000u)
#define FRAMES ((volatile vu16*)0x20006100u)
#define VF_WORDS 30u
#ifdef VF_A_LOG
#include "v04d_a_log.h"
#endif
static void vf_latch(u32 code,u32 ms,const vu16 raw[43]){
 force_off();
 if(META[1]==0){
  META[1]=ms;META[2]=code;
  for(u32 k=0;k<43;k++)TRIP[k]=raw[k];
 }
 META[3]|=code;
}
static void vf_fill(u32 idx,u32 ms,const VfOut *o,u32 maxTick,const u32 pk[5],u32 hot,u32 rawMask){
 volatile vu16 *p=FRAMES+idx*VF_WORDS;
 p[0]=ms;p[1]=META[3];p[2]=maxTick;p[3]=rawMask;p[4]=hot;
 for(u32 k=0;k<5;k++)p[5+k]=pk[k];
 for(u32 k=0;k<3;k++)p[10+k]=o->hall4[k];
 for(u32 k=0;k<5;k++)p[13+k]=o->med[k];
 for(u32 k=0;k<12;k++)p[18+k]=MB[12+k];
}
/* Frame output layout is compatible with monitor.py. XYZ and sense values
 * are the last filtered readings. Thermistors are 96 ms means. */
void reset(void){
 __asm volatile("cpsid i");
 MB[0]=0;setup();
 for(u32 k=0;k<16;k++)META[k]=0;
 META[0]=0x56464d31;META[4]=VF_TARGET_MV;META[5]=VF_MASS_G;META[6]=VF_GAP_MM;
 u32 err=init_adc();
 VfHistory st;VfOut o;vf_init(&st);
#ifdef VF_A_LOG
 VaState va;VaResult intent;va_start(&va);
#endif
#ifdef VF_PLACEMENT_LOG
 VfPlacement placement={0,0};
#endif
 Keys k;
 for(u32 i=0;i<sizeof(k);i++)((volatile unsigned char*)&k)[i]=0;
 k.setting=1;
 char buf[256];u32 tx=0,len=0,ms=0,hot=0,maxTick=0,rawMask=0;
 u32 pk[5],temps[4];
 for(u32 i=0;i<5;i++)pk[i]=0;
 for(u32 i=0;i<4;i++)temps[i]=0;
 vu16 raw[43];
 for(u32 i=0;i<43;i++)raw[i]=0;
#ifdef VF_SRAM
 STAGE[0]=STAGE[1]=STAGE[2]=0;
#endif
 if(err){
  vf_latch(VF_INIT,1,raw);
#ifdef VF_SRAM
  STAGE[0]=0xbad00001u;__asm volatile("bkpt #0");
#endif
  for(;;)force_off();
 }
 vf_fast_adc();tick();tick();tick();
 for(;;){
  tick();force_off();ms++;
  u32 begin=15999-R(ST+8);
  key(&k,R(A+16)&1);
  u32 flag=vf_inputs();
  vf_scan(raw);
  vf_update(&st,raw,flag|vf_inputs(),&o);
  if(o.flags)vf_latch(o.flags,ms,raw);
  if(begin>500)vf_latch(VF_TIME,ms,raw);
#ifdef VF_A_LOG
  va_step(&va,o.hall4,ms,&intent);
  va_log(ms,&o,&intent,META[3]);
#endif
  for(u32 i=0;i<5;i++){
   pk[i]=vf_max(pk[i],o.peak[i]);
   if(o.peak[i]>30)rawMask|=BIT(i);
  }
  for(u32 i=0;i<4;i++)temps[i]+=raw[39+i];
  if(k.held)hot++;
  if(ms%96==0){
   if(tx<len)vf_latch(VF_TIME,ms,raw);
   u32 de=R(D+16),ee=R(E+16);
   MB[1]=ms-1;MB[2]=ms;MB[3]=META[3];MB[4]=(ee>>7)&1;
   MB[5]=(ee&(EOUT&~BIT(7)))|(de&DOUT);
   MB[6]=(de>>8)&15;MB[7]=k.held;MB[8]=k.events;MB[9]=k.keycode;
   MB[10]=k.preview;MB[11]=k.setting;
   for(u32 i=0;i<3;i++)MB[i+12]=(o.hall4[i]+2)/4;
   for(u32 i=0;i<4;i++){
    MB[i+15]=o.med[i];MB[i+19]=(temps[i]+48)/96;temps[i]=0;
   }
   MB[23]=o.med[4];MB[1]=ms;MB[0]=MAGIC;
   char *q=buf;*q++='V';*q++='0';*q++='4';*q++='D';*q++='1';
   for(u32 i=2;i<24;i++){*q++=',';q=num(q,MB[i]);}
   *q++='\r';*q++='\n';
#ifdef VF_A_LOG
   q=va_line(q,ms,&intent,META[3]);
#endif
   len=(u32)(q-buf);tx=0;
  }
  for(u32 z=0;z<2&&tx<len;z++){
#ifdef VF_A_LOG
   if(z==1&&R(ST+8)>3600u){
    u32 budget=180;
    while(!(R(UART)&BIT(7))&&--budget){}
   }
#endif
   if(!(R(UART)&BIT(7)))break;
   R(UART+4)=(unsigned char)buf[tx++];
  }
  if(ms%96==0){
   u32 ix=ms/96-1;
   vf_fill(ix%125,ms,&o,maxTick,pk,hot,rawMask);
   for(u32 i=0;i<5;i++)pk[i]=0;
   hot=rawMask=0;
  }
#ifdef VF_PLACEMENT_LOG
  /* Profile tag in SWD only. The lateral zero is never learned on entry.
   * Output disabled independently of tag and of the KEY state. */
  META[9]=vf_tag(&placement,o.hall4[2],META[3],ms);
  if(META[9]==VF_NEAR_PROFILE)META[10]++;
  META[11]=placement.entries;
#endif
  u32 end=15999-R(ST+8);
  maxTick=vf_max(end,maxTick);
  if((R(ST)&BIT(16))||end<=begin){vf_latch(VF_TIME,ms,raw);META[7]++;}
  META[8]=vf_max(META[8],end);
  if(ms%96==0){FRAMES[((ms/96-1)%125)*VF_WORDS+2]=maxTick;maxTick=0;}
#ifdef VF_SRAM
  if(ms>=12000){
   force_off();
   STAGE[1]=ms;STAGE[2]=vf_inputs();STAGE[0]=0x56464d32;
   __asm volatile("dsb\n bkpt #0");
   for(;;)force_off();
  }
#endif
 }
}

/* Additional logger for the diagnostic build. Never drives any pin.
 * 4096 x 20 bytes, 0x20008000..0x2001bfff. Snapshot freezes 3500 ms
 * after the first matching Z record. Slow UART records continue. */
#include "v04d_a_observer.h"
#define VA_RING ((volatile vu16*)0x20008000u)
#define VA_INFO ((volatile u32*)0x20000300u)
static void va_start(VaState *s){
 va_init(s);
 for(u32 j=0;j<10;j++)VA_INFO[j]=0;
 VA_INFO[0]=0x56414f31;
}
static void va_log(u32 ms,const VfOut *o,const VaResult *r,u32 flags){
 if(!VA_INFO[3]){
  volatile vu16 *row=VA_RING+10*((ms-1)&4095);
  row[0]=ms;row[1]=o->hall4[0];row[2]=o->hall4[1];row[3]=o->hall4[2];
  row[4]=r->x;row[5]=r->y;row[6]=r->w[0];row[7]=r->w[1];
  row[8]=flags;row[9]=r->near_z;
  VA_INFO[1]=ms;
  if(!VA_INFO[2]&&r->near_z)VA_INFO[2]=ms;
  if(VA_INFO[2]&&ms-VA_INFO[2]>=3500)VA_INFO[3]=1;
 }
 VA_INFO[4]=ms;VA_INFO[5]=r->near_z;
}
static char *va_signed(char *q,int x){
 if(x<0){*q++='-';x=-x;}
 return num(q,(u32)x);
}
static char *va_line(char *q,u32 ms,const VaResult *r,u32 flags){
 *q++='V';*q++='4';*q++='A';*q++=',';q=num(q,ms);
 *q++=',';q=num(q,r->near_z);*q++=',';q=num(q,flags);
 *q++=',';q=va_signed(q,r->x);*q++=',';q=va_signed(q,r->y);
 for(u32 i=0;i<4;i++){*q++=',';q=va_signed(q,r->w[i]);}
 *q++=',';q=num(q,VA_INFO[3]);*q++='\r';*q++='\n';return q;
}

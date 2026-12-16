/* V04D ADC front end, portable and independent of GPIO and PWM.
 * Unit = 12-bit code, except the Hall signal stored as four-code sum.
 * The three signed predictions below are for observation only. */
#ifndef V04D_SIGNAL_H
#define V04D_SIGNAL_H
typedef unsigned int vu32;
typedef unsigned short vu16;
enum { VF_HZ=1000,VF_TARGET_MV=12000,VF_MASS_G=137,VF_GAP_MM=28,
       VF_GUARD_VM_OFF=100,VF_I_RAW_STOP=185,VF_HALL_SIZE=8,VF_BLOCK_SIZE=43 };
enum { VF_ADC=1, VF_I=2, VF_VM=4, VF_NTC=8, VF_HALL=16,
       VF_NFAULT=32,VF_PINS=64,VF_TIME=128,VF_KEY=256,VF_INIT=512 };
typedef struct {
 vu16 h[3][2];
 vu32 valid,latched;
} VfHistory;
typedef struct {
 vu16 hall4[3],med[5],peak[5];
 vu32 flags;
} VfOut;
static inline vu32 vf_med(vu32 a,vu32 b,vu32 c){
 if(a>b){vu32 t=a;a=b;b=t;}
 return c<a?a:(c>b?b:c);
}
static inline vu32 vf_max(vu32 a,vu32 b){return a>b?a:b;}
static inline void vf_init(VfHistory *s){
 s->latched=s->valid=0;
 for(vu32 k=0;k<3;k++)s->h[k][0]=s->h[k][1]=0;
}
/* A whole conversion burst from ONE frame, never combine different PWM
 * phases to estimate a switching current. Current medians here are idle or
 * diagnostic readings only. Latches use the raw maxima, with no deglitch. */
static inline vu32 vf_middle4(const vu16 *p){
 vu32 a[8];
 for(vu32 j=0;j<8;j++){
  vu32 v=p[j],i=j;
  while(i&&a[i-1]>v){a[i]=a[i-1];--i;}
  a[i]=v;
 }
 return a[2]+a[3]+a[4]+a[5];
}
static void vf_update_range(VfHistory *s,const vu16 raw[43],vu32 board_flags,
                            vu32 vm_low,vu32 vm_high,VfOut *o){
 vu32 f=board_flags;
 for(vu32 k=0;k<43;k++)if(raw[k]>4095)f|=VF_ADC;
 for(vu32 k=0;k<5;k++){
  const vu16 *p=raw+24+3*k;
  o->med[k]=vf_med(p[0],p[1],p[2]);
  vu32 pk=vf_max(p[0],vf_max(p[1],p[2]));
  o->peak[k]=pk;
  if(k<4 && pk>VF_I_RAW_STOP)f|=VF_I;
  if(k==4 && (pk>vm_high||p[0]<vm_low||p[1]<vm_low||p[2]<vm_low))f|=VF_VM;
 }
 for(vu32 k=39;k<43;k++)if(raw[k]<1850||raw[k]>2500)f|=VF_NTC;
 for(vu32 k=0;k<3;k++){
  vu32 now=vf_middle4(raw+8*k);
  if(now<1100*4||now>3450*4)f|=VF_HALL;
  o->hall4[k]=(s->valid<2)?now:vf_med(s->h[k][0],s->h[k][1],now);
  s->h[k][0]=s->h[k][1];s->h[k][1]=now;
 }
 if(s->valid<2)++s->valid;
 s->latched|=f;
 o->flags=s->latched;
}
#if !defined(V04D_A6) && !defined(V04D_A12)
static void vf_update(VfHistory *s,const vu16 raw[43],vu32 board_flags,VfOut *o){
 vf_update_range(s,raw,board_flags,0,VF_GUARD_VM_OFF,o);
}
#endif
/* Physical connector order J4,J5,J6,J7. Two swapped PE wires verified on site.
 * A selected from the operator's vendor confirmation. These are dimensionless
 * geometric weights for an offset, not pulse widths, force gains or currents.
 * Positive dx and dy mean the float moved right and away from operator. */
static const unsigned char vf_in1_pe[4]={9,13,11,14};
static const unsigned char vf_in2_pd[4]={12,13,14,15};
static inline void vf_a_mix(int dx,int dy,int w[4]){
 w[0]=-dx+dy; w[1]=dx+dy;w[2]=-w[0];w[3]=-w[1];
}
static inline vu32 vf_bus_mv(vu32 code){return (code*36300u+2048u)/4096u;}
#endif

/* GD32F407VE, V04D. Readout only. All nine power control pins forced low.
   Hardware accessors are provided by the host translation unit. */
#ifndef V04D_ACQUIRE_H
#define V04D_ACQUIRE_H
#include "v04d_signal.h"
#ifndef V04D_A12
static inline void vf_fast_adc(void){
 R(ADC+8)=0;R(ADC+0x304)=0;
 R(ADC+0x10)=0x12492492;R(ADC+0xc)=0x12492;R(ADC+8)=1;
}
#endif
static inline u vf_inputs(void){
 u status=0;
 if(((R(D+16)>>8)&15)!=15)status|=VF_NFAULT;
 if(((R(E+16)|R(E+20))&0x6a80)||((R(D+16)|R(D+20))&0xf000))status|=VF_PINS;
 return status;
}
#ifdef V04D_A12
/* PB1 = ADC01_IN9. Give bus monitoring its own converter and leave
 * the multiplexer fixed. ADC0 still cross-checks PB1 immediately
 * before each actual command, then samples the selected IPROPI. */
#define VMON_ADC (ADC+0x100u)
static unsigned vm_adc_init(void){
 R(RCU+0x44)|=BIT(9);(void)R(RCU+0x44);
 R(VMON_ADC+4)=0;R(VMON_ADC+0x2c)=0;R(VMON_ADC+0x34)=9;
 /* Dedicated PB1 converter only: 480 cycles. ADC0 pulse sampling unchanged. */
 R(VMON_ADC+0x10)=7u<<27;R(VMON_ADC+8)=1;
 tick();tick();tick();
 for(unsigned k=8;k>=4;k>>=1){
  R(VMON_ADC+8)=1|k;
  unsigned n=200000;while(R(VMON_ADC+8)&k)if(!--n)return 1;
 }
 return R(VMON_ADC+0x34)!=9 || ((R(VMON_ADC+0x10)>>27)&7u)!=7;
}
static inline void vm_adc_start(void){
 R(VMON_ADC)=0;R(VMON_ADC+8)=1|BIT(30);
}
static u vm_adc_read(void){
 unsigned n=10000;
 while(!(R(VMON_ADC)&2))if(!--n)return 65535;
 return R(VMON_ADC+0x4c)&4095;
}
#endif
static void vf_scan(vu16 raw[43]){
 static const u channels[9]={10,11,12,13,9,14,15,5,7};
#ifdef V04D_A12
 for(u j=0;j<3;j++){
  /* Independent ADC1 stays on PB1 throughout each ADC0 Hall burst. */
  vm_adc_start();
  for(u i=0;i<8;i++)raw[8*j+i]=read_adc(1+j);
  raw[36+j]=vm_adc_read();
 }
 for(u j=0;j<4;j++)for(u i=0;i<3;i++)raw[24+3*j+i]=read_adc(channels[j]);
#else
 for(u j=0;j<3;j++)for(u i=0;i<8;i++)raw[8*j+i]=read_adc(1+j);
 for(u j=0;j<5;j++)for(u i=0;i<3;i++)raw[24+3*j+i]=read_adc(channels[j]);
#endif
 for(u j=0;j<4;j++)raw[39+j]=read_adc(channels[5+j]);
}
#endif

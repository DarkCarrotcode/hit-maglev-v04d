/* Passive 2048-frame ADC test for the V04D diagnostic image in SRAM.
   All eight bridge inputs and nSLEEP remain LOW. No timers used for PWM.
   Each row = start tick, first XYZ, sums of eight XYZ, 4 current ADCs, VM,
   end tick, status, four additional VM samples, three trimmed XYZ sums,
   and a causal median of the latest three trimmed sums (first two unfiltered). Each tick is 1/16 us at the diagnostic clock. */
typedef unsigned int u;
typedef unsigned short h;
#define R(a) (*(volatile u*)(a))
#define ADC 0x40012000u
#define ST 0xe000e010u
#define E 0x40021000u
#define D 0x40020c00u
#define M ((volatile u*)0x20006000u)
#define ROW ((volatile h*)0x20006020u)
static void off(void){R(E+0x28)=0x6a80;R(D+0x28)=0xf000;}
static u bad(void){
 return (R(E+16)&0x6a80)|(R(D+16)&0xf000)|(((R(D+16)&0xf00)!=0xf00)?1:0);
}
static u read_adc(u ch){
 R(ADC+0x34)=ch;R(ADC)=0;R(ADC+8)=0x40000001;
 for(u k=0;k<2000;k++)if(R(ADC)&2)return R(ADC+0x4c)&4095;
 return 65535;
}
static u tick(void){
 for(u k=0;k<40000;k++)if(R(ST)&0x10000)return 1;
 return 0;
}
static u median3(u a,u b,u c){
 if(a>b){u t=a;a=b;b=t;}
 return c<a?a:(c>b?b:c);
}
static u run(void){
 if((R(0x40023808)&0xfcff)||bad()||R(ST+4)!=15999||(R(ST)&7)!=5||read_adc(9)>50)return 1;
 R(ADC+8)=0;R(ADC+0x304)=0;
 R(ADC+0x10)=0x12492492;R(ADC+0xc)=0x12492;R(ADC+8)=1;
 R(ST+8)=0;
 if(!tick()||!tick()||!tick())return 2;
 for(u j=0;j<2048;j++){
  volatile h *p=ROW+24*j;
  u sum[3]={0,0,0},lo[3]={4096,4096,4096},hi[3]={0,0,0};
  off();
  if(!tick())return 3;
  p[0]=15999-R(ST+8);
  if(bad())return 4;
  for(u i=0;i<8;i++)for(u ch=1;ch<=3;ch++){
   u raw=read_adc(ch);
   if(raw>4095)return 5;
   if(!i)p[ch]=raw;
   sum[ch-1]+=raw;
   if(raw<lo[ch-1])lo[ch-1]=raw;
   if(raw>hi[ch-1])hi[ch-1]=raw;
  }
  for(u c=0;c<3;c++){p[4+c]=sum[c];p[18+c]=sum[c]-lo[c]-hi[c];}
  for(u c=0;c<4;c++){
   u a=read_adc(10+c);p[7+c]=a;
   if(a>4095)return 6;
  }
  p[11]=read_adc(9);
  u trip=p[11]>100;
  /* Stay off, include immediate diagnostic readbacks on any VM excursion. */
  for(u k=0;k<4;k++){
   p[14+k]=read_adc(9);
   if(p[14+k]>100)trip=1;
  }
  for(u c=0;c<3;c++){
   volatile h *q=p+18+c;
   p[21+c]=j>=2?median3(*q,q[-24],q[-48]):*q;
  }
  p[12]=15999-R(ST+8);p[13]=bad();
  if(p[13]||trip)return 7;
  if((R(ST)&0x10000)||p[0]>500||p[12]<=p[0])return 8;
  M[2]=j+1;
 }
 return 0;
}
__attribute__((section("entry"),used,noreturn)) void bench(void){
 off();M[0]=M[1]=M[2]=0;
 M[1]=run();off();M[3]=bad();M[0]=0x48414c31;
 __asm volatile("dsb\n bkpt #0");
 for(;;){}
}

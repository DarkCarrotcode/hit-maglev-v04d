/* Passive GD32F407 V04D check. Program in SRAM only. GPIO reset writes only.
 * No PWM, no actuation. Live acquisition and the signed replay are separate.
 * Input 144 historical (dx,dy) in uV and 144 signs stored in unused SRAM.
 * Output data [0x20006020,0x2001d720); stack from 0x20020000. */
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

#define K 0x40020000u
#define INPUT ((volatile const short*)0x20003800u)
#define LABEL ((volatile short*)0x20004000u)
#define STATS ((volatile u*)0x20004800u)
#ifdef TRACE_PASSIVE
/* Record isolated outliers and keep trip logic independent of the log size. */
#define MED_LABEL ((volatile short*)0x20004a00u)
#define EVENT ((volatile h*)0x20005000u)
#define VMRING ((volatile h*)0x20004c00u)
static void event(u j,u ch,u a,u b,u c,u seq){
 u i=M[5];
 if(i>=256)return;
 volatile h *p=EVENT+i*6;
 p[0]=j;p[1]=ch;p[2]=a;p[3]=b;p[4]=c;p[5]=seq;
 M[5]=i+1;
}
static int signed_med(u i){
 return (int)median3(INPUT[i]+32768,INPUT[i-2]+32768,INPUT[i-4]+32768)-32768;
}
#endif
/* Scaled inverse of the 35mm XY matrix; only the dominant-axis direction.
 * Result labels +/-1 for +/-X, +/-2 for +/-Y, followed by four A signs.
 * The labels never reach any peripheral register. No 28mm calibration assumed. */
static void replay(void){
 for(u k=0;k<144;k++){
  int a=INPUT[2*k],b=INPUT[2*k+1];
  int x=-2070*a+203*b,y=541*a-2527*b;
  int xx=x<0?-x:x,yy=y<0?-y:y;
  int sx=0,sy=0;
  if(xx>yy)sx=(x>0)-(x<0);
  if(yy>xx)sy=(y>0)-(y<0);
  volatile short *p=LABEL+k*5;
  p[0]=sx+2*sy;
  p[1]=-sx+sy;p[2]=sx+sy;p[3]=sx-sy;p[4]=-sx-sy;
#ifdef TRACE_PASSIVE
  /* 36 ticks per independent historical pose. Never mix distinct poses. */
  int d=0;
  if(k%36>=2){
   int hx=signed_med(2*k),hy=signed_med(2*k+1);
   int fx=-2070*hx+203*hy,fy=541*hx-2527*hy;
   int ax=fx<0?-fx:fx,ay=fy<0?-fy:fy;
   if(ax>ay)d=(fx>0)-(fx<0);
   if(ay>ax)d=2*((fy>0)-(fy<0));
  }
  MED_LABEL[k]=d;
#endif
 }
}
static u max2(u a,u b){return a>b?a:b;}
static u run(void){
 if((R(0x40023808)&0xfcff)||bad()||R(ST+4)!=15999||(R(ST)&7)!=5||read_adc(9)>50)return 1;
 replay();M[4]=144;
 R(ADC+8)=0;R(ADC+0x304)=0;
 R(ADC+0x10)=0x12492492;R(ADC+0xc)=0x12492;R(ADC+8)=1;
 R(ST+8)=0;
 if(!tick()||!tick()||!tick())return 2;
 for(u j=0;j<10000;j++){
  volatile h *p=ROW+24*(j/5);
  off();
  if(!tick())return 3;
  u begin=15999-R(ST+8);
  if(bad()||(R(K+16)&1))return 4;
  if(j%5==0){for(u i=0;i<24;i++)p[i]=0;p[21]=4095;}
  p[23]=max2(p[23],begin);
  for(u ch=1;ch<=3;ch++){
   u sum=0,lo=4096,hi=0;
   for(u k=0;k<8;k++){
    u v=read_adc(ch);
    if(v>4095)return 5;
    sum+=v;if(v<lo)lo=v;if(v>hi)hi=v;
   }
   u trimmed=(sum-hi-lo+3)/6;
   p[ch-1]+=trimmed;
   if(ch==3){
    if(trimmed<p[21])p[21]=trimmed;
    p[22]=max2(p[22],trimmed);
   }
  }
  /* Rotate which of the four channels immediately follows the Z sensor. */
  for(u n=0;n<4;n++){
   u w=(j+n)&3;
   u a=read_adc(10+w),b=read_adc(10+w),c=read_adc(10+w);
   u high=max2(a,max2(b,c)),mid=median3(a,b,c);
   if(high>4095)return 6;
   p[3+w]=max2(p[3+w],high);
   p[7+w]=max2(p[7+w],mid);
   volatile u *stat=STATS+w*8+(n?4:0);
   stat[0]++;stat[1]+=(a>30);stat[2]+=(b>30)+(c>30);stat[3]+=(mid>30);
#ifdef TRACE_PASSIVE
   if(high>30)event(j,10+w,a,b,c,n);
#endif
  }
  static const u therm[4]={14,15,5,7};
  for(u i=0;i<4;i++){
   u t=read_adc(therm[i]);if(t>4095)return 9;
   p[11+i]+=t;
  }
  u a=read_adc(9),b=read_adc(9),c=read_adc(9);
  u vm=max2(a,max2(b,c));
#ifdef TRACE_PASSIVE
  volatile h *ring=VMRING+3*(j%16);
  ring[0]=a;ring[1]=b;ring[2]=c;
  if(vm>30)event(j,9,a,b,c,4);
#endif
  p[15]=max2(vm,p[15]);p[16]+=median3(a,b,c);
  p[18]|=bad();p[19]|=(R(K+16)&1);
  u end=15999-R(ST+8);
  p[17]=max2(p[17],end);
  p[20]++;M[2]=j+1;
  if(p[18]||p[19]||vm>100){
   off();
#ifdef TRACE_PASSIVE
   /* Latch stop before the six extra passive samples. No return to loop. */
   if(!p[18]&&!p[19]&&vm>100){
    for(u i=0;i<6;i++)VMRING[48+i]=read_adc(9);
    M[6]=6;
   }
#endif
   return 7;
  }
  if((R(ST)&0x10000)||begin>500||end<=begin)return 8;
 }
 return 0;
}
__attribute__((section("entry"),used,noreturn)) void bench(void){
 off();M[0]=M[1]=M[2]=M[4]=0;
 M[1]=run();off();M[3]=bad();M[0]=0x41504153;
 __asm volatile("dsb\n bkpt #0");
 for(;;){}
}

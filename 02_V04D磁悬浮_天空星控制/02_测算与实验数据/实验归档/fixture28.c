/* Restrained 137 g / nominal 28 mm only. The base and floater are fixed
 * relative to each other in all directions. SRAM, 16 MHz GD32F407VE.
 * One KEY release > press > release after entry. KEY also stops the scan.
 * No position control, retrigger or Flash programming. All pins normally low.
 * Timer one-shot, mapping and record ABI from phase_scan.c (empty bench).
 * This test specifically rejects an empty base. No automatic retries.
 */
#ifndef POWER_TEST
#define POWER_TEST 0
#endif
#if POWER_TEST != 0 && POWER_TEST != 1
#error "Invalid bench mode"
#endif
typedef unsigned int u;
#define R(a) (*(volatile u*)(a))
#define BIT(n) (1u<<(n))
#define A 0x40020000u
#define E 0x40021000u
#define D 0x40020c00u
#define ADC 0x40012000u
#define CLK 0x40023800u
#define T0 0x40010000u
#define T3 0x40000800u
#define ST 0xe000e010u
#define RESULT ((volatile u*)0x20006000u)
#define DOFF 0xf000u
#define EOFF 0x6a80u
#define ENABLE BIT(7)
#define ROW 16
#define NREP 12

static void off(void){
 R(E+0x28)=EOFF; R(D+0x28)=DOFF;
}
static void mode(u port,u pin,u v){
 u sh=pin*2;
 R(port)=(R(port)&~(3u<<sh))|(v<<sh);
}
__attribute__((noinline)) static u sample(u ch){
 R(ADC+0x34)=ch; R(ADC)=0; R(ADC+8)=1|BIT(30);
 for(u j=0;j<800;j++)if(R(ADC)&2)return R(ADC+0x4c)&4095;
 return 65535;
}
static u mean(u ch){
 u a=0;
 for(u i=0;i<8;i++)a+=sample(ch);
 return (a+4)>>3;
}
static u pins(void){
 return (R(E+0x10)&EOFF)|((R(D+0x10)&DOFF)<<4);
}
static u healthy(void){return ((R(D+16)>>8)&15)==15;}

static u voltage(u v){
 return POWER_TEST?(v>=683 && v<=734):(v<35);
}
static u key(void){return R(A+16)&1;}
static u delay_ms(u count){
 R(ST+8)=0;
 for(u i=0;i<count;i++){
  u n=50000;
  while(!(R(ST)&BIT(16)))if(!--n)return 0;
 }
 return 1;
}

/* Average the central six, also require an absolute range and a small
 * difference from the pre-key anchor. Invalid conversions abort. */
static u robust(u ch){
 u a=0,lo=4096,hi=0;
 for(u k=0;k<8;k++){
  u v=sample(ch);if(v>4095)return 65535;
  a+=v;if(v<lo)lo=v;if(v>hi)hi=v;
 }
 return (a-lo-hi+3)/6;
}
static u distance(u a,u b){return a>=b?a-b:b-a;}
static u fixed_base(u init){
 static const u expected[3]={2100,2078,2207};
 for(u i=0;i<3;i++){
  u code=robust(i+1);
  if(distance(code,expected[i])>10)return 0;
  if(init)RESULT[5+i]=code;
  if(distance(code,RESULT[5+i])>7)return 0;
 }
 return 1;
}
static u idle(void){
 for(u i=10;i<14;i++)if(mean(i)>40)return 0;
 static const u therm[4]={14,15,5,7};
 for(u i=0;i<4;i++){u value=robust(therm[i]);if(value<1850||value>2500)return 0;}
 return 1;
}
#if POWER_TEST
static u consent(void){
 u stage=0,stable=0;
 RESULT[0]=0x4b455931;
 for(u i=0;i<90000;i++){
  off();
  if(!delay_ms(1)||pins()||!healthy())return 2;
  if(i%50==0&&(!voltage(mean(9))||!fixed_base(0)||!idle()))return 3;
  if(key()==(stage&1))stable++;else stable=0;
  if(stable>=35){stage++;stable=0;}
  if(stage==3)return 0;
 }
 return 4;
}
#endif
__attribute__((noinline)) static u probe(u j,u neg,u phase,u live,volatile u* data){
 static const u ep[]={9,11,13,14};
 /* j indexes PC0...PC3. Swap timer channel and AF pin as a pair on PE only.
    Verified on this assembly 2026-12-15 by separate single-input tests. */
 u tc=(!neg&&(j==1||j==2))?3-j:j;
 u port=neg?D:E, pin=neg?12+tc:ep[tc], timer=neg?T3:T0;
 u rst=CLK+(neg?0x20:0x24),ena=rst+0x20,mask=neg?4:1;
 u sh=(pin-8)*4;
 u af=neg?2:1;
 u selected=BIT(pin+(neg?4:0));
 u gate=live?ENABLE:0;
 off();
 data[0]=(live<<12)|(j<<8)|(phase<<4)|neg;
 if(!delay_ms(3)||pins()||!healthy()||key())return 10;
 data[1]=mean(9);
 if(!voltage(data[1])||!fixed_base(0)||!idle())return 11;
 R(ena)|=mask;R(rst)|=mask;R(rst)&=~mask;
 R(timer)=BIT(3);
 R(timer+0x28)=0;
 /* 16 us low then 68 us high, falling autonomously on update. */
 R(timer+0x2c)=1343;
 R(timer+0x34+4*tc)=256;
 R(timer+0x18+4*(tc/2))=0x70u<<(8*(tc&1));
 R(timer+0x20)=BIT(tc*4);
 R(timer+0x14)=1;
 R(timer+0x10)=0;
 if(!neg)R(timer+0x44)=BIT(15);
 R(port+0x24)=(R(port+0x24)&~(15u<<sh))|(af<<sh);
 mode(port,pin,2);
 u ch=1+phase,err=0;
 if(pins()) {err=12;goto done;}
#if POWER_TEST
 if(live)R(E+0x18)=ENABLE;
#endif
 if(!delay_ms(2)||pins()!=gate||!healthy()||!idle()||key()){err=13;goto done;}
 data[2]=mean(9);data[3]=mean(ch);data[4]=mean(j+10);
 if(!voltage(data[2])||data[3]>4095||distance(data[3],RESULT[5+phase])>12||data[4]>40||!healthy()||key()||pins()!=gate||!fixed_base(0)){err=14;goto done;}
 R(timer)=BIT(3)|1;
 u n=2000;
 while(R(timer+0x24)<930 && --n){}
 data[5]=R(timer+0x24);
 data[6]=pins();
 data[7]=sample(10+j);
 data[8]=R(timer+0x24);
 data[9]=sample(ch);
 data[10]=R(timer+0x24);
 u b=2000;
 while((R(timer)&1)&&--b){}
 data[11]=pins();
 data[12]=R(timer+0x10);
 data[13]=healthy();
 off();
 data[14]=sample(ch);
 if(!n||!b||data[5]<930||data[5]>1030||data[6]!=(selected|gate)||data[11]!=gate||!(data[12]&1)||!data[13]||data[8]<=data[5]||data[10]<=data[8]||data[10]>=1343)err=15;
 else if(data[7]>185||data[9]>4095||data[14]>4095)err=16;
 else if(live&&data[7]<data[4]+22)err=17;
 else if(!live&&data[7]>75)err=18;
done:
 off();R(timer+0x20)=0;R(timer)=0;mode(port,pin,1);off();
 data[15]=mean(9);
 if(err)return err;
 if(!voltage(data[15])||pins()||!healthy())return 19;
 return 0;
}
static u job(void){
 if((R(CLK+8)&0xfcffu)!=0||pins()||!healthy()||R(ST+4)!=15999||(R(ST)&7)!=5||key())return 1;
 R(ADC+8)=0;R(ADC+0x304)=0;
 R(ADC+0x10)=0x12492492; R(ADC+0xc)=0x12492; R(ADC+8)=1;
 if(!delay_ms(3)||!idle()||!voltage(mean(9))||!fixed_base(1))return 5;
 for(u n=0;n<64;n++){
  off();
  if(!delay_ms(2)||pins()||!healthy()||key()||!idle()||!voltage(mean(9))||!fixed_base(0))return 6;
 }
#if POWER_TEST
 u code=consent();
 if(code)return code;
#endif
 RESULT[0]=0x52554e31;
 /* Within each signed pair the two bridge-off observations come first. */
 for(u r=0;r<NREP;r++)for(u h=0;h<3;h++)for(u j=0;j<4;j++){
  for(u pass=0;pass<=POWER_TEST;pass++)for(u order=0;order<2;order++){
   u idx=RESULT[2];
   if(idx>=576)return 20;
   u ec=probe(j,order^(r&1),(h+2)%3,pass,RESULT+8+idx*ROW);
   if(ec)return ec;
   RESULT[2]=idx+1;
  }
 }
 if(!delay_ms(4)||pins()||!healthy()||!idle()||!voltage(mean(9))||!fixed_base(0))return 21;
 return 0;
}
__attribute__((section("entry"),used,noreturn)) void bench(void){
 off();RESULT[0]=0;RESULT[1]=0;RESULT[2]=0;RESULT[3]=POWER_TEST;
 RESULT[1]=job();off();RESULT[4]=pins();RESULT[0]=0x454e4431;
 __asm volatile("dsb\n bkpt #0");
 for(;;){}
}

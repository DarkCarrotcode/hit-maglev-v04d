/* The default diagnostic and the former monitor builds never enable a bridge.
 * V04D_A12 selects H12 keyed, supervised continuous XY regulation.
 * V04D_A6 selects a separate, keyed 6.3 V fixture test with real output.
 * GD32F407VE, IRC16M.
 * No vendor startup or C runtime. Stack grows down from end of SRAM0+1.
 * SWD @ 0x20000000 and TX-only USART0 PA9 115200 8N1.
 * KEY is preview-only except in the explicitly selected A6 or A12 fixture build.
 */
typedef unsigned int u32;
#define REG(a) (*(volatile u32 *)(a))
#define BIT(n) (1u<<(n))
#define A 0x40020000u
#define B 0x40020400u
#define C 0x40020800u
#define D 0x40020c00u
#define E 0x40021000u
#define ADC 0x40012000u
#define UART 0x40011000u
#define RCU 0x40023800u
#define DOUT 0xf000u
#define EOUT 0x6a80u  /* PE7,9,11,13,14 */
#define ST 0xe000e010u
#define MB ((volatile u32 *)0x20000000u)
#define N 12
#define MAGIC 0x56443031u
static inline void force_off(void) {
    REG(E+0x28)=EOUT;
    REG(D+0x28)=DOUT;
}
void fault(void) {
    REG(RCU+0x30)|=0x18;
    (void)REG(RCU+0x30);
    for(;;) {force_off();MB[0]=0xdead0001;}
}
void reset(void);
__attribute__((section("vectors"),used)) const u32 vec[16]={
    0x20020000u,(u32)reset,[2 ... 15]=(u32)fault
};
static void mode(u32 port,u32 pin,u32 m){
    u32 sh=2*pin;
    REG(port)=(REG(port)&~(3u<<sh))|(m<<sh);
}
static void setup(void){
    REG(RCU+0x30)|=31;
    (void)REG(RCU+0x30);
    force_off();
    mode(E,7,1);
    for(u32 i=8;i<16;i++) {
        if(EOUT&BIT(i))mode(E,i,1);
        if(DOUT&BIT(i))mode(D,i,1);
    }
    /* PD8..11 stay high impedance (V04D has its own fault pull-ups). */
    mode(A,0,0);
    REG(A+12)=(REG(A+12)&~3u)|2u;
    for(u32 i=0;i<6;i++)mode(C,i,3);
    mode(A,1,3);mode(A,2,3);mode(A,3,3);
    mode(A,5,3);mode(A,7,3);mode(B,1,3);
    REG(RCU+0x44)|=BIT(8)|BIT(4);
    (void)REG(RCU+0x44);
    REG(UART+8)=139; /* 16 MHz / 115200 */
    REG(UART+12)=BIT(13)|BIT(3);
    REG(A+0x24)=(REG(A+0x24)&~0xf0u)|0x70;
    mode(A,9,2);
    REG(ST+4)=15999; REG(ST+8)=0;REG(ST)=5;
}
static void tick(void){while(!(REG(ST)&BIT(16)))force_off();}
static u32 init_adc(void){
#ifdef V04D_A12
    /* Use the final conversion clock and sampling configuration for calibration.
     * Never power cycle ADC0 between its calibration and the first scan. */
    REG(ADC+0x304)=0;
    REG(ADC+4)=0;REG(ADC+0x2c)=0;
    REG(ADC+0xc)=0x12492; REG(ADC+0x10)=0x12492492;
#else
    REG(ADC+0x304)=BIT(16); /* PCLK2 / 4 */
    REG(ADC+4)=0; REG(ADC+0x2c)=0;
    REG(ADC+0xc)=0x3ffff; REG(ADC+0x10)=0x3fffffff;
#endif
    REG(ADC+8)=1;
    tick();tick();tick();
    for(u32 k=8;k>=4;k>>=1){
        REG(ADC+8)=k|1;
        u32 t=200000;
        while(REG(ADC+8)&k){if(!--t)return k;}
    }
    return 0;
}
static u32 read_adc(u32 ch){
    REG(ADC+0x34)=ch; REG(ADC)=0;REG(ADC+8)=1|BIT(30);
    u32 t=10000;
    while(!(REG(ADC)&2))if(!--t)return 0xffff;
    return REG(ADC+0x4c)&4095;
}
#if !defined(V04D_A6) && !defined(V04D_A12)
typedef struct {
    u32 last,stable,valid,held,age,window,second,longkey;
    u32 keycode,events,preview,setting;
} Keys;
static void event(Keys *k,u32 code){k->events++;k->keycode=code;}
static void key(Keys *k,u32 down){
    if(down!=k->last){k->last=down;k->stable=0;}
    if(k->stable<20)k->stable++;
    if(k->stable==20){
        if(!k->valid){if(!down)k->valid=1;return;}
        if(k->held!=down){
            k->held=down;
            if(down){
                k->second=k->window!=0;k->window=0;k->age=0;k->longkey=0;
            }else if(k->longkey){
                if(k->longkey==1){k->preview=1;event(k,3);}
            }else if(k->second){
                if(k->preview&&k->setting>0)k->setting--;
                event(k,2);
            }else{k->window=250;return;}
        }
    }
    if(k->held&&k->age<1000&&++k->age==1000){
        k->window=0;k->setting=1;k->longkey=1;
        if(k->preview){k->preview=0;k->longkey=2;event(k,4);}
    }
    if(k->window&&!--k->window){
        if(k->preview&&k->setting<2)k->setting++;
        event(k,1);
    }
}
#endif
static char *num(char *out,u32 val){
    char a[10];u32 n=0;
    do {a[n++]=(char)('0'+val%10);val/=10;} while(val);
    while(n)*out++=a[--n];
    return out;
}
#if defined(V04D_A12)
#include "a12_board.h"
#elif defined(V04D_A6)
#include "a6_board.h"
#elif defined(V04D_FILTERED_MONITOR)
/* Retain the original diagnostic image by default. Only the separate
 * monitor build uses the 1 kHz measurement front end. */
#include "v04d_runtime.h"
#else
void reset(void){
    __asm volatile("cpsid i");
    MB[0]=0; setup();
    const u32 error=init_adc();
    const static unsigned char channels[N]={1,2,3,10,11,12,13,14,15,5,7,9};
    /* raw ADC order Hall XYZ, currents 1..4, NTC 1..4, VM/11 */
    u32 sum[N],bad=error,ms=0,pos=0,tx=0,length=0;
    char buf[256];
    Keys k;
    for(u32 i=0;i<sizeof(k)/4;i++)((volatile u32*)&k)[i]=0;
    k.setting=1;
    for(u32 i=0;i<N;i++)sum[i]=0;
    for(;;){
        tick();ms++;force_off();
        key(&k,REG(A+16)&1);
        if(!error){
            u32 v=read_adc(channels[pos]);
            if(v>4095){bad|=16;v=0;}
            sum[pos]+=v;
        }
        pos++;if(pos==N)pos=0;
        if(ms%96==0){
            u32 de=REG(D+16),ee=REG(E+16);
            MB[1]=ms-1;
            MB[2]=ms;MB[3]=bad;
            MB[4]=(ee>>7)&1; MB[5]=(ee&(EOUT&~BIT(7)))|(de&DOUT);
            MB[6]=(de>>8)&15;MB[7]=k.held;MB[8]=k.events;MB[9]=k.keycode;
            MB[10]=k.preview;MB[11]=k.setting;
            for(u32 i=0;i<N;i++){MB[i+12]=(sum[i]+4)/8;sum[i]=0;}
            MB[1]=ms; MB[0]=MAGIC;
            char *q=buf;*q++='V';*q++='0';*q++='4';*q++='D';*q++='1';
            for(u32 i=2;i<24;i++){*q++=',';q=num(q,MB[i]);}
            *q++='\r';*q++='\n';length=(u32)(q-buf);tx=0;
        }
        /* The uplink is read-only. No UART command parser or PWM timer. */
        if(tx<length) for(u32 n=0;n<4&&tx<length;n++){
            u32 budget=2500;
            while(!(REG(UART)&BIT(7))&&--budget){}
            if(!budget){bad|=32;break;}
            REG(UART+4)=(unsigned char)buf[tx++];
        }
    }
}
#endif

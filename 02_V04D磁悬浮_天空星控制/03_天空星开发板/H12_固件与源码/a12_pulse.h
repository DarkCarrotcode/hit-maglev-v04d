/* One gated channel at a time. Based on the measured fixture28 timer routing.
 * PWM mode 1 (inactive while CNT < compare), single-pulse stop on update.
 * Releasing PE7 inhibits all channels independently of the selected timer. */
#ifndef A12_PULSE_H
#define A12_PULSE_H
#define ENABLE BIT(7)
#define T0 0x40010000u
#define T3 0x40000800u
#define PINMASK ((REG(E+16)&EOUT)|((REG(D+16)&DOUT)<<4))
#define HEALTHY (((REG(D+16)>>8)&15)==15)
#define BUTTON (REG(A+16)&1u)
typedef struct {u32 base,ip,t1,t2,end,pins,vm,start;} Sense;
#ifdef A12_DRY
#define GATE 0u
#else
#define GATE ENABLE
#endif
static unsigned a12_inputs(unsigned gate){
 unsigned f=HEALTHY?0:VF_NFAULT;
 if(PINMASK!=gate||(REG(E+20)&EOUT)!=gate||(REG(D+20)&DOUT))f|=VF_PINS;
 return f;
}
__attribute__((noinline)) static unsigned one_shot(int cmd,Sense *p){
 if(va_abs(cmd)<4||va_abs(cmd)>7)return LIMIT;
 unsigned j=(unsigned)(va_abs(cmd)-4),neg=cmd<0;
 unsigned tc=(!neg&&(j==1||j==2))?3-j:j;
 unsigned port=neg?D:E,pin=neg?vf_in2_pd[j]:vf_in1_pe[j],timer=neg?T3:T0;
 unsigned rst=RCU+(neg?0x20:0x24),ena=rst+0x20,mask=neg?4:1;
 unsigned sh=(pin-8)*4,af=neg?2:1,selected=BIT(pin+(neg?4:0));
 unsigned f=a12_inputs(GATE);
 if(f||BUTTON)return f|(BUTTON?VF_KEY:0u)|VF_PINS;
 REG(ena)|=mask;REG(rst)|=mask;REG(rst)&=~mask;
 REG(timer)=BIT(3);REG(timer+0x28)=0;
 REG(timer+0x2c)=255+16*WIDTH_US;
 REG(timer+0x34+4*tc)=256;
 REG(timer+0x18+4*(tc/2))=0x70u<<(8*(tc&1));
 REG(timer+0x20)=BIT(tc*4);
 REG(timer+0x14)=1;REG(timer+0x10)=0;
 if(!neg)REG(timer+0x44)=BIT(15);
 REG(port+0x24)=(REG(port+0x24)&~(15u<<sh))|(af<<sh);
 mode(port,pin,2);
 p->vm=read_adc(9);p->base=read_adc(10+j);
#ifdef A12_DRY
 if(p->vm>100)f|=VF_VM;
#else
 if(!a12_in_band(p->vm))f|=VF_VM;
#endif
 if(p->base>40)f|=VF_I;
 if(BUTTON)f|=VF_KEY;
 f|=a12_inputs(GATE);
 if(REG(ST+8)<3000u||(REG(ST)&BIT(16)))f|=VF_TIME;
 if(!f){
  p->start=1;
  REG(timer)=BIT(3)|1;
  u32 wait=1500;
  while(REG(timer+0x24)<442u&&--wait){}
  p->t1=REG(timer+0x24);p->pins=PINMASK;
  p->ip=read_adc(10+j);p->t2=REG(timer+0x24);
  if(p->ip>VF_I_RAW_STOP)f|=VF_I;
#ifndef A12_DRY
  if(p->ip<p->base+25u)f|=FEEDBACK;
#endif
  if(!HEALTHY)f|=VF_NFAULT;
  if(BUTTON)f|=VF_KEY;
  if(f)force_off();
  unsigned b=1500;while((REG(timer)&1u)&&--b){}
  p->end=PINMASK;
  if(!wait||!b||p->t1<442||p->t1>530||p->t2<=p->t1||
     p->t2>=255+16*WIDTH_US||!(REG(timer+0x10)&1))f|=TIMER;
  if(p->pins!=(GATE|selected)||p->end!=(f?0:GATE))f|=VF_PINS;
 }
 if(f)force_off();
 REG(timer+0x20)=0;REG(timer)=0;mode(port,pin,1);
 return f|a12_inputs(f?0:GATE);
}
#endif

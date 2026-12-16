/* 137 g fully restrained fixture. H12 supervised XY regulation at the passive equilibrium.
 * No height actuation or automatic arming. No remote start. */
#ifndef A12_LOGIC_H
#define A12_LOGIC_H
#include "v04d_a_observer.h"
enum { COLD, PLACE, READY, PRESS, WAKE, DRIVE, FINISHED, STOP };
enum { OFF_FAIL=1024, POSITION=2048, FEEDBACK=4096, TIMER=8192, LIMIT=16384,
       EXPIRED=32768 };
enum { BUS_MIN=1287, BUS_MAX=1421, ACTIVE_MS=192, MAX_PULSES=ACTIVE_MS/2,
       WIDTH_US=28, TRACE_MASK=1023 };
typedef struct {
 unsigned state,ms0,up,down,good,flags,n,first,first_ms,issued,hold,idle_event,press_ms,streak,qualified;
 int x0,y0,acc[2],pair[2],smooth[2],fx,fy,initial_error;
 unsigned window_ms,tracking,write_index,used,times[MAX_PULSES];
} A12;
static void a12_trip(A12 *s,unsigned flags,unsigned ms){
 if(!s->flags){s->first=flags;s->first_ms=ms;}
 s->flags|=flags;s->state=STOP;
}
static int a12_in_band(unsigned v){return v>=BUS_MIN&&v<=BUS_MAX;}
static int a12_gate(const A12 *s){return s->state==WAKE||s->state==DRIVE;}
/* Pre-arm check only. No output is possible on the anomalous frame.
 * A single-channel elevated idle median cancels readiness before a KEY
 * press, with all inputs confirmed off. A second event during recheck,
 * elevated readings on two channels, raw-current trips or any fault
 * after commitment are latched. Do not resume or retain a KEY request. */
static unsigned a12_standby(A12 *s,unsigned ms,const VfOut *o,unsigned key){
 if(s->flags||o->flags)return s->flags|o->flags;
 unsigned bad=0;
 for(int j=0;j<4;j++){
  if(o->peak[j]>VF_I_RAW_STOP)return VF_I;
  if(o->med[j]>40)bad++;
 }
 if(!s->hold&&!bad)return 0;
 if((s->state!=PLACE&&s->state!=READY)||s->n||s->issued||key||
    s->up||s->down||bad>1||(bad&&s->hold))return VF_I;
 if(bad){
  s->state=PLACE;s->good=0;s->ms0=0;s->x0=0;s->y0=0;
  s->idle_event=ms;s->hold=1000;
 }else s->hold--;
 return 0;
}
/* Each pair is sampled once per 8 ms block. Signed error accumulation
 * sets pulse density. Both ends of a selected diagonal get opposite pulses.
 * No fixed test force and no integrated bias at a quiet centre. */
static int a12_pair(int *sum,int value){
 if(va_abs(value)<40){*sum=0;return 0;}
 if((*sum<0&&value>0)||(*sum>0&&value<0))*sum=0;
 *sum+=value;
 if(va_abs(*sum)<1000)return 0;
 int dir=*sum<0?-1:1;
 *sum-=1000*dir;
 return dir;
}
/* Return signed J number for one timed pulse, or 0. */
static int a12_next(A12 *s,const VaResult *r,unsigned ms,unsigned key_down,
                   unsigned bus,unsigned all_in,unsigned boot_low,unsigned flags){
 if(s->state==STOP||s->state==FINISHED)return 0;
 if(flags){a12_trip(s,flags,ms);return 0;}
 if(s->hold){s->good=0;return 0;}
 if(s->state==COLD){
  if(ms>3000||bus>=100){a12_trip(s,OFF_FAIL,ms);return 0;}
  if(!boot_low||key_down){s->good=0;return 0;}
  if(++s->good>=200){s->state=PLACE;s->good=0;}
  return 0;
 }
 int in_position=r->near_z && va_abs(r->x)<=5500 && va_abs(r->y)<=5500;
 if(s->state==PLACE){
  if(!all_in||!in_position||key_down){s->good=0;return 0;}
  if(++s->good>=150){s->state=READY;s->ms0=ms;s->x0=r->x;s->y0=r->y;}
  return 0;
 }
 if(!all_in||!in_position||va_abs(r->x-s->x0)>1200||va_abs(r->y-s->y0)>1200){
  if(s->state==READY&&!key_down){s->state=PLACE;s->good=0;return 0;}
  a12_trip(s,(!all_in?VF_VM:0)|(!in_position||all_in?POSITION:0),ms);return 0;
 }
 if(s->state==READY){
  if(ms-s->ms0>=90000){a12_trip(s,EXPIRED,ms);return 0;}
  if(key_down){s->state=PRESS;s->down=1;s->up=0;s->press_ms=ms;s->streak=1;s->qualified=0;}
  return 0;
 }
 if(s->state==PRESS){
  if(ms-s->ms0>=90000||ms-s->press_ms>=1500){a12_trip(s,VF_KEY,ms);return 0;}
  if(key_down){s->up=0;s->down++;if(++s->streak>=250)s->qualified=1;return 0;}
  s->streak=0;
  if(++s->up<35)return 0;
  if(!s->qualified){a12_trip(s,VF_KEY,ms);return 0;}
  s->state=WAKE;s->ms0=ms;return 0;
 }
 if(key_down){a12_trip(s,VF_KEY,ms);return 0;}
 if(s->state==WAKE){
  if(ms-s->ms0<4)return 0;
  s->state=DRIVE;s->ms0=ms;
 }
 if(s->state!=DRIVE){a12_trip(s,LIMIT,ms);return 0;}
 unsigned n=ms-s->ms0;
 /* Watch measured progress rather than declaring success after a fixed delay.
  * These are Hall-derived coordinates, not an independent force measurement. */
 if(!n){s->fx=r->x;s->fy=r->y;}
 else{
  s->fx=va_rdiv(7*s->fx+r->x,8);
  s->fy=va_rdiv(7*s->fy+r->y,8);
 }
 int error=va_abs(s->fx);
 if(va_abs(s->fy)>error)error=va_abs(s->fy);
 /* Move the position guard only toward zero on measured inward motion.
  * Never shift the actual target, accumulate drift, or widen the guard. */
 if(va_abs(s->fx)<va_abs(s->x0))s->x0=s->fx;
 if(va_abs(s->fy)<va_abs(s->y0))s->y0=s->fy;
 if(s->tracking && ms-s->window_ms>=ACTIVE_MS){
  if(error>320 && error*5>s->initial_error*4){
   a12_trip(s,POSITION,ms);return 0;
  }
  s->tracking=0;
 }
 if(!s->tracking && error>320){
  s->window_ms=ms;s->initial_error=error;s->tracking=1;
 }
 /* At rest, finish only an already scheduled opposite half of a pair. */
 if(error<=320 && !(n&3u)){
  s->smooth[0]=s->smooth[1]=s->pair[0]=s->pair[1]=s->acc[0]=s->acc[1]=0;
 }
 /* Only filter the position demand. Never filter fault or cutout decisions. */
 for(unsigned k=0;k<2;k++)
  s->smooth[k]=n?va_rdiv(3*s->smooth[k]+r->w[k],4):r->w[k];
 if(n&1)return 0;
 unsigned d=(n>>2)&1;
 if(!(n&2))s->pair[d]=error<=320?0:a12_pair(&s->acc[d],s->smooth[d]);
 int cmd=(n&2)?-(int)(6+d)*s->pair[d]:(int)(4+d)*s->pair[d];
 /* Keep at most one old full burst of 96 pulses in ANY rolling second.
  * Split pairs are cut off immediately on a fault. No backlogged requests. */
 if(cmd){
  if(s->used==MAX_PULSES && ms-s->times[s->write_index]<1000u){
   a12_trip(s,LIMIT,ms);return 0;
  }
  if(s->used<MAX_PULSES)s->used++;
  s->times[s->write_index]=ms;
  if(++s->write_index==MAX_PULSES)s->write_index=0;
  ++s->issued;
 }
 return cmd;
}
#endif

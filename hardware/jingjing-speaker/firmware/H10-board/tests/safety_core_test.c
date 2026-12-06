#include <assert.h>
#include <stdio.h>
#include "safety_core.h"
int main(void){
    h10_safety_t s;unsigned checks=0;
#define T(x) do{assert(x);checks++;}while(0)
    h10_reset(&s,0x1234);T(!s.pa_permit&&!s.initialized&&!s.raw_capture);
    T(!h10_arm(&s,0x1234,0));T(!h10_tone(&s,0x1234,0));
    s.initialized=true;T(!h10_tone(&s,0x1234,1));
    T(!h10_arm(&s,0xdead,2));T(!s.pa_permit);
    T(h10_arm(&s,0x1234,10));T(!s.pa_permit);
    T(!h10_tone(&s,0x1234,10000010));T(!s.pa_permit);
    T(h10_arm(&s,0x1234,20));T(h10_tone(&s,0x1234,30));
    T(h10_tick(&s,2000029));T(!h10_tick(&s,2000030));
    T(!h10_tone(&s,0x1234,2000040));
    T(h10_arm(&s,0x1234,3000000));T(h10_tone(&s,0x1234,3000010));
    s.raw_capture=true;uint32_t generation=s.generation;h10_cancel(&s);
    T(!s.pa_permit&&!s.raw_capture&&s.armed_until_us==0&&s.tone_until_us==0);
    T(s.generation==generation+1);T(!h10_tick(&s,3000020));
    T(h10_arm(&s,0x1234,4000000));T(h10_tone(&s,0x1234,4000010));h10_fault(&s);
    T(s.fault&&!s.pa_permit&&!h10_arm(&s,0x1234,4000020));
    h10_reset(&s,0xabcd);s.initialized=true;
    T(!h10_tone(&s,0x1234,0));T(!h10_arm(&s,0x1234,0));T(!s.pa_permit);
    const int16_t raw[]={1,3,2,4,11,13,12,14};int16_t mmr[6]={0};h10_mmr(raw,mmr,2);
    T(mmr[0]==1&&mmr[1]==2&&mmr[2]==3&&mmr[3]==11&&mmr[4]==12&&mmr[5]==13);
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"host native C safety state machine; not ESP32/device/codec/USB test\"}\n",checks);
    return 0;
}

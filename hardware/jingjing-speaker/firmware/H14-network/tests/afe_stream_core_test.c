#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "afe_stream_core.h"
static unsigned checks;
#define T(x) do{assert(x);checks++;}while(0)
int main(void){
 h11_stream_gate_t s;const uint8_t slots[3]={0,2,1},duplicate[3]={0,0,1},outside[3]={0,1,4};
 h11_gate_reset(&s,0x1234);T(!s.active&&s.generation==0);
 T(!h11_gate_begin(&s,0x1234,slots,false));T(!s.active);
 T(!h11_gate_begin(&s,0x1111,slots,true));T(!s.active);
 T(!h11_gate_begin(&s,0x1234,duplicate,true));T(!h11_gate_begin(&s,0x1234,outside,true));
 T(h11_gate_begin(&s,0x1234,slots,true));uint32_t old=s.generation;
 T(h11_gate_accept(&s,old,true,true));T(!h11_gate_accept(&s,old,false,true));T(!h11_gate_accept(&s,old,true,false));
 T(!h11_gate_timed_out(&s,old,100,5000099));T(h11_gate_timed_out(&s,old,100,5000100));
 T(!h11_gate_timed_out(&s,old,100,99));
 T(h11_gate_begin(&s,0x1234,slots,true));uint32_t current=s.generation;
 T(!h11_gate_accept(&s,old,true,true));
 T(!h11_gate_cancel_if_generation(&s,old));T(s.active&&s.generation==current);
 T(!h11_gate_timed_out(&s,old,0,6000000));
 T(h11_gate_cancel_if_generation(&s,current));T(!s.active&&s.generation==current+1);
 T(!h11_gate_accept(&s,current,true,true));T(!h11_gate_timed_out(&s,s.generation,0,6000000));
 T(h11_gate_begin(&s,0x1234,slots,true));h11_gate_reset(&s,0x5678);
 T(!h11_gate_begin(&s,0x1234,slots,true));T(!s.active);
 T(h11_gate_begin(&s,0x5678,slots,true));
 const uint8_t raw[16]={0x00,0x80,0xff,0x7f,0xff,0xff,0x34,0x12,1,0,2,0,3,0,4,0};
 int16_t dst[8]={777,777,777,777,777,777,777,777};
 T(h11_map_raw4_le(raw,16,slots,dst,6));
 T(dst[0]==-32768&&dst[1]==-1&&dst[2]==32767&&dst[3]==1&&dst[4]==3&&dst[5]==2);T(dst[6]==777&&dst[7]==777);
 T(!h11_map_raw4_le(raw,15,slots,dst,6));T(!h11_map_raw4_le(raw,16,slots,dst,5));
 T(!h11_map_raw4_le(raw,0,slots,dst,6));T(!h11_map_raw4_le(NULL,16,slots,dst,6));
 T(!h11_map_raw4_le(raw,16,NULL,dst,6));T(!h11_map_raw4_le(raw,16,duplicate,dst,6));
 T(!h11_map_raw4_le(raw,16,outside,dst,6));T(!h11_map_raw4_le(raw,16,slots,NULL,6));
 for(unsigned a=0;a<4;a++)for(unsigned b=0;b<4;b++)for(unsigned c=0;c<4;c++)if(a!=b&&b!=c&&a!=c){
   uint8_t order[3]={(uint8_t)a,(uint8_t)b,(uint8_t)c};T(h11_map_raw4_le(raw+8,8,order,dst,3));T(dst[0]==(int)a+1&&dst[1]==(int)b+1&&dst[2]==(int)c+1);
 }
 printf("{\"passed\":true,\"checks\":%u,\"scope\":\"host C mapping/generation/deadline; no DSP, RTOS concurrency, device or acoustic test\"}\n",checks);
 return 0;
}

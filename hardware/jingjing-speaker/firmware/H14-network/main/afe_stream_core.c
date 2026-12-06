#include "afe_stream_core.h"
#include <string.h>
static bool slots_ok(const uint8_t *s){return s&&s[0]<4&&s[1]<4&&s[2]<4&&s[0]!=s[1]&&s[0]!=s[2]&&s[1]!=s[2];}
void h11_gate_reset(h11_stream_gate_t *s,uint32_t nonce){memset(s,0,sizeof(*s));s->nonce=nonce;}
void h11_gate_cancel(h11_stream_gate_t *s){s->active=false;s->generation++;memset(s->slots,0,sizeof(s->slots));}
bool h11_gate_begin(h11_stream_gate_t *s,uint32_t nonce,const uint8_t slots[3],bool operator_attested){
    h11_gate_cancel(s);if(nonce!=s->nonce||!operator_attested||!slots_ok(slots))return false;
    memcpy(s->slots,slots,3);s->active=true;return true;
}
bool h11_gate_accept(const h11_stream_gate_t *s,uint32_t generation,bool mic_run,bool privacy_unchanged){return s->active&&s->generation==generation&&mic_run&&privacy_unchanged;}
bool h11_map_raw4_le(const uint8_t *raw,size_t raw_bytes,const uint8_t slots[3],int16_t *mmr,size_t out_samples){
    if(!raw||!mmr||raw_bytes==0||raw_bytes%8||!slots_ok(slots)||raw_bytes/8>out_samples/3)return false;
    for(size_t f=0;f<raw_bytes/8;f++)for(unsigned c=0;c<3;c++){
        const uint8_t *p=raw+f*8+slots[c]*2;uint16_t u=(uint16_t)p[0]|((uint16_t)p[1]<<8);
        mmr[f*3+c]=(int16_t)(u<32768?(int)u:(int)u-65536);
    }return true;
}

bool h11_gate_cancel_if_generation(h11_stream_gate_t *s,uint32_t generation){
    if(s->generation!=generation)return false;
    h11_gate_cancel(s);return true;
}
bool h11_gate_timed_out(const h11_stream_gate_t *s,uint32_t owner,int64_t started_us,int64_t now_us){
    return s->active&&s->generation==owner&&now_us>=started_us&&now_us-started_us>=5000000;
}

#include "safety_core.h"
#include <string.h>
void h10_reset(h10_safety_t *s,uint32_t nonce){memset(s,0,sizeof(*s));s->boot_nonce=nonce;}
void h10_cancel(h10_safety_t *s){s->pa_permit=false;s->raw_capture=false;s->armed_until_us=0;s->tone_until_us=0;s->generation++;}
void h10_fault(h10_safety_t *s){h10_cancel(s);s->fault=true;}
bool h10_arm(h10_safety_t *s,uint32_t nonce,int64_t now){
    h10_cancel(s);
    if(!s->initialized||s->fault||nonce!=s->boot_nonce)return false;
    s->armed_until_us=now+10000000;return true;
}
bool h10_tone(h10_safety_t *s,uint32_t nonce,int64_t now){
    if(!s->initialized||s->fault||nonce!=s->boot_nonce||now>=s->armed_until_us){h10_cancel(s);return false;}
    s->armed_until_us=0;s->tone_until_us=now+2000000;s->pa_permit=true;return true;
}
bool h10_tick(h10_safety_t *s,int64_t now){
    if(s->fault||!s->initialized||now>=s->tone_until_us)s->pa_permit=false;
    return s->pa_permit;
}
void h10_mmr(const int16_t *r,int16_t *m,unsigned frames){
    for(unsigned i=0;i<frames;i++){m[3*i]=r[4*i];m[3*i+1]=r[4*i+2];m[3*i+2]=r[4*i+1];}
}

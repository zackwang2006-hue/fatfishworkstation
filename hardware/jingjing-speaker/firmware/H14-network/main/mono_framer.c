#include "mono_framer.h"
#include <string.h>
static void u16(uint8_t *p,uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static void u32(uint8_t *p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}
static uint16_t get16(const uint8_t *p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static uint32_t get32(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
void h13_framer_reset(h13_framer_t *f){memset(f,0,sizeof(*f));}
void h13_framer_revoke(h13_framer_t *f){memset(f->partial,0,sizeof(f->partial));f->partial_samples=0;f->state=H13_REVOKED;f->sink=NULL;f->sink_context=NULL;}
void h13_framer_reconnect(h13_framer_t *f,uint32_t session,uint32_t generation){h13_framer_reset(f);f->session=session;f->generation=generation;f->state=H13_REVOKED;}
bool h13_framer_begin(h13_framer_t *f,uint32_t session,uint32_t generation,uint32_t samples,h13_frame_sink_t sink,void *context){
 if(f->state!=H13_IDLE&&f->session==session&&generation<=f->generation)return false;
 h13_framer_reset(f);if(!session||!generation||!samples||samples>H13_MAX_CAPTURE_SAMPLES||!sink)return false;
 f->session=session;f->generation=generation;f->target_samples=samples;f->sink=sink;f->sink_context=context;f->state=H13_ACTIVE;return true;
}
static bool current(const h13_framer_t *f,uint32_t session,uint32_t generation){return f->state==H13_ACTIVE&&f->session==session&&f->generation==generation;}
static h13_frame_result_t reject(h13_framer_t *f,h13_frame_result_t result){h13_framer_revoke(f);f->state=H13_FAILED;return result;}
bool h13_frame_decode_header(const uint8_t *wire,size_t length,h13_frame_ack_t *id,bool *tail){
 if(!wire||!id||!tail||length<H13_HEADER_BYTES||memcmp(wire,"H13F",4)||wire[4]!=1||wire[5]>1)return false;
 const uint16_t n=get16(wire+6);if(!n||n>320||length!=20u+2u*n||((wire[5]!=0)!=(n<320)))return false;
 id->session=get32(wire+8);id->generation=get32(wire+12);id->sequence=get32(wire+16);id->sample_count=n;*tail=wire[5]!=0;
 return id->session&&id->generation;
}
static h13_frame_result_t emit(h13_framer_t *f,bool tail){
 uint8_t wire[H13_MAX_WIRE_BYTES]={0};const uint32_t session=f->session,generation=f->generation,sequence=f->next_sequence;const uint16_t n=f->partial_samples;
 memcpy(wire,"H13F",4);wire[4]=1;wire[5]=tail?1:0;u16(wire+6,n);u32(wire+8,session);u32(wire+12,generation);u32(wire+16,sequence);
 for(unsigned i=0;i<n;i++)u16(wire+20+2*i,(uint16_t)f->partial[i]);
 h13_frame_ack_t ack={0};bool accepted=f->sink(f->sink_context,wire,20u+2u*n,&ack);memset(wire,0,sizeof(wire));
 /* Reentrant cancellation/reconnect while sink is awaiting an ACK may have opened a new context. */
 if(!current(f,session,generation))return H13_STALE;
 if(!accepted)return reject(f,H13_SINK_REJECT);
 if(ack.session!=session||ack.generation!=generation||ack.sequence!=sequence||ack.sample_count!=n)return reject(f,H13_ACK_REJECT);
 f->next_sequence++;f->emitted_samples+=n;memset(f->partial,0,sizeof(f->partial));f->partial_samples=0;return H13_OK;
}
h13_frame_result_t h13_framer_push(h13_framer_t *f,uint32_t session,uint32_t generation,const int16_t *samples,size_t count){
 if(!current(f,session,generation))return H13_STALE;
 if(!samples||!count)return reject(f,H13_INVALID);
 if(count>H13_MAX_CHUNK_SAMPLES||count>f->target_samples-f->total_samples)return reject(f,H13_LIMIT);
 size_t pos=0;
 while(pos<count){size_t n=count-pos;if(n>H13_FRAME_SAMPLES-f->partial_samples)n=H13_FRAME_SAMPLES-f->partial_samples;
  memcpy(f->partial+f->partial_samples,samples+pos,n*sizeof(*samples));f->partial_samples+=(uint16_t)n;f->total_samples+=(uint32_t)n;pos+=n;
  if(f->partial_samples==H13_FRAME_SAMPLES){h13_frame_result_t r=emit(f,false);if(r!=H13_OK)return r;}
 }
 return H13_OK;
}
h13_frame_result_t h13_framer_finish(h13_framer_t *f,uint32_t session,uint32_t generation){
 if(!current(f,session,generation))return H13_STALE;
 if(f->total_samples!=f->target_samples)return reject(f,H13_INVALID);
 if(f->partial_samples){h13_frame_result_t r=emit(f,true);if(r!=H13_OK)return r;}
 if(f->emitted_samples!=f->total_samples)return reject(f,H13_INVALID);
 f->state=H13_COMPLETE;return H13_OK;
}

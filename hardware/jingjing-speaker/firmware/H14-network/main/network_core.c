#include "network_core.h"
#include <string.h>
static void w32(uint8_t *p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(i*8));}
static uint32_t r32(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
void h14_network_reset(h14_network_t *n){memset(n,0,sizeof(*n));}
void h14_network_revoke(h14_network_t *n){
 n->state=H14_NET_REVOKED;n->token++;n->busy=false;n->count=0;n->head=0;
 memset(n->ring,0,sizeof(n->ring));memset(&n->inflight,0,sizeof(n->inflight));
}
static bool current_id(const h14_network_t *n,uint32_t s,uint32_t g){return n->state==H14_NET_ACTIVE&&n->session==s&&n->generation==g;}
static bool put(h14_network_t *n,const h14_message_t *m){
 if(n->count==H14_QUEUE_SLOTS){h14_network_revoke(n);return false;}
 n->ring[(n->head+n->count)%H14_QUEUE_SLOTS]=*m;n->count++;if(n->count>n->high_water)n->high_water=n->count;return true;
}
static void control(h14_message_t *m,uint8_t kind,uint32_t s,uint32_t g,uint32_t first,uint32_t second,uint32_t token){
 memset(m,0,sizeof(*m));m->kind=kind;m->session=s;m->generation=g;m->token=token;m->length=24;
 memcpy(m->wire,kind==H14_SESSION?"H14S":"H14E",4);m->wire[4]=1; /* intent0 + reserved0 */
 w32(m->wire+8,s);w32(m->wire+12,g);w32(m->wire+16,first);w32(m->wire+20,second);
 m->sequence=kind==H14_SESSION?0:first;m->samples=kind==H14_SESSION?first:second;
}
bool h14_network_begin(h14_network_t *n,uint32_t s,uint32_t g,uint32_t target){
 if(n->state==H14_NET_ACTIVE||!s||!g||target<H14_MIN_SAMPLES||target>H14_MAX_SAMPLES)return false;
 if(n->state!=H14_NET_IDLE&&n->session==s&&g<=n->generation)return false;
 uint32_t token=n->token+1;memset(n,0,sizeof(*n));n->token=token;n->session=s;n->generation=g;n->target=target;n->state=H14_NET_ACTIVE;
 h14_message_t m;control(&m,H14_SESSION,s,g,target,16000,token);return put(n,&m);
}
bool h14_network_enqueue_frame(h14_network_t *n,const uint8_t *wire,size_t length){
 h13_frame_ack_t a;bool tail;
 if(!h13_frame_decode_header(wire,length,&a,&tail))return false;
 if(!current_id(n,a.session,a.generation))return false; /* Stale input cannot revoke a new context. */
 if(n->end_queued||n->tail_seen||a.sequence!=n->produced_frames||a.sample_count>n->target-n->produced_samples){h14_network_revoke(n);return false;}
 h14_message_t m={.session=a.session,.generation=a.generation,.token=n->token,.sequence=a.sequence,.samples=a.sample_count,.length=(uint16_t)length,.kind=H14_FRAME};
 memcpy(m.wire,wire,length);if(!put(n,&m))return false;n->produced_frames++;n->produced_samples+=a.sample_count;n->tail_seen=tail;return true;
}
bool h14_network_end(h14_network_t *n,uint32_t s,uint32_t g){
 if(!current_id(n,s,g))return false;
 if(n->end_queued||n->produced_samples!=n->target){h14_network_revoke(n);return false;}
 h14_message_t m;control(&m,H14_END,s,g,n->produced_frames,n->produced_samples,n->token);
 if(!put(n,&m))return false;
 n->end_queued=true;return true;
}
bool h14_network_take(h14_network_t *n,h14_message_t *m){
 if(n->state!=H14_NET_ACTIVE||n->busy||!n->count)return false;
 *m=n->ring[n->head];memset(&n->ring[n->head],0,sizeof(n->ring[n->head]));n->head=(n->head+1)%H14_QUEUE_SLOTS;n->count--;
 n->inflight=*m;n->busy=true;return true;
}
bool h14_network_is_current(const h14_network_t *n,const h14_message_t *m){
 return current_id(n,m->session,m->generation)&&m->token==n->token&&n->busy&&n->inflight.kind==m->kind&&n->inflight.sequence==m->sequence;
}
void h14_receipt_encode(const h14_message_t *m,uint8_t out[24]){
 memset(out,0,24);memcpy(out,"H14A",4);out[4]=1;out[5]=m->kind;w32(out+8,m->session);w32(out+12,m->generation);w32(out+16,m->sequence);w32(out+20,m->samples);
}
void h14_cancel_encode(uint32_t s,uint32_t g,uint8_t out[16]){
 memset(out,0,16);memcpy(out,"H14C",4);out[4]=1;w32(out+8,s);w32(out+12,g);
}
bool h14_network_ack(h14_network_t *n,const h14_message_t *m,const uint8_t *ack,size_t length,bool transport_ok){
 if(!h14_network_is_current(n,m))return false;
 if(!transport_ok||!ack||length!=24||memcmp(ack,"H14A",4)||ack[4]!=1||ack[5]!=m->kind||ack[6]||ack[7]||r32(ack+8)!=m->session||r32(ack+12)!=m->generation||r32(ack+16)!=m->sequence||r32(ack+20)!=m->samples){h14_network_revoke(n);return false;}
 if(m->kind==H14_SESSION){if(n->session_acked){h14_network_revoke(n);return false;}n->session_acked=true;}
 else if(m->kind==H14_FRAME){if(!n->session_acked||m->sequence!=n->acked_frames){h14_network_revoke(n);return false;}n->acked_frames++;n->acked_samples+=m->samples;}
 else if(m->kind==H14_END){if(!n->session_acked||n->acked_frames!=m->sequence||n->acked_samples!=m->samples){h14_network_revoke(n);return false;}n->state=H14_NET_COMPLETE;}
 else {h14_network_revoke(n);return false;}
 n->busy=false;memset(&n->inflight,0,sizeof(n->inflight));return true;
}

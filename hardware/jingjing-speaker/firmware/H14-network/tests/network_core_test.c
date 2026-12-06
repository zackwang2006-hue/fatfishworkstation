#include "network_core.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static unsigned checks;
#define T(x) do{assert(x);checks++;}while(0)
typedef struct {h14_network_t *network;FILE *stream;FILE *pcm;bool drain;unsigned records;h13_framer_t framer;} fixture_t;
static void record(fixture_t *f,const h14_message_t *m){
 if(f->stream){uint8_t n[2]={(uint8_t)m->length,(uint8_t)(m->length>>8)};T(fwrite(n,1,2,f->stream)==2);T(fwrite(m->wire,1,m->length,f->stream)==m->length);}f->records++;
}
static void drain(fixture_t *f){h14_message_t m;while(h14_network_take(f->network,&m)){uint8_t a[24];record(f,&m);h14_receipt_encode(&m,a);T(h14_network_ack(f->network,&m,a,24,true));}}
static bool sink(void *arg,const uint8_t *wire,size_t size,h13_frame_ack_t *ack){
 fixture_t *f=arg;bool tail;T(h13_frame_decode_header(wire,size,ack,&tail));bool ok=h14_network_enqueue_frame(f->network,wire,size);if(f->drain)drain(f);return ok;
}
static int16_t sample(unsigned i){return (int16_t)((int)(i*997u%65536u)-32768);}
static void normal(fixture_t *f,unsigned samples,unsigned chunk){
 h14_network_reset(f->network);h13_framer_reset(&f->framer);T(h14_network_begin(f->network,0x12345678,9,samples));drain(f);
 T(h13_framer_begin(&f->framer,0x12345678,9,samples,sink,f));int16_t input[4096];
 for(unsigned i=0;i<samples;){unsigned n=samples-i;if(n>chunk)n=chunk;for(unsigned j=0;j<n;j++){input[j]=sample(i+j);if(f->pcm){uint16_t v=(uint16_t)input[j];uint8_t b[2]={(uint8_t)v,(uint8_t)(v>>8)};T(fwrite(b,1,2,f->pcm)==2);}}
  T(h13_framer_push(&f->framer,0x12345678,9,input,n)==H13_OK);i+=n;T(f->network->count<=8);
 }
 T(h13_framer_finish(&f->framer,0x12345678,9)==H13_OK);T(h14_network_end(f->network,0x12345678,9));drain(f);
 T(f->network->state==H14_NET_COMPLETE);T(f->network->acked_samples==samples);T(f->network->acked_frames==(samples+319)/320);
}
int main(int argc,char **argv){
 h14_network_t net;fixture_t f={.network=&net,.drain=true};
 unsigned samples[]={1600,1601,1919,1920,2237,16000};unsigned chunks[]={1,127,320,512,4096};
 for(unsigned i=0;i<6;i++)for(unsigned j=0;j<5;j++)normal(&f,samples[i],chunks[j]);
 h14_message_t m;uint8_t ack[24];
 for(unsigned bad=0;bad<10;bad++){
  h14_network_reset(&net);T(h14_network_begin(&net,10,11,1600));T(h14_network_take(&net,&m));h14_receipt_encode(&m,ack);
  if(bad<8)ack[(unsigned[]){0,4,5,6,8,12,16,20}[bad]]^=1;
  T(!h14_network_ack(&net,&m,ack,bad==8?23:24,bad!=9));T(net.state==H14_NET_REVOKED);T(net.count==0);
 }
 // Cancel/reconnect while a request awaits: old receipt cannot adopt the fresh state.
 h14_network_reset(&net);T(h14_network_begin(&net,20,1,1600));T(h14_network_take(&net,&m));h14_receipt_encode(&m,ack);h14_network_revoke(&net);
 T(h14_network_begin(&net,21,2,1600));T(!h14_network_ack(&net,&m,ack,24,true));T(net.state==H14_NET_ACTIVE&&net.session==21&&net.count==1&&!net.session_acked);
 h14_network_revoke(&net);T(!h14_network_take(&net,&m));T(!h14_network_begin(&net,21,2,1600));T(h14_network_begin(&net,21,3,1600));
 // No draining: eight records fill, ninth rejects/revokes instead of waiting or dropping a frame.
 h14_network_reset(&net);T(h14_network_begin(&net,30,1,3200));f.drain=false;h13_framer_reset(&f.framer);T(h13_framer_begin(&f.framer,30,1,3200,sink,&f));int16_t block[320]={0};
 for(unsigned i=0;i<7;i++)T(h13_framer_push(&f.framer,30,1,block,320)==H13_OK);
 T(net.count==8);T(h13_framer_push(&f.framer,30,1,block,320)==H13_SINK_REJECT);T(net.state==H14_NET_REVOKED&&net.count==0);
 for(unsigned i=0;i<sizeof(net.ring);i++)T(((uint8_t *)net.ring)[i]==0);
 // Incomplete end cannot silently declare success; stale end cannot revoke replacement.
 h14_network_reset(&net);T(h14_network_begin(&net,40,1,1601));T(!h14_network_end(&net,40,1));T(net.state==H14_NET_REVOKED);T(h14_network_begin(&net,41,2,1601));T(!h14_network_end(&net,40,1));T(net.state==H14_NET_ACTIVE);
 if(argc==4||argc==5){
  f=(fixture_t){.network=&net,.drain=true};f.stream=fopen(argv[1],"wb");f.pcm=fopen(argv[2],"wb");T(f.stream&&f.pcm);normal(&f,2237,127);T(fclose(f.stream)==0);T(fclose(f.pcm)==0);
  FILE *cancel=fopen(argv[3],"wb");T(cancel);h14_network_reset(&net);T(h14_network_begin(&net,0x23456789,10,1600));T(h14_network_take(&net,&m));h14_receipt_encode(&m,ack);T(h14_network_ack(&net,&m,ack,24,true));
  h14_network_revoke(&net);uint8_t c[16];h14_cancel_encode(0x23456789,10,c);T(fwrite(c,1,16,cancel)==16);T(fclose(cancel)==0);
  if(argc==5){
   f=(fixture_t){.network=&net,.drain=true,.stream=fopen(argv[4],"wb")};T(f.stream);h14_network_reset(&net);
   T(h14_network_begin(&net,0x23456789,10,1600));drain(&f);h13_framer_reset(&f.framer);T(h13_framer_begin(&f.framer,0x23456789,10,1600,sink,&f));
   T(h13_framer_push(&f.framer,0x23456789,10,block,320)==H13_OK);T(h13_framer_push(&f.framer,0x23456789,10,block,320)==H13_OK);
   h14_network_revoke(&net);h13_framer_revoke(&f.framer);m=(h14_message_t){.kind=H14_CANCEL,.session=0x23456789,.generation=10,.length=16};h14_cancel_encode(m.session,m.generation,m.wire);record(&f,&m);
   T(h13_framer_push(&f.framer,0x23456789,10,block,320)==H13_STALE);T(!h14_network_take(&net,&m));T(fclose(f.stream)==0);
  }
 }
 printf("{\"passed\":true,\"checks\":%u,\"length_chunk_cases\":30,\"queue_slots\":8,\"fixture_samples\":2237,\"fixture_records\":9,\"device_tests\":0}\n",checks);return 0;
}

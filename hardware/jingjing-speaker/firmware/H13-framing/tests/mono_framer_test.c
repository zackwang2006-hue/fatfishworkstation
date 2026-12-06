#include "mono_framer.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned checks;
#define T(x) do{assert(x);checks++;}while(0)
typedef struct {unsigned calls,mode;uint8_t bytes[50000];size_t used;h13_framer_t *framer;} sink_t;
static bool sink(void *ctx,const uint8_t *wire,size_t length,h13_frame_ack_t *ack){
 sink_t *s=ctx;bool tail;T(h13_frame_decode_header(wire,length,ack,&tail));T(ack->sequence==s->calls);s->calls++;
 if(s->mode==1)return false;
 if(s->mode==2){ack->generation--;return true;}
 if(s->mode==3){h13_framer_revoke(s->framer);return true;}
 if(s->mode==4){h13_framer_reconnect(s->framer,99,20);T(h13_framer_begin(s->framer,99,21,320,sink,ctx));return true;}
 if(s->mode==5)ack->sequence++;
 if(s->mode==6)ack->session++;
 if(s->mode==7)ack->sample_count--;
 if(s->mode==8)return true; /* Count-only sink exercises the whole 60-second core bound. */
 if(s->used+length<=sizeof(s->bytes)){memcpy(s->bytes+s->used,wire,length);s->used+=length;}
 return true;
}
static int16_t sample(unsigned i){return (int16_t)((int)((i*997u)%65536u)-32768);}
static void normal(unsigned samples,unsigned chunk,sink_t *s,h13_framer_t *f){
 memset(s,0,sizeof(*s));h13_framer_reset(f);s->framer=f;T(h13_framer_begin(f,0x12345678,7,samples,sink,s));
 int16_t input[4096];for(unsigned at=0;at<samples;){unsigned n=samples-at;if(n>chunk)n=chunk;for(unsigned i=0;i<n;i++)input[i]=sample(at+i);T(h13_framer_push(f,0x12345678,7,input,n)==H13_OK);at+=n;T(f->partial_samples<320);}
 T(h13_framer_finish(f,0x12345678,7)==H13_OK);T(f->state==H13_COMPLETE);T(f->emitted_samples==samples);T(f->next_sequence==(samples+319)/320);T(f->partial_samples==0);
 unsigned total=0,seq=0;size_t offset=0;
 while(offset<s->used){unsigned n=(unsigned)s->bytes[offset+6]|((unsigned)s->bytes[offset+7]<<8);size_t size=20+2*n;h13_frame_ack_t id;bool tail;T(h13_frame_decode_header(s->bytes+offset,size,&id,&tail));T(id.sequence==seq++);T(tail==(n<320));
  for(unsigned i=0;i<n;i++){uint16_t v=(uint16_t)s->bytes[offset+20+2*i]|((uint16_t)s->bytes[offset+21+2*i]<<8);T((int16_t)v==sample(total+i));}total+=n;offset+=size;
 }
 T(total==samples);T(h13_framer_finish(f,0x12345678,7)==H13_STALE);
}
int main(int argc,char **argv){
 h13_framer_t f;sink_t s;int16_t data[4097]={0};
 unsigned lengths[]={1,319,320,321,1603,2237,16000};unsigned chunks[]={1,127,320,512,1023,4096};
 for(unsigned a=0;a<sizeof(lengths)/sizeof(*lengths);a++)for(unsigned b=0;b<sizeof(chunks)/sizeof(*chunks);b++)normal(lengths[a],chunks[b],&s,&f);
 for(unsigned mode=1;mode<=7;mode++){
  memset(&s,0,sizeof(s));h13_framer_reset(&f);s.mode=mode;s.framer=&f;T(h13_framer_begin(&f,4,5,320,sink,&s));
  h13_frame_result_t expected=mode==1?H13_SINK_REJECT:(mode==3||mode==4)?H13_STALE:H13_ACK_REJECT;
  T(h13_framer_push(&f,4,5,data,320)==expected);
  if(mode==4){T(f.state==H13_ACTIVE&&f.session==99&&f.generation==21&&f.next_sequence==0&&f.total_samples==0);}
  else T(f.next_sequence==0&&f.partial_samples==0);
 }
 memset(&s,0,sizeof(s));h13_framer_reset(&f);s.framer=&f;T(h13_framer_begin(&f,10,10,320,sink,&s));
 T(h13_framer_push(&f,10,9,data,320)==H13_STALE);T(f.state==H13_ACTIVE&&f.total_samples==0);
 T(h13_framer_push(&f,9,10,data,320)==H13_STALE);T(!h13_framer_begin(&f,10,10,320,sink,&s));T(f.state==H13_ACTIVE);
 T(h13_framer_push(&f,10,10,data,321)==H13_LIMIT);T(f.state==H13_FAILED);T(f.partial_samples==0);
 h13_framer_reconnect(&f,11,11);T(f.state==H13_REVOKED);T(h13_framer_push(&f,11,11,data,1)==H13_STALE);
 T(h13_framer_begin(&f,11,12,320,sink,&s));T(h13_framer_push(&f,11,12,data,100)==H13_OK);h13_framer_revoke(&f);T(f.partial_samples==0);for(unsigned i=0;i<320;i++)T(f.partial[i]==0);
 T(h13_framer_begin(&f,11,13,320,sink,&s));T(h13_framer_finish(&f,11,13)==H13_INVALID);
 T(h13_framer_begin(&f,11,14,960000,sink,&s));T(h13_framer_push(&f,11,14,data,4097)==H13_LIMIT);
 T(!h13_framer_begin(&f,12,1,960001,sink,&s));T(!h13_framer_begin(&f,0,1,320,sink,&s));
 memset(&s,0,sizeof(s));h13_framer_reset(&f);s.mode=8;s.framer=&f;
 T(h13_framer_begin(&f,12,2,960000,sink,&s));
 for(unsigned at=0;at<960000;){unsigned n=960000-at;if(n>4096)n=4096;T(h13_framer_push(&f,12,2,data,n)==H13_OK);at+=n;T(f.partial_samples<320);}
 T(h13_framer_finish(&f,12,2)==H13_OK);T(s.calls==3000);T(f.emitted_samples==960000);T(f.next_sequence==3000);
 T(h13_framer_push(&f,12,2,data,1)==H13_STALE);T(f.emitted_samples==960000);
 T(h13_framer_begin(&f,12,3,320,sink,&s));T(h13_framer_push(&f,12,3,data,0)==H13_INVALID);
 T(!h13_framer_begin(&f,13,1,0,sink,&s));
 normal(1603,512,&s,&f);h13_frame_ack_t id;bool tail;uint8_t bad[660];memcpy(bad,s.bytes,660);
 bad[4]=2;T(!h13_frame_decode_header(bad,660,&id,&tail));bad[4]=1;bad[5]=1;T(!h13_frame_decode_header(bad,660,&id,&tail));bad[5]=0;T(!h13_frame_decode_header(bad,659,&id,&tail));
 if(argc==3){
  normal(2237,127,&s,&f);FILE *bin=fopen(argv[1],"wb"),*raw=fopen(argv[2],"wb");T(bin&&raw);T(fwrite(s.bytes,1,s.used,bin)==s.used);T(fclose(bin)==0);
  for(unsigned i=0;i<2237;i++){uint16_t v=(uint16_t)sample(i);uint8_t b[2]={(uint8_t)v,(uint8_t)(v>>8)};T(fwrite(b,1,2,raw)==2);}T(fclose(raw)==0);
 }
 printf("{\"passed\":true,\"checks\":%u,\"frame_bytes_max\":660,\"fixture_samples\":2237,\"fixture_session\":305419896,\"fixture_generation\":7,\"fixture_frames\":7,\"scope\":\"actual host C; no ESP32 DSP/network execution\"}\n",checks);return 0;
}

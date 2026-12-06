#pragma once
#include "mono_framer.h"
#define H14_QUEUE_SLOTS 8u
#define H14_RECEIPT_BYTES 24u
#define H14_CONTROL_BYTES 24u
#define H14_MIN_SAMPLES 1600u
#define H14_MAX_SAMPLES 16000u
/* Control layout: magic[0:4], version[4], intent[5]=0, reserved[6:8]=0,
 * sessionLE[8:12], generationLE[12:16]; S target[16:20]/rate[20:24],
 * E frame_count[16:20]/sample_count[20:24]. C ends after generation.
 * A receipt: magic H14A,version[4],kind[5],statusLE[6:8]=0, same identity,
 * sequenceLE[16:20], sample_countLE[20:24]. */
typedef enum {H14_SESSION=1,H14_FRAME=2,H14_END=3,H14_CANCEL=4} h14_kind_t;
typedef enum {H14_NET_IDLE,H14_NET_ACTIVE,H14_NET_COMPLETE,H14_NET_REVOKED} h14_net_state_t;
typedef struct {
 uint32_t session,generation,token,sequence,samples;
 uint16_t length;uint8_t kind;uint8_t wire[H13_MAX_WIRE_BYTES];
} h14_message_t;
typedef struct {
 h14_message_t ring[H14_QUEUE_SLOTS];
 uint32_t session,generation,token,target,produced_samples,produced_frames,acked_samples,acked_frames;
 unsigned head,count,high_water;bool busy,session_acked,end_queued,tail_seen;h14_net_state_t state;
 h14_message_t inflight;
} h14_network_t;
void h14_network_reset(h14_network_t *n);
void h14_network_revoke(h14_network_t *n);
bool h14_network_begin(h14_network_t *n,uint32_t session,uint32_t generation,uint32_t target);
bool h14_network_enqueue_frame(h14_network_t *n,const uint8_t *wire,size_t length);
bool h14_network_end(h14_network_t *n,uint32_t session,uint32_t generation);
bool h14_network_take(h14_network_t *n,h14_message_t *message);
bool h14_network_is_current(const h14_network_t *n,const h14_message_t *message);
bool h14_network_ack(h14_network_t *n,const h14_message_t *message,const uint8_t *receipt,size_t length,bool transport_ok);
void h14_receipt_encode(const h14_message_t *message,uint8_t out[H14_RECEIPT_BYTES]);
void h14_cancel_encode(uint32_t session,uint32_t generation,uint8_t out[16]);

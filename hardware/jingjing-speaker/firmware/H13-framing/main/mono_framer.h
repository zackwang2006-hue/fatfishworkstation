#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define H13_FRAME_SAMPLES 320u
#define H13_HEADER_BYTES 20u
#define H13_MAX_WIRE_BYTES 660u
#define H13_MAX_CAPTURE_SAMPLES 960000u
#define H13_MAX_CHUNK_SAMPLES 4096u
typedef enum {H13_IDLE,H13_ACTIVE,H13_COMPLETE,H13_REVOKED,H13_FAILED} h13_frame_state_t;
typedef enum {H13_OK=0,H13_STALE,H13_INVALID,H13_LIMIT,H13_SINK_REJECT,H13_ACK_REJECT} h13_frame_result_t;
typedef struct {uint32_t session,generation,sequence;uint16_t sample_count;} h13_frame_ack_t;
/* Synchronous sink for this diagnostic. ACK is not network authentication. */
typedef bool (*h13_frame_sink_t)(void *context,const uint8_t *wire,size_t length,h13_frame_ack_t *ack);
typedef struct {
 uint32_t session,generation,next_sequence,total_samples,emitted_samples,target_samples;
 uint16_t partial_samples;int16_t partial[H13_FRAME_SAMPLES];h13_frame_state_t state;
 h13_frame_sink_t sink;void *sink_context;
} h13_framer_t;
void h13_framer_reset(h13_framer_t *f);
void h13_framer_revoke(h13_framer_t *f);
void h13_framer_reconnect(h13_framer_t *f,uint32_t session,uint32_t generation);
bool h13_framer_begin(h13_framer_t *f,uint32_t session,uint32_t generation,uint32_t samples,h13_frame_sink_t sink,void *context);
h13_frame_result_t h13_framer_push(h13_framer_t *f,uint32_t session,uint32_t generation,const int16_t *samples,size_t count);
h13_frame_result_t h13_framer_finish(h13_framer_t *f,uint32_t session,uint32_t generation);
bool h13_frame_decode_header(const uint8_t *wire,size_t length,h13_frame_ack_t *identity,bool *tail);

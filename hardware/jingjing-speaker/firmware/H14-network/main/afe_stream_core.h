#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef struct {uint32_t nonce,generation;bool active;uint8_t slots[3];} h11_stream_gate_t;
void h11_gate_reset(h11_stream_gate_t *s,uint32_t nonce);
void h11_gate_cancel(h11_stream_gate_t *s);
bool h11_gate_begin(h11_stream_gate_t *s,uint32_t nonce,const uint8_t slots[3],bool operator_attested);
bool h11_gate_accept(const h11_stream_gate_t *s,uint32_t generation,bool mic_run,bool privacy_unchanged);
bool h11_map_raw4_le(const uint8_t *raw,size_t raw_bytes,const uint8_t slots[3],int16_t *mmr,size_t out_samples);

bool h11_gate_cancel_if_generation(h11_stream_gate_t *s,uint32_t generation);
bool h11_gate_timed_out(const h11_stream_gate_t *s,uint32_t owner,int64_t started_us,int64_t now_us);

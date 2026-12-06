#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct {
    uint32_t boot_nonce, generation;
    bool initialized, fault, pa_permit, raw_capture;
    int64_t armed_until_us, tone_until_us, mic_settle_until_us;
} h10_safety_t;
void h10_reset(h10_safety_t *s, uint32_t nonce);
void h10_cancel(h10_safety_t *s);
void h10_fault(h10_safety_t *s);
bool h10_arm(h10_safety_t *s,uint32_t nonce,int64_t now_us);
bool h10_tone(h10_safety_t *s,uint32_t nonce,int64_t now_us);
bool h10_tick(h10_safety_t *s,int64_t now_us);
void h10_mmr(const int16_t *raw,int16_t *mmr,unsigned frames);

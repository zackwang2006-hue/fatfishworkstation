#pragma once
#include "esp_err.h"
#include <stdint.h>
esp_err_t h11_afe_init(uint32_t nonce,uint32_t (*privacy_epoch_reader)(void));
esp_err_t h11_afe_start(uint32_t nonce,const uint8_t slots[3]);
esp_err_t h13_afe_start_samples(uint32_t nonce,const uint8_t slots[3],uint32_t samples);
void h13_afe_frame_dump(void);
void h11_afe_cancel(void);
esp_err_t h11_afe_push(const int16_t *raw4,unsigned frames);
void h11_afe_dump(void);
void h11_afe_status(void);

#pragma once
#include "esp_err.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
esp_err_t h14_net_init(uint32_t (*privacy_reader)(void),void (*revoked)(uint32_t session,uint32_t generation));
esp_err_t h14_net_enable_test(void);
/* Task-context integration hook for a future authorized network interface.
 * IP event handlers call this; it does not connect or resume recordings. */
void h14_net_link_changed(bool ready);
bool h14_net_begin(uint32_t session,uint32_t generation,uint32_t samples,uint32_t privacy);
bool h14_net_enqueue(const uint8_t *wire,size_t length);
bool h14_net_end(uint32_t session,uint32_t generation);
void h14_net_revoke(uint32_t session,uint32_t generation);
void h14_net_status(void);

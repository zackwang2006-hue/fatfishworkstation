#pragma once
/* Public test-only configuration. Default disabled. No NVS/file/production
 * credential discovery. A future authorized bench build must supply isolated
 * test credentials and an already configured network interface; no Wi-Fi
 * provisioning or connection is implemented/executed by this batch. */
#include <stdbool.h>
typedef struct {bool enabled;const char *origin,*ca_pem,*client_cert_pem,*client_key_pem;} h14_test_config_t;
extern const h14_test_config_t h14_test_config;

#include "network_test_config.h"
/* Independent configuration object keeps the real sender compiled while the
 * published artifact is fail-closed. No credentials are embedded in this build. */
const h14_test_config_t h14_test_config={
 .enabled=false,.origin="https://h14-bench.invalid:8443",
 .ca_pem="",.client_cert_pem="",.client_key_pem=""
};

#ifndef _WEB_DAP_H_
#define _WEB_DAP_H_

#include "esp_http_server.h"

/**
 * @brief Register /dap, /dap.js and /ws/dap handlers.
 *
 * /ws/dap carries raw CMSIS-DAP command packets as binary WebSocket frames;
 * it shares the single physical DAP with USBIP and elaphureLink and is
 * rejected while another owner is active.
 */
esp_err_t web_dap_register(httpd_handle_t server);

/** Release the WebSocket DAP session when its socket closes. */
void web_dap_on_close(int sockfd);

/** Force-release a stuck web DAP session (USBIP/elaphureLink are untouched). */
void web_dap_force_release(void);

#endif

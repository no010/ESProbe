/**
 * @file web_server.h
 * @brief HTTP server providing WiFi config portal, status endpoint and OTA.
 *
 * Runs on port 80 in both STA and AP-fallback modes. Endpoints:
 *   GET  /         — HTML config portal (WiFi form + status + OTA upload)
 *   POST /save     — Save WiFi credentials to NVS, then restart
 *   GET  /status   — JSON: {ip, rssi, uptime, fw_version, mode, auth, ...}
 *   POST /ota      — Receive a firmware .bin and flash it via esp_ota, restart
 *   POST /unlock   — Validate the PIN and unlock this client IP for debug ports
 *   POST /pin      — Set or clear the PIN
 *   GET  /terminal — Web serial terminal page
 *   GET  /dap      — WebSocket DAP console page
 *   GET  /dap.js   — dapjs browser bundle (gzip)
 *   WS   /ws/dap   — Binary CMSIS-DAP command transport (single owner)
 *   POST /dap/release — Force-release a stuck WebSocket DAP session
 *
 * When a PIN is configured, POST /save, /ota, /pin and /dap/release also require the PIN in
 * the X-ESProbe-PIN header (custom header, so cross-origin forms cannot forge
 * the request). GET pages and /status stay open.
 *
 * Requires the "two_ota" partition table (set in sdkconfig.defaults) for the
 * OTA endpoint to have a second app slot to write into. With
 * CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE, ota_rollback_init() confirms a freshly
 * flashed image after a short boot-stability window.
 */
#ifndef _WEB_SERVER_H_
#define _WEB_SERVER_H_

#include "esp_http_server.h"

/**
 * @brief Start the HTTP configuration/OTA server.
 *
 * Call once from app_main() after wifi_init(). Safe to call in either STA
 * or AP-fallback mode; esp_http_server binds to all interfaces.
 */
void web_server_start(void);

/** Client IPv4 address (network byte order) of an httpd request; 0 if unknown. */
uint32_t web_client_ip4(httpd_req_t *req);

#endif /* _WEB_SERVER_H_ */

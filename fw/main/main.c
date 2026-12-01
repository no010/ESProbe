/* ESProbe Wireless DAPLink Firmware
   Based on wireless-esp8266-dap, ported to ESP-IDF 5.5.x
*/
#include <string.h>
#include <stdint.h>
#include <sys/param.h>

#include "sdkconfig.h"
#include "main/tcp_server.h"
#include "main/uart_bridge.h"
#include "main/timer.h"
#include "main/wifi_configuration.h"
#include "main/wifi_handle.h"
#include "main/led_status.h"
#include "main/button_handle.h"
#include "main/web_server.h"
#include "main/access_control.h"
#include "main/ota_rollback.h"
#include "main/dap_session.h"
#include "main/DAP_handle.h"
#include "main/tcp_dap_server.h"
#include "main/pyocd_server.h"
#include "main/dap_configuration.h"
#include "components/USBIP/usb_descriptor.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_log.h"
#include "nvs_flash.h"

#include "lwip/err.h"
#include "lwip/sockets.h"
#include "lwip/sys.h"
#include <lwip/netdb.h>

#include "mdns.h"

extern void DAP_Setup(void);
extern void DAP_Thread(void *argument);

TaskHandle_t kDAPTaskHandle = NULL;

static const char *MDNS_TAG = "server_common";

#if defined(CONFIG_IDF_TARGET_ESP32S3)
#define DAP_TASK_AFFINITY 1
#else
#define DAP_TASK_AFFINITY 0
#endif

#define STR2(x) #x
#define STR(x) STR2(x)

#if CONFIG_USE_TCP_DAP_SERVER
#define DAP_MDNS_PORT CONFIG_TCP_DAP_PORT
#define DAP_MDNS_PROTO "cmsis-dap-tcp"
#elif CONFIG_USE_ELAPHURELINK || CONFIG_USE_USBIP_SERVER
#define DAP_MDNS_PORT PORT
#if CONFIG_USE_USBIP_SERVER && CONFIG_USE_ELAPHURELINK
#define DAP_MDNS_PROTO "usbip+elaphurelink"
#elif CONFIG_USE_USBIP_SERVER
#define DAP_MDNS_PROTO "usbip"
#else
#define DAP_MDNS_PROTO "elaphurelink"
#endif
#elif CONFIG_USE_PYOCD_SERVER
#define DAP_MDNS_PORT CONFIG_PYOCD_JSON_PORT
#define DAP_MDNS_PROTO "pyocd-json"
#else
#define DAP_MDNS_PORT PORT
#define DAP_MDNS_PROTO "none"
#endif

void mdns_setup() {
    int ret;
    ret = mdns_init();
    if (ret != ESP_OK) {
        ESP_LOGW(MDNS_TAG, "mDNS initialize failed:%d", ret);
        return;
    }

    ret = mdns_hostname_set(MDNS_HOSTNAME);
    if (ret != ESP_OK) {
        ESP_LOGW(MDNS_TAG, "mDNS set hostname failed:%d", ret);
        return;
    }
    ESP_LOGI(MDNS_TAG, "mDNS hostname set to: [%s]", MDNS_HOSTNAME);

    ret = mdns_instance_name_set(MDNS_INSTANCE);
    if (ret != ESP_OK) {
        ESP_LOGW(MDNS_TAG, "mDNS set instance name failed:%d", ret);
        return;
    }
    ESP_LOGI(MDNS_TAG, "mDNS instance name set to: [%s]", MDNS_INSTANCE);

    // Advertise the primary DAP transport. Native TCP (4441) is preferred;
    // the legacy USBIP port (3240) is only advertised when compiled in.
#if CONFIG_USE_TCP_DAP_SERVER || CONFIG_USE_USBIP_SERVER || \
    CONFIG_USE_ELAPHURELINK || CONFIG_USE_PYOCD_SERVER
    mdns_txt_item_t dap_txt[] = {
        {"fw", ESPROBE_FW_VERSION},
        {"device", "ESProbe"},
        {"proto", DAP_MDNS_PROTO},
        {"uart_port", "1234"},
#if CONFIG_USE_TCP_DAP_SERVER
        {"tcp_dap_port", STR(CONFIG_TCP_DAP_PORT)},
#endif
#if CONFIG_USE_USBIP_SERVER
        {"usbip_port", STR(PORT)},
#endif
#if CONFIG_USE_ELAPHURELINK
        {"elaphurelink_port", STR(PORT)},
#endif
#if CONFIG_USE_PYOCD_SERVER
        {"pyocd_port", STR(CONFIG_PYOCD_JSON_PORT)},
#endif
    };
    ret = mdns_service_add("ESProbe DAP", "_dap", "_tcp", DAP_MDNS_PORT,
                           dap_txt, sizeof(dap_txt) / sizeof(dap_txt[0]));
    if (ret != ESP_OK) {
        ESP_LOGW(MDNS_TAG, "mDNS add _dap service failed:%d", ret);
    }
#endif

    // Advertise the web config/OTA portal (_http._tcp on port 80).
    ret = mdns_service_add("ESProbe Web", "_http", "_tcp", 80, NULL, 0);
    if (ret != ESP_OK) {
        ESP_LOGW(MDNS_TAG, "mDNS add _http service failed:%d", ret);
    }
}

void app_main() {
    ESP_ERROR_CHECK(nvs_flash_init());

    // Load optional debug-port PIN before any server starts listening.
    access_control_init();

    // Confirm a pending OTA image after a short boot-stability window.
    ota_rollback_init();

    // USBIP, elaphureLink and the web console share one physical DAP.
    dap_session_init();

    // LED status indicator starts in BOOTING state.
    led_status_init();

    // Generate the USB serial number descriptor from the device MAC so that
    // multiple probes on the same network are distinguishable.
    usb_descriptor_set_serial_from_mac();

#if (USE_UART_BRIDGE == 1)
    uart_bridge_init();
#endif
    wifi_init();
    DAP_Setup();
    dap_handle_init();
    timer_init();

    // BOOT button: long-press = clear WiFi creds, short-press = target nRESET.
    button_handle_init();

#if (USE_MDNS == 1)
    mdns_setup();
#endif

#if (USE_WEB_SERVER == 1)
    // HTTP config portal + status + OTA (port 80), works in STA and AP mode.
    web_server_start();
#endif

#if CONFIG_USE_USBIP_SERVER || CONFIG_USE_ELAPHURELINK
    // Port 3240 listener: USBIP and/or elaphureLink share the ring-buffer worker.
    xTaskCreatePinnedToCore(tcp_server_task, "tcp_server", 8192, NULL, 14, NULL,
                            DAP_TASK_AFFINITY);
    xTaskCreatePinnedToCore(DAP_Thread, "DAP_Task", 8192, NULL, 10, &kDAPTaskHandle,
                            DAP_TASK_AFFINITY);
#endif

#if CONFIG_USE_TCP_DAP_SERVER
    // Native CMSIS-DAP over TCP for probe-rs/OpenOCD and the pyOCD adapter.
    xTaskCreatePinnedToCore(tcp_dap_server_task, "tcp_dap", 8192, NULL, 10, NULL,
                            DAP_TASK_AFFINITY);
#endif

#if CONFIG_USE_PYOCD_SERVER
    // Zero-install pyOCD remote probe JSON server.
    xTaskCreatePinnedToCore(pyocd_server_task, "pyocd", 8192, NULL, 10, NULL,
                            DAP_TASK_AFFINITY);
#endif

#if defined CONFIG_IDF_TARGET_ESP8266
    #define UART_BRIDGE_TASK_STACK_SIZE 1024
#else
    #define UART_BRIDGE_TASK_STACK_SIZE 2048
#endif

#if (USE_UART_BRIDGE == 1)
    xTaskCreate(uart_bridge_task, "uart_server", UART_BRIDGE_TASK_STACK_SIZE, NULL, 2, NULL);
#endif
}

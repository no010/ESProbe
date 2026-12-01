/**
 * @file tcp_dap_server.c
 * @brief CMSIS-DAP over TCP, compatible with probe-rs 0.32+/OpenOCD.
 *
 * Frame: "DAP\0" + u16le payload length + type (1 request, 2 response) +
 * reserved byte. The payload is the same raw CMSIS-DAP v2 packet used by
 * USBIP and the WebSocket console.
 */
#include "sdkconfig.h"

#include <errno.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>

#include "main/tcp_dap_server.h"
#include "main/access_control.h"
#include "main/dap_session.h"
#include "main/DAP_handle.h"
#include "main/dap_frame_guard.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"

#include "lwip/sockets.h"
#include "lwip/netdb.h"

static const char *TAG = "TCP_DAP";

#ifdef CONFIG_USE_TCP_DAP_SERVER

#define DAP_TCP_PORT          CONFIG_TCP_DAP_PORT
#define DAP_TCP_HEADER_LEN    8
#define DAP_TCP_MAX_PAYLOAD   1024
#define DAP_TCP_RESP_SIZE     1280
#define DAP_TCP_TYPE_REQUEST  1
#define DAP_TCP_TYPE_RESPONSE 2

static _Atomic int s_tcp_dap_sock = -1;

static uint32_t client_ip4_of_sock(int sock)
{
    struct sockaddr_storage peer;
    socklen_t len = sizeof(peer);
    if (getpeername(sock, (struct sockaddr *)&peer, &len) != 0)
        return 0;

    if (peer.ss_family == AF_INET)
        return ((struct sockaddr_in *)&peer)->sin_addr.s_addr;

#if LWIP_IPV6
    if (peer.ss_family == AF_INET6) {
        const struct sockaddr_in6 *p6 = (const struct sockaddr_in6 *)&peer;
        const uint8_t *b = (const uint8_t *)p6->sin6_addr.un.u8_addr;
        static const uint8_t v4_mapped_prefix[12] =
            {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xFF, 0xFF};
        if (memcmp(b, v4_mapped_prefix, sizeof(v4_mapped_prefix)) == 0) {
            uint32_t ip;
            memcpy(&ip, b + 12, 4);
            return ip;
        }
    }
#endif
    return 0;
}

static int recv_all(int sock, uint8_t *buf, size_t len)
{
    size_t got = 0;
    while (got < len) {
        int r = recv(sock, buf + got, len - got, 0);
        if (r <= 0)
            return r;
        got += (size_t)r;
    }
    return (int)got;
}

static int send_all(int sock, const uint8_t *buf, size_t len)
{
    size_t sent = 0;
    while (sent < len) {
        int r = send(sock, buf + sent, len - sent, 0);
        if (r <= 0)
            return r;
        sent += (size_t)r;
    }
    return (int)sent;
}

static void tcp_dap_serve(int sock)
{
    uint8_t header[DAP_TCP_HEADER_LEN];
    uint8_t reqbuf[DAP_TCP_MAX_PAYLOAD];
    uint8_t resp[DAP_TCP_RESP_SIZE];

    while (1) {
        if (recv_all(sock, header, sizeof(header)) <= 0)
            break;

        uint16_t payload_len = (uint16_t)header[4] | ((uint16_t)header[5] << 8);
        if (header[0] != 'D' || header[1] != 'A' || header[2] != 'P' ||
            header[3] != 0 || header[6] != DAP_TCP_TYPE_REQUEST ||
            payload_len == 0 || payload_len > sizeof(reqbuf)) {
            ESP_LOGW(TAG, "invalid request header");
            break;
        }

        if (recv_all(sock, reqbuf, payload_len) <= 0)
            break;

        if (!dap_request_ok(reqbuf, payload_len, sizeof(resp))) {
            ESP_LOGW(TAG, "rejected unsafe request");
            break;
        }

        int n = dap_execute_locked(reqbuf, resp, 1000);
        if (n <= 0) {
            ESP_LOGW(TAG, "DAP command failed");
            break;
        }

        uint8_t out[DAP_TCP_HEADER_LEN] = {
            'D', 'A', 'P', 0,
            (uint8_t)(n & 0xFF), (uint8_t)((n >> 8) & 0xFF),
            DAP_TCP_TYPE_RESPONSE, 0,
        };
        if (send_all(sock, out, sizeof(out)) <= 0 ||
            send_all(sock, resp, (size_t)n) <= 0) {
            break;
        }
    }
}

void tcp_dap_server_task(void *arg)
{
    (void)arg;
    int on = 1;

    while (1) {
        int listen_sock = socket(AF_INET, SOCK_STREAM, IPPROTO_IP);
        if (listen_sock < 0) {
            ESP_LOGE(TAG, "socket failed: errno %d", errno);
            break;
        }

        setsockopt(listen_sock, SOL_SOCKET, SO_KEEPALIVE, &on, sizeof(on));
        setsockopt(listen_sock, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));

        struct sockaddr_in addr = {
            .sin_family = AF_INET,
            .sin_port = htons(DAP_TCP_PORT),
            .sin_addr.s_addr = htonl(INADDR_ANY),
        };
        if (bind(listen_sock, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
            ESP_LOGE(TAG, "bind %d failed: errno %d", DAP_TCP_PORT, errno);
            close(listen_sock);
            break;
        }
        if (listen(listen_sock, 1) != 0) {
            ESP_LOGE(TAG, "listen failed: errno %d", errno);
            close(listen_sock);
            break;
        }
        ESP_LOGI(TAG, "listening on %d", DAP_TCP_PORT);

        while (1) {
            struct sockaddr_in peer;
            socklen_t peer_len = sizeof(peer);
            int sock = accept(listen_sock, (struct sockaddr *)&peer, &peer_len);
            if (sock < 0) {
                ESP_LOGW(TAG, "accept failed: errno %d", errno);
                break;
            }

            setsockopt(sock, SOL_SOCKET, SO_KEEPALIVE, &on, sizeof(on));
            setsockopt(sock, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));

            if (!access_control_is_allowed(client_ip4_of_sock(sock))) {
                ESP_LOGW(TAG, "client rejected by access control");
                close(sock);
                continue;
            }

            if (!dap_session_acquire(DAP_SESSION_TCP)) {
                ESP_LOGW(TAG, "DAP busy (%s), rejecting TCP client",
                         dap_session_owner_name());
                close(sock);
                continue;
            }

            atomic_store(&s_tcp_dap_sock, sock);
            ESP_LOGI(TAG, "client connected");
            tcp_dap_serve(sock);
            atomic_store(&s_tcp_dap_sock, -1);
            dap_session_release(DAP_SESSION_TCP);
            close(sock);
            ESP_LOGI(TAG, "client disconnected");
        }

        close(listen_sock);
    }

    vTaskDelete(NULL);
}

void tcp_dap_force_release(void)
{
    int fd = atomic_exchange(&s_tcp_dap_sock, -1);
    if (fd >= 0) {
        shutdown(fd, SHUT_RDWR);
        ESP_LOGI(TAG, "force release requested");
    }
}

#else // CONFIG_USE_TCP_DAP_SERVER

void tcp_dap_server_task(void *arg)
{
    (void)arg;
    vTaskDelete(NULL);
}

void tcp_dap_force_release(void)
{
}

#endif // CONFIG_USE_TCP_DAP_SERVER

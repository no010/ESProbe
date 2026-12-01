/**
 * @file pyocd_server.c
 * @brief Zero-install pyOCD remote probe server (JSON lines over TCP).
 *
 * Implements the protocol documented in pyOCD's docs/remote_probe_protocol.md.
 * A request is one JSON object per LF; a response is one JSON object per LF.
 * The server owns the same physical DAP as the WebSocket/TCP DAP transports
 * and is selected through DAP_SESSION_PYOCD.
 */
#include "sdkconfig.h"

#include <errno.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "main/pyocd_server.h"
#include "main/access_control.h"
#include "main/dap_session.h"
#include "main/DAP_handle.h"
#include "main/dap_frame_guard.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"

#include "lwip/sockets.h"
#include "lwip/netdb.h"

#include "cJSON.h"

static const char *TAG = "PYOCD";

#ifdef CONFIG_USE_PYOCD_SERVER

#define PYOCD_PORT           CONFIG_PYOCD_JSON_PORT
#define PYOCD_PROTOCOL_VER   1
#define PYOCD_MAX_LINE       16384
#define PYOCD_REQ_MAX        1200
#define PYOCD_RESP_MAX       1280
#define PYOCD_BLOCK_CHUNK    128
#define PYOCD_NRESET         0x80

#define DAP_CONNECT          0x02
#define DAP_DISCONNECT       0x03
#define DAP_TRANSFER         0x05
#define DAP_TRANSFER_BLOCK   0x06
#define DAP_RESET_TARGET     0x0A
#define DAP_SWJ_PINS         0x10
#define DAP_SWJ_CLOCK        0x11
#define DAP_SWJ_SEQUENCE     0x12

#define DAP_OK               0x00
#define DAP_TRANSFER_OK      0x01

typedef struct {
    uint8_t op;
    uint32_t value;
    bool read;
} pyocd_op_t;

static _Atomic int s_pyocd_sock = -1;
static char s_line[PYOCD_MAX_LINE];
static uint8_t s_req[PYOCD_REQ_MAX];
static uint8_t s_resp[PYOCD_RESP_MAX];
static uint32_t s_mem_ap;
static bool s_open;
static bool s_connected;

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

// ---------------------------------------------------------------------------
// Small DAP command layer
// ---------------------------------------------------------------------------

static int dap_run(const uint8_t *req, size_t len)
{
    if (!dap_request_ok(req, len, sizeof(s_resp)))
        return -1;
    int n = dap_execute_locked(req, s_resp, 1000);
    return n > 0 ? n : -1;
}

static bool dap_transfer(const pyocd_op_t *ops, int count, uint32_t *reads)
{
    size_t p = 0;
    s_req[p++] = DAP_TRANSFER;
    s_req[p++] = 0;
    s_req[p++] = (uint8_t)count;
    for (int i = 0; i < count; i++) {
        s_req[p++] = ops[i].op;
        if (!ops[i].read) {
            s_req[p++] = (uint8_t)(ops[i].value & 0xFF);
            s_req[p++] = (uint8_t)((ops[i].value >> 8) & 0xFF);
            s_req[p++] = (uint8_t)((ops[i].value >> 16) & 0xFF);
            s_req[p++] = (uint8_t)((ops[i].value >> 24) & 0xFF);
        }
    }

    int n = dap_run(s_req, p);
    if (n < 3 || s_resp[0] != DAP_TRANSFER ||
        s_resp[1] != (uint8_t)count || s_resp[2] != DAP_TRANSFER_OK)
        return false;

    size_t rp = 3;
    for (int i = 0; i < count; i++) {
        if (!ops[i].read)
            continue;
        if (rp + 4 > (size_t)n)
            return false;
        uint32_t value = (uint32_t)s_resp[rp] |
                         ((uint32_t)s_resp[rp + 1] << 8) |
                         ((uint32_t)s_resp[rp + 2] << 16) |
                         ((uint32_t)s_resp[rp + 3] << 24);
        if (reads)
            *reads++ = value;
        rp += 4;
    }
    return true;
}

static bool dap_transfer_block(uint8_t op, uint16_t count,
                               const uint32_t *write_values,
                               uint32_t *read_values)
{
    size_t p = 0;
    s_req[p++] = DAP_TRANSFER_BLOCK;
    s_req[p++] = 0;
    s_req[p++] = (uint8_t)(count & 0xFF);
    s_req[p++] = (uint8_t)((count >> 8) & 0xFF);
    s_req[p++] = op;
    if ((op & 0x02) == 0) {
        for (uint16_t i = 0; i < count; i++) {
            s_req[p++] = (uint8_t)(write_values[i] & 0xFF);
            s_req[p++] = (uint8_t)((write_values[i] >> 8) & 0xFF);
            s_req[p++] = (uint8_t)((write_values[i] >> 16) & 0xFF);
            s_req[p++] = (uint8_t)((write_values[i] >> 24) & 0xFF);
        }
    }

    int n = dap_run(s_req, p);
    if (n < 4 || s_resp[0] != DAP_TRANSFER_BLOCK ||
        s_resp[1] != (uint8_t)(count & 0xFF) ||
        s_resp[2] != (uint8_t)((count >> 8) & 0xFF) ||
        s_resp[3] != DAP_TRANSFER_OK)
        return false;

    if (op & 0x02) {
        if ((size_t)n < 4 + (size_t)count * 4)
            return false;
        for (uint16_t i = 0; i < count; i++) {
            const uint8_t *q = &s_resp[4 + i * 4];
            read_values[i] = (uint32_t)q[0] | ((uint32_t)q[1] << 8) |
                             ((uint32_t)q[2] << 16) | ((uint32_t)q[3] << 24);
        }
    }
    return true;
}

static bool dap_simple(uint8_t cmd, const uint8_t *body, size_t body_len,
                       int min_response, uint8_t status)
{
    size_t p = 0;
    s_req[p++] = cmd;
    if (body && body_len) {
        memcpy(&s_req[p], body, body_len);
        p += body_len;
    }
    int n = dap_run(s_req, p);
    if (n < min_response || s_resp[0] != cmd)
        return false;
    if (min_response > 1 && s_resp[1] != status)
        return false;
    return true;
}

static bool dap_connect(void)
{
    uint8_t body = 1; // SWD
    return dap_simple(DAP_CONNECT, &body, 1, 2, 1);
}

static bool dap_disconnect(void)
{
    return dap_simple(DAP_DISCONNECT, NULL, 0, 2, DAP_OK);
}

static bool dap_set_clock(uint32_t frequency)
{
    uint8_t body[4] = {
        (uint8_t)(frequency & 0xFF), (uint8_t)((frequency >> 8) & 0xFF),
        (uint8_t)((frequency >> 16) & 0xFF), (uint8_t)((frequency >> 24) & 0xFF),
    };
    return dap_simple(DAP_SWJ_CLOCK, body, sizeof(body), 2, DAP_OK);
}

static bool dap_swj_sequence(uint8_t length, const uint8_t *data, size_t data_len)
{
    size_t p = 0;
    s_req[p++] = DAP_SWJ_SEQUENCE;
    s_req[p++] = length;
    memcpy(&s_req[p], data, data_len);
    p += data_len;
    int n = dap_run(s_req, p);
    return n >= 2 && s_resp[0] == DAP_SWJ_SEQUENCE && s_resp[1] == DAP_OK;
}

static bool dap_reset(void)
{
    return dap_simple(DAP_RESET_TARGET, NULL, 0, 2, DAP_OK);
}

static uint8_t dap_swj_pins(uint8_t value, uint8_t select, bool *ok)
{
    size_t p = 0;
    s_req[p++] = DAP_SWJ_PINS;
    s_req[p++] = value;
    s_req[p++] = select;
    s_req[p++] = 0;
    s_req[p++] = 0;
    s_req[p++] = 0;
    s_req[p++] = 0;
    int n = dap_run(s_req, p);
    *ok = n >= 2 && s_resp[0] == DAP_SWJ_PINS;
    return *ok ? s_resp[1] : 0;
}

static bool dap_read_dp(uint32_t addr, uint32_t *value)
{
    pyocd_op_t op = {.op = (uint8_t)((addr & 0x0C) | 0x02), .read = true};
    return dap_transfer(&op, 1, value);
}

static bool dap_write_dp(uint32_t addr, uint32_t value)
{
    pyocd_op_t op = {.op = (uint8_t)(addr & 0x0C), .value = value};
    return dap_transfer(&op, 1, NULL);
}

static bool dap_read_ap(uint32_t addr, uint32_t *value)
{
    pyocd_op_t op = {.op = (uint8_t)(0x01 | 0x02 | (addr & 0x0C)), .read = true};
    return dap_transfer(&op, 1, value);
}

static bool dap_write_ap(uint32_t addr, uint32_t value)
{
    pyocd_op_t op = {.op = (uint8_t)(0x01 | (addr & 0x0C)), .value = value};
    return dap_transfer(&op, 1, NULL);
}

static bool dap_read_ap_multiple(uint32_t addr, uint32_t count, uint32_t *values)
{
    pyocd_op_t ops[60];
    while (count) {
        uint32_t chunk = count > 60 ? 60 : count;
        for (uint32_t i = 0; i < chunk; i++)
            ops[i] = (pyocd_op_t){.op = (uint8_t)(0x01 | 0x02 | (addr & 0x0C)), .read = true};
        if (!dap_transfer(ops, (int)chunk, values))
            return false;
        values += chunk;
        count -= chunk;
    }
    return true;
}

static bool dap_write_ap_multiple(uint32_t addr, uint32_t count, const uint32_t *values)
{
    pyocd_op_t ops[60];
    while (count) {
        uint32_t chunk = count > 60 ? 60 : count;
        for (uint32_t i = 0; i < chunk; i++)
            ops[i] = (pyocd_op_t){
                .op = (uint8_t)(0x01 | (addr & 0x0C)),
                .value = values[i],
            };
        if (!dap_transfer(ops, (int)chunk, NULL))
            return false;
        values += chunk;
        count -= chunk;
    }
    return true;
}

// ---------------------------------------------------------------------------
// AP memory access (APv1, bank 0)
// ---------------------------------------------------------------------------

static uint32_t csw_for_size(uint32_t size)
{
    uint32_t size_code = (size == 8) ? 0 : (size == 16) ? 1 : 2;
    return 0x23000050u | size_code;
}

static bool ap_setup(uint32_t addr, uint32_t size)
{
    if (!dap_write_dp(0x08, (s_mem_ap & 0xFF) << 24))
        return false;
    if (!dap_write_ap(0x00, csw_for_size(size)))
        return false;
    return dap_write_ap(0x04, addr);
}

static bool ap_mem_read(uint32_t addr, uint32_t size, uint32_t *value)
{
    return ap_setup(addr, size) && dap_read_ap(0x0C, value);
}

static bool ap_mem_write(uint32_t addr, uint32_t size, uint32_t value)
{
    return ap_setup(addr, size) && dap_write_ap(0x0C, value);
}

static bool ap_mem_read_block32(uint32_t addr, uint32_t count, uint32_t *values)
{
    while (count) {
        uint32_t chunk = count > PYOCD_BLOCK_CHUNK ? PYOCD_BLOCK_CHUNK : count;
        if (!ap_setup(addr, 32))
            return false;
        if (!dap_transfer_block(0x0F, (uint16_t)chunk, NULL, values))
            return false;
        values += chunk;
        addr += chunk * 4;
        count -= chunk;
    }
    return true;
}

static bool ap_mem_write_block32(uint32_t addr, uint32_t count, const uint32_t *values)
{
    while (count) {
        uint32_t chunk = count > PYOCD_BLOCK_CHUNK ? PYOCD_BLOCK_CHUNK : count;
        if (!ap_setup(addr, 32))
            return false;
        if (!dap_transfer_block(0x0D, (uint16_t)chunk, values, NULL))
            return false;
        values += chunk;
        addr += chunk * 4;
        count -= chunk;
    }
    return true;
}

static bool ap_mem_read_block8(uint32_t addr, uint32_t count, uint8_t *bytes)
{
    uint32_t tmp[PYOCD_BLOCK_CHUNK];
    while (count) {
        uint32_t chunk = count > PYOCD_BLOCK_CHUNK ? PYOCD_BLOCK_CHUNK : count;
        if (!ap_setup(addr, 8))
            return false;
        if (!dap_transfer_block(0x0F, (uint16_t)chunk, NULL, tmp))
            return false;
        for (uint32_t i = 0; i < chunk; i++)
            bytes[i] = (uint8_t)(tmp[i] & 0xFF);
        bytes += chunk;
        addr += chunk;
        count -= chunk;
    }
    return true;
}

static bool ap_mem_write_block8(uint32_t addr, uint32_t count, const uint8_t *bytes)
{
    uint32_t tmp[PYOCD_BLOCK_CHUNK];
    while (count) {
        uint32_t chunk = count > PYOCD_BLOCK_CHUNK ? PYOCD_BLOCK_CHUNK : count;
        for (uint32_t i = 0; i < chunk; i++)
            tmp[i] = bytes[i];
        if (!ap_setup(addr, 8))
            return false;
        if (!dap_transfer_block(0x0D, (uint16_t)chunk, tmp, NULL))
            return false;
        bytes += chunk;
        addr += chunk;
        count -= chunk;
    }
    return true;
}

// ---------------------------------------------------------------------------
// JSON helpers
// ---------------------------------------------------------------------------

static cJSON *arg_item(cJSON *args, int index)
{
    return args ? cJSON_GetArrayItem(args, index) : NULL;
}

static bool arg_u32(cJSON *args, int index, uint32_t *out)
{
    cJSON *v = arg_item(args, index);
    if (!cJSON_IsNumber(v))
        return false;
    *out = (uint32_t)v->valuedouble;
    return true;
}

static bool arg_int(cJSON *args, int index, int *out)
{
    cJSON *v = arg_item(args, index);
    if (!cJSON_IsNumber(v))
        return false;
    *out = (int)v->valuedouble;
    return true;
}

static bool arg_bool(cJSON *args, int index, bool *out)
{
    cJSON *v = arg_item(args, index);
    if (!cJSON_IsBool(v))
        return false;
    *out = cJSON_IsTrue(v);
    return true;
}

static const char *arg_str(cJSON *args, int index)
{
    cJSON *v = arg_item(args, index);
    return cJSON_IsString(v) ? v->valuestring : NULL;
}

static void send_response(int sock, int id, int status, cJSON *result, const char *error)
{
    cJSON *root = cJSON_CreateObject();
    if (!root)
        return;
    cJSON_AddNumberToObject(root, "id", id);
    cJSON_AddNumberToObject(root, "status", status);
    if (error)
        cJSON_AddStringToObject(root, "error", error);
    if (result)
        cJSON_AddItemToObject(root, "result", result);

    char *out = cJSON_PrintUnformatted(root);
    if (out) {
        size_t len = strlen(out);
        send_all(sock, (const uint8_t *)out, len);
        send_all(sock, (const uint8_t *)"\n", 1);
        cJSON_free(out);
    }
    cJSON_Delete(root);
}

static void send_error(int sock, int id, const char *message)
{
    send_response(sock, id, 1, NULL, message);
}

// The pyOCD JSON encoder emits swj_sequence bits as an unquoted decimal
// integer. cJSON stores numbers as double, so extract the raw token and
// convert it with an exact small big-int routine.
static bool raw_swj_bits(const char *line, char *out, size_t out_len)
{
    const char *p = strstr(line, "\"arguments\"");
    if (!p)
        return false;
    p = strchr(p, '[');
    if (!p)
        return false;
    p++;

    while (*p == ' ' || *p == '\t')
        p++;
    while (*p && *p != ',' && *p != ']')
        p++;
    if (*p != ',')
        return false;
    p++;
    while (*p == ' ' || *p == '\t')
        p++;

    const char *start = p;
    while (*p && *p != ',' && *p != ']')
        p++;
    size_t len = (size_t)(p - start);
    if (len == 0 || len >= out_len)
        return false;
    memcpy(out, start, len);
    out[len] = '\0';
    while (len && (out[len - 1] == ' ' || out[len - 1] == '\t'))
        out[--len] = '\0';
    return len > 0;
}

static bool decimal_to_le_bytes(const char *s, uint8_t *bytes, size_t nbytes)
{
    memset(bytes, 0, nbytes);
    if (!*s)
        return false;
    for (; *s; s++) {
        if (*s < '0' || *s > '9')
            return false;
        unsigned carry = (unsigned)(*s - '0');
        for (size_t i = 0; i < nbytes; i++) {
            unsigned v = (unsigned)bytes[i] * 10u + carry;
            bytes[i] = (uint8_t)(v & 0xFF);
            carry = v >> 8;
        }
        if (carry)
            return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Request handling
// ---------------------------------------------------------------------------

static void handle_request(int sock, const char *line)
{
    cJSON *root = cJSON_Parse(line);
    if (!root) {
        send_error(sock, -1, "invalid JSON");
        return;
    }

    int id = -1;
    cJSON *jid = cJSON_GetObjectItemCaseSensitive(root, "id");
    if (cJSON_IsNumber(jid))
        id = (int)jid->valuedouble;

    cJSON *jreq = cJSON_GetObjectItemCaseSensitive(root, "request");
    cJSON *args = cJSON_GetObjectItemCaseSensitive(root, "arguments");
    if (!cJSON_IsString(jreq)) {
        send_error(sock, id, "missing request");
        cJSON_Delete(root);
        return;
    }
    const char *request = jreq->valuestring;

    if (strcmp(request, "hello") == 0) {
        int version = 0;
        if (!arg_int(args, 0, &version) || version != PYOCD_PROTOCOL_VER) {
            send_error(sock, id, "unsupported protocol version");
        } else {
            send_response(sock, id, 0, NULL, NULL);
        }
    } else if (strcmp(request, "readprop") == 0) {
        const char *name = arg_str(args, 0);
        cJSON *result = NULL;
        if (!name) {
            send_error(sock, id, "missing property name");
        } else if (strcmp(name, "vendor_name") == 0) {
            result = cJSON_CreateString("ESProbe");
        } else if (strcmp(name, "product_name") == 0) {
            result = cJSON_CreateString("CMSIS-DAP JSON");
        } else if (strcmp(name, "description") == 0) {
            result = cJSON_CreateString("ESProbe CMSIS-DAP JSON");
        } else if (strcmp(name, "unique_id") == 0) {
            result = cJSON_CreateString("esprobe");
        } else if (strcmp(name, "supported_wire_protocols") == 0) {
            result = cJSON_CreateArray();
            cJSON_AddItemToArray(result, cJSON_CreateString("DEFAULT"));
            cJSON_AddItemToArray(result, cJSON_CreateString("SWD"));
        } else if (strcmp(name, "capabilities") == 0) {
            result = cJSON_CreateArray();
            cJSON_AddItemToArray(result, cJSON_CreateString("SWJ_SEQUENCE"));
            cJSON_AddItemToArray(result, cJSON_CreateString("BANKED_DP_REGISTERS"));
        } else if (strcmp(name, "wire_protocol") == 0) {
            result = s_connected ? cJSON_CreateString("SWD") : cJSON_CreateNull();
        } else if (strcmp(name, "is_open") == 0) {
            result = cJSON_CreateBool(s_open);
        } else if (strcmp(name, "board_id") == 0 ||
                   strcmp(name, "associated_board_info") == 0) {
            result = cJSON_CreateNull();
        } else {
            send_error(sock, id, "unknown property");
        }
        if (result)
            send_response(sock, id, 0, result, NULL);
    } else if (strcmp(request, "open") == 0) {
        s_open = true;
        send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "close") == 0) {
        if (s_connected)
            dap_disconnect();
        s_connected = false;
        s_open = false;
        send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "lock") == 0 || strcmp(request, "unlock") == 0) {
        send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "connect") == 0) {
        const char *protocol = arg_str(args, 0);
        if (protocol && (strcmp(protocol, "SWD") == 0 || strcmp(protocol, "DEFAULT") == 0) &&
            dap_connect()) {
            s_connected = true;
            send_response(sock, id, 0, NULL, NULL);
        } else {
            send_error(sock, id, "DAP connect failed");
        }
    } else if (strcmp(request, "disconnect") == 0) {
        bool ok = dap_disconnect();
        s_connected = false;
        if (ok)
            send_response(sock, id, 0, NULL, NULL);
        else
            send_error(sock, id, "DAP disconnect failed");
    } else if (strcmp(request, "swj_sequence") == 0) {
        int length = 0;
        char bits_token[96];
        uint8_t data[32];
        if (!arg_int(args, 0, &length) || length < 0 || length > 256 ||
            !raw_swj_bits(line, bits_token, sizeof(bits_token))) {
            send_error(sock, id, "invalid swj_sequence arguments");
        } else {
            int bits_count = length ? length : 256;
            size_t nbytes = (size_t)(bits_count + 7) / 8;
            if (!decimal_to_le_bytes(bits_token, data, nbytes) ||
                !dap_swj_sequence((uint8_t)(bits_count & 0xFF), data, nbytes)) {
                send_error(sock, id, "SWJ sequence failed");
            } else {
                send_response(sock, id, 0, NULL, NULL);
            }
        }
    } else if (strcmp(request, "set_clock") == 0) {
        uint32_t frequency = 0;
        if (!arg_u32(args, 0, &frequency) || !dap_set_clock(frequency))
            send_error(sock, id, "set_clock failed");
        else
            send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "reset") == 0) {
        if (dap_reset())
            send_response(sock, id, 0, NULL, NULL);
        else
            send_error(sock, id, "reset failed");
    } else if (strcmp(request, "assert_reset") == 0) {
        bool asserted = false;
        if (!arg_bool(args, 0, &asserted)) {
            send_error(sock, id, "invalid assert_reset argument");
        } else {
            bool ok;
            dap_swj_pins(asserted ? 0 : PYOCD_NRESET, PYOCD_NRESET, &ok);
            if (ok)
                send_response(sock, id, 0, NULL, NULL);
            else
                send_error(sock, id, "assert_reset failed");
        }
    } else if (strcmp(request, "is_reset_asserted") == 0) {
        bool ok;
        uint8_t state = dap_swj_pins(0, PYOCD_NRESET, &ok);
        if (!ok)
            send_error(sock, id, "is_reset_asserted failed");
        else
            send_response(sock, id, 0, cJSON_CreateBool((state & PYOCD_NRESET) == 0), NULL);
    } else if (strcmp(request, "flush") == 0) {
        send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "read_dp") == 0) {
        uint32_t addr, value;
        if (!arg_u32(args, 0, &addr) || !dap_read_dp(addr, &value))
            send_error(sock, id, "read_dp failed");
        else
            send_response(sock, id, 0, cJSON_CreateNumber(value), NULL);
    } else if (strcmp(request, "write_dp") == 0) {
        uint32_t addr, value;
        if (!arg_u32(args, 0, &addr) || !arg_u32(args, 1, &value) ||
            !dap_write_dp(addr, value))
            send_error(sock, id, "write_dp failed");
        else
            send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "read_ap") == 0) {
        uint32_t addr, value;
        if (!arg_u32(args, 0, &addr) || !dap_read_ap(addr, &value))
            send_error(sock, id, "read_ap failed");
        else
            send_response(sock, id, 0, cJSON_CreateNumber(value), NULL);
    } else if (strcmp(request, "write_ap") == 0) {
        uint32_t addr, value;
        if (!arg_u32(args, 0, &addr) || !arg_u32(args, 1, &value) ||
            !dap_write_ap(addr, value))
            send_error(sock, id, "write_ap failed");
        else
            send_response(sock, id, 0, NULL, NULL);
    } else if (strcmp(request, "read_ap_multiple") == 0) {
        uint32_t addr, count;
        if (!arg_u32(args, 0, &addr) || !arg_u32(args, 1, &count) ||
            count == 0 || count > 4096) {
            send_error(sock, id, "invalid read_ap_multiple arguments");
        } else {
            uint32_t *values = calloc(count, sizeof(uint32_t));
            if (!values || !dap_read_ap_multiple(addr, count, values)) {
                free(values);
                send_error(sock, id, "read_ap_multiple failed");
            } else {
                cJSON *arr = cJSON_CreateArray();
                for (uint32_t i = 0; i < count; i++)
                    cJSON_AddItemToArray(arr, cJSON_CreateNumber(values[i]));
                free(values);
                send_response(sock, id, 0, arr, NULL);
            }
        }
    } else if (strcmp(request, "write_ap_multiple") == 0) {
        cJSON *data = arg_item(args, 1);
        uint32_t addr;
        int count = cJSON_GetArraySize(data);
        if (!arg_u32(args, 0, &addr) || count <= 0 || count > 4096) {
            send_error(sock, id, "invalid write_ap_multiple arguments");
        } else {
            uint32_t *values = calloc((size_t)count, sizeof(uint32_t));
            bool valid = values != NULL;
            for (int i = 0; valid && i < count; i++) {
                cJSON *v = cJSON_GetArrayItem(data, i);
                if (!cJSON_IsNumber(v))
                    valid = false;
                else
                    values[i] = (uint32_t)v->valuedouble;
            }
            if (!valid || !dap_write_ap_multiple(addr, (uint32_t)count, values)) {
                free(values);
                send_error(sock, id, "write_ap_multiple failed");
            } else {
                free(values);
                send_response(sock, id, 0, NULL, NULL);
            }
        }
    } else if (strcmp(request, "get_memory_interface_for_ap") == 0) {
        uint32_t version, nominal;
        if (!arg_u32(args, 0, &version) || !arg_u32(args, 1, &nominal) ||
            version != 1 || nominal > 0xFF) {
            send_response(sock, id, 0, cJSON_CreateNull(), NULL);
        } else {
            s_mem_ap = nominal;
            send_response(sock, id, 0, cJSON_CreateNumber(0), NULL);
        }
    } else if (strcmp(request, "read_mem") == 0) {
        uint32_t handle, addr, size, value;
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || !arg_u32(args, 2, &size) ||
            (size != 8 && size != 16 && size != 32) ||
            !ap_mem_read(addr, size, &value)) {
            send_error(sock, id, "read_mem failed");
        } else {
            send_response(sock, id, 0, cJSON_CreateNumber(value), NULL);
        }
    } else if (strcmp(request, "write_mem") == 0) {
        uint32_t handle, addr, value, size;
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || !arg_u32(args, 2, &value) ||
            !arg_u32(args, 3, &size) ||
            (size != 8 && size != 16 && size != 32) ||
            !ap_mem_write(addr, size, value)) {
            send_error(sock, id, "write_mem failed");
        } else {
            send_response(sock, id, 0, NULL, NULL);
        }
    } else if (strcmp(request, "read_block32") == 0) {
        uint32_t handle, addr, count;
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || !arg_u32(args, 2, &count) ||
            count == 0 || count > 16384) {
            send_error(sock, id, "invalid read_block32 arguments");
        } else {
            uint32_t *values = calloc(count, sizeof(uint32_t));
            if (!values || !ap_mem_read_block32(addr, count, values)) {
                free(values);
                send_error(sock, id, "read_block32 failed");
            } else {
                cJSON *arr = cJSON_CreateArray();
                for (uint32_t i = 0; i < count; i++)
                    cJSON_AddItemToArray(arr, cJSON_CreateNumber(values[i]));
                free(values);
                send_response(sock, id, 0, arr, NULL);
            }
        }
    } else if (strcmp(request, "write_block32") == 0) {
        cJSON *data = arg_item(args, 2);
        uint32_t handle, addr;
        int count = cJSON_GetArraySize(data);
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || count <= 0 || count > 16384) {
            send_error(sock, id, "invalid write_block32 arguments");
        } else {
            uint32_t *values = calloc((size_t)count, sizeof(uint32_t));
            bool valid = values != NULL;
            for (int i = 0; valid && i < count; i++) {
                cJSON *v = cJSON_GetArrayItem(data, i);
                if (!cJSON_IsNumber(v))
                    valid = false;
                else
                    values[i] = (uint32_t)v->valuedouble;
            }
            if (!valid || !ap_mem_write_block32(addr, (uint32_t)count, values)) {
                free(values);
                send_error(sock, id, "write_block32 failed");
            } else {
                free(values);
                send_response(sock, id, 0, NULL, NULL);
            }
        }
    } else if (strcmp(request, "read_block8") == 0) {
        uint32_t handle, addr, count;
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || !arg_u32(args, 2, &count) ||
            count == 0 || count > 16384) {
            send_error(sock, id, "invalid read_block8 arguments");
        } else {
            uint8_t *bytes = calloc(count, 1);
            if (!bytes || !ap_mem_read_block8(addr, count, bytes)) {
                free(bytes);
                send_error(sock, id, "read_block8 failed");
            } else {
                cJSON *arr = cJSON_CreateArray();
                for (uint32_t i = 0; i < count; i++)
                    cJSON_AddItemToArray(arr, cJSON_CreateNumber(bytes[i]));
                free(bytes);
                send_response(sock, id, 0, arr, NULL);
            }
        }
    } else if (strcmp(request, "write_block8") == 0) {
        cJSON *data = arg_item(args, 2);
        uint32_t handle, addr;
        int count = cJSON_GetArraySize(data);
        if (!arg_u32(args, 0, &handle) || handle != 0 ||
            !arg_u32(args, 1, &addr) || count <= 0 || count > 16384) {
            send_error(sock, id, "invalid write_block8 arguments");
        } else {
            uint8_t *bytes = calloc((size_t)count, 1);
            bool valid = bytes != NULL;
            for (int i = 0; valid && i < count; i++) {
                cJSON *v = cJSON_GetArrayItem(data, i);
                if (!cJSON_IsNumber(v))
                    valid = false;
                else
                    bytes[i] = (uint8_t)((uint32_t)v->valuedouble & 0xFF);
            }
            if (!valid || !ap_mem_write_block8(addr, (uint32_t)count, bytes)) {
                free(bytes);
                send_error(sock, id, "write_block8 failed");
            } else {
                free(bytes);
                send_response(sock, id, 0, NULL, NULL);
            }
        }
    } else if (strcmp(request, "swo_start") == 0 ||
               strcmp(request, "swo_stop") == 0 ||
               strcmp(request, "swo_read") == 0 ||
               strcmp(request, "swd_sequence") == 0 ||
               strcmp(request, "jtag_sequence") == 0) {
        send_error(sock, id, "not supported");
    } else {
        send_error(sock, id, "unknown request");
    }

    cJSON_Delete(root);
}

// ---------------------------------------------------------------------------
// Line-oriented server
// ---------------------------------------------------------------------------

static int recv_line(int sock, char *buf, size_t cap)
{
    size_t len = 0;
    while (len < cap) {
        int r = recv(sock, buf + len, cap - len, 0);
        if (r <= 0)
            return r;
        size_t end = len + (size_t)r;
        for (size_t i = len; i < end; i++) {
            if (buf[i] == '\n') {
                buf[i] = '\0';
                if (i > 0 && buf[i - 1] == '\r')
                    buf[i - 1] = '\0';
                return (int)i;
            }
        }
        len = end;
    }
    return -2;
}

void pyocd_server_task(void *arg)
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
            .sin_port = htons(PYOCD_PORT),
            .sin_addr.s_addr = htonl(INADDR_ANY),
        };
        if (bind(listen_sock, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
            ESP_LOGE(TAG, "bind %d failed: errno %d", PYOCD_PORT, errno);
            close(listen_sock);
            break;
        }
        if (listen(listen_sock, 1) != 0) {
            ESP_LOGE(TAG, "listen failed: errno %d", errno);
            close(listen_sock);
            break;
        }
        ESP_LOGI(TAG, "listening on %d", PYOCD_PORT);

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
            if (!dap_session_acquire(DAP_SESSION_PYOCD)) {
                ESP_LOGW(TAG, "DAP busy (%s), rejecting pyOCD client",
                         dap_session_owner_name());
                close(sock);
                continue;
            }

            atomic_store(&s_pyocd_sock, sock);
            s_open = false;
            s_connected = false;
            ESP_LOGI(TAG, "client connected");

            while (1) {
                int n = recv_line(sock, s_line, sizeof(s_line));
                if (n <= 0)
                    break;
                if (n == 0)
                    continue;
                handle_request(sock, s_line);
            }

            if (s_connected)
                dap_disconnect();
            s_connected = false;
            s_open = false;
            atomic_store(&s_pyocd_sock, -1);
            dap_session_release(DAP_SESSION_PYOCD);
            close(sock);
            ESP_LOGI(TAG, "client disconnected");
        }

        close(listen_sock);
    }

    vTaskDelete(NULL);
}

void pyocd_force_release(void)
{
    int fd = atomic_exchange(&s_pyocd_sock, -1);
    if (fd >= 0) {
        shutdown(fd, SHUT_RDWR);
        ESP_LOGI(TAG, "force release requested");
    }
}

#else // CONFIG_USE_PYOCD_SERVER

void pyocd_server_task(void *arg)
{
    (void)arg;
    vTaskDelete(NULL);
}

void pyocd_force_release(void)
{
}

#endif // CONFIG_USE_PYOCD_SERVER

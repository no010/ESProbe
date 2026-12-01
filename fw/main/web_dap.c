/**
 * @file web_dap.c
 * @brief WebSocket transport for CMSIS-DAP plus a minimal browser console.
 *
 * The browser side uses the MIT-licensed dapjs bundle served from /dap.js.
 * Each binary WebSocket frame is one CMSIS-DAP command packet; the response
 * is one binary frame. Only one DAP owner is allowed at a time.
 */
#include "sdkconfig.h"

#include <stdatomic.h>
#include <stdint.h>
#include <string.h>

#include "main/web_dap.h"
#include "main/web_server.h"
#include "main/access_control.h"
#include "main/dap_session.h"
#include "main/DAP_handle.h"
#include "main/dapjs_bundle.h"
#include "main/dap_frame_guard.h"

#include "esp_http_server.h"
#include "esp_log.h"

static const char *TAG = "WEB_DAP";

#define WS_DAP_MAX_FRAME 1024
#define WS_DAP_RESP_SIZE 1280

#ifdef CONFIG_HTTPD_WS_SUPPORT

static _Atomic int s_dap_fd = -1;

// ---------------------------------------------------------------------------
// Browser console. The dapjs module is served separately from /dap.js.
// ---------------------------------------------------------------------------
static const char kDapHtml[] =
"<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
"<title>ESProbe DAP</title><style>"
"body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:720px;"
"margin:0 auto;padding:16px;color:#333;background:#f5f5f5}"
"h1{font-size:20px;color:#2b5797}"
"input,button{font-size:13px;padding:6px;margin:3px 2px;border:1px solid #ccc;border-radius:4px}"
"button{background:#2b5797;color:#fff;border:0;cursor:pointer}"
"button:disabled{background:#aaa;cursor:default}"
".row{margin:6px 0}.card{background:#fff;border-radius:8px;padding:14px;margin:10px 0}"
"#log{background:#1e1e1e;color:#d4d4d4;padding:10px;border-radius:6px;"
"min-height:120px;max-height:320px;overflow:auto;font-size:12px;white-space:pre-wrap}"
".muted{font-size:12px;color:#666}"
"</style></head><body>"
"<h1>ESProbe DAP Console</h1>"
"<div class=\"card\">"
"<div class=\"row\">PIN <input id=\"pin\" type=\"password\" maxlength=\"15\" placeholder=\"if set\">"
"<button id=\"unlock\">Unlock</button><span id=\"status\" class=\"muted\">disconnected</span></div>"
"<div class=\"row\"><button id=\"connect\">Connect</button>"
"<button id=\"disconnect\" disabled>Disconnect</button>"
"<button id=\"idcode\" disabled>IDCODE</button>"
"<button id=\"halt\" disabled>Halt</button>"
"<button id=\"resume\" disabled>Resume</button>"
"<button id=\"reset\" disabled>Reset</button></div>"
"<div class=\"row\">Addr <input id=\"addr\" value=\"0x20000000\" size=\"12\">"
"Len <input id=\"len\" value=\"16\" size=\"4\">"
"<button id=\"read\" disabled>Read</button></div>"
"<div class=\"row\">Data <input id=\"data\" size=\"36\" placeholder=\"hex bytes\">"
"<button id=\"write\" disabled>Write</button></div>"
"<p class=\"muted\">SWD clock is fixed at 1 MHz (GPIO mode). High-speed SPI mode is not enabled in this console.</p>"
"<pre id=\"log\"></pre><p><a href=\"/\">config</a></p></div>"
"<script type=\"module\">"
"import { CortexM, WebSocketTransport } from '/dap.js';"
"const $=id=>document.getElementById(id);let dap=null,transport=null;"
"function log(s){const l=$('log');l.textContent+=s+'\\n';l.scrollTop=l.scrollHeight;}"
"function withTimeout(p,ms){return Promise.race([p,new Promise((_,rej)=>setTimeout(()=>rej(new Error('timeout')),ms))]);}"
"function setConnected(on){$('connect').disabled=on;$('disconnect').disabled=!on;"
"$('idcode').disabled=!on;$('halt').disabled=!on;$('resume').disabled=!on;$('reset').disabled=!on;"
"$('read').disabled=!on;$('write').disabled=!on;$('status').textContent=on?'connected':'disconnected';}"
"function savePin(v){try{if(v)sessionStorage.setItem('esprobe_pin',v);else sessionStorage.removeItem('esprobe_pin');}catch(e){}}"
"try{const v=sessionStorage.getItem('esprobe_pin');if(v)$('pin').value=v;}catch(e){}"
"async function unlock(){const p=$('pin').value;try{const r=await fetch('/unlock',{method:'POST',"
"headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'pin='+encodeURIComponent(p)});"
"const t=await r.text();log('unlock: '+t);if(r.ok&&p)savePin(p);}catch(e){log('unlock: '+e);}}"
"async function connect(){if(dap)return;try{transport=new WebSocketTransport('ws://'+location.host+'/ws/dap');"
"dap=new CortexM(transport,0,1000000);await withTimeout(dap.connect(),8000);"
"setConnected(true);log('connected at 1 MHz');}"
"catch(e){if(transport){try{transport.close();}catch(_){}}transport=null;dap=null;"
"setConnected(false);log('connect failed: '+e);"
"try{const j=await fetch('/status').then(r=>r.json());log('probe owner: '+j.dap_owner);"
"if(j.auth)log('PIN protection is ON; click Unlock first.');}catch(_){}}}"
"async function disconnect(){try{if(dap)await dap.disconnect();}catch(e){log('disconnect: '+e);}"
"dap=null;transport=null;setConnected(false);}"
"async function idcode(){try{const v=await dap.readDP(0);"
"log('DPIDR = 0x'+(v>>>0).toString(16).padStart(8,'0'));}catch(e){log('IDCODE: '+e);}}"
"async function halt(){try{await dap.halt();log('halted');}catch(e){log('halt: '+e);}}"
"async function resume(){try{await dap.resume();log('resumed');}catch(e){log('resume: '+e);}}"
"async function reset(){try{await dap.reset();log('reset done');}catch(e){log('reset: '+e);}}"
"function parseHex(s){s=s.replace(/0x/gi,'').replace(/[^0-9a-f]/gi,'');"
"if(s.length%2)s='0'+s;const a=new Uint8Array(s.length/2);"
"for(let i=0;i<a.length;i++)a[i]=parseInt(s.substr(i*2,2),16);return a;}"
"async function readMem(){const addr=parseInt($('addr').value),len=parseInt($('len').value);"
"if(!Number.isFinite(addr)||!Number.isFinite(len)||len<=0)return log('bad addr/len');"
"try{const d=await dap.readBytes(addr,len);let s='';"
"for(const b of d)s+=b.toString(16).padStart(2,'0');"
"log('read 0x'+addr.toString(16)+': '+s);}catch(e){log('read: '+e);}}"
"async function writeMem(){const addr=parseInt($('addr').value);const d=parseHex($('data').value);"
"if(!Number.isFinite(addr)||d.length===0)return log('bad addr/data');"
"try{await dap.writeBytes(addr,d);log('wrote '+d.length+' bytes @0x'+addr.toString(16));}"
"catch(e){log('write: '+e);}}"
"$('unlock').onclick=unlock;$('connect').onclick=connect;$('disconnect').onclick=disconnect;"
"$('idcode').onclick=idcode;$('halt').onclick=halt;$('resume').onclick=resume;$('reset').onclick=reset;"
"$('read').onclick=readMem;$('write').onclick=writeMem;"
"window.addEventListener('beforeunload',()=>{if(dap)dap.disconnect();});"
"</script></body></html>";

// ---------------------------------------------------------------------------
// Handlers
// ---------------------------------------------------------------------------

static bool origin_ok(httpd_req_t *req)
{
    char origin[128];
    size_t olen = httpd_req_get_hdr_value_len(req, "Origin");
    if (olen == 0)
        return true; // non-browser WS client
    if (olen >= sizeof(origin) ||
        httpd_req_get_hdr_value_str(req, "Origin", origin, sizeof(origin)) != ESP_OK)
        return false;

    const char *host = strstr(origin, "://");
    if (host == NULL)
        return false;
    host += 3;

    char req_host[128];
    size_t hlen = httpd_req_get_hdr_value_len(req, "Host");
    if (hlen == 0 || hlen >= sizeof(req_host) ||
        httpd_req_get_hdr_value_str(req, "Host", req_host, sizeof(req_host)) != ESP_OK)
        return false;

    return strcmp(host, req_host) == 0;
}

#ifdef CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT
// Runs before the server sends the 101 response, so a rejection is a clean
// failed handshake instead of a post-upgrade socket close.
static esp_err_t ws_dap_pre_handshake(httpd_req_t *req)
{
    if (access_control_has_pin() &&
        !access_control_is_allowed(web_client_ip4(req))) {
        ESP_LOGW(TAG, "WS DAP rejected: unlock with the PIN first");
        httpd_resp_set_status(req, "403 Forbidden");
        httpd_resp_sendstr(req, "Unlock with the PIN first.");
        return ESP_FAIL;
    }
    if (!origin_ok(req)) {
        ESP_LOGW(TAG, "WS DAP rejected by Origin check");
        httpd_resp_set_status(req, "403 Forbidden");
        httpd_resp_sendstr(req, "Bad Origin.");
        return ESP_FAIL;
    }
    if (!dap_session_acquire(DAP_SESSION_WEBSOCKET)) {
        ESP_LOGW(TAG, "WS DAP rejected: busy (%s)", dap_session_owner_name());
        httpd_resp_set_status(req, "409 Conflict");
        httpd_resp_sendstr(req, "DAP busy.");
        return ESP_FAIL;
    }

    int fd = httpd_req_to_sockfd(req);
    if (fd < 0) {
        dap_session_release(DAP_SESSION_WEBSOCKET);
        return ESP_FAIL;
    }
    atomic_store(&s_dap_fd, fd);
    return ESP_OK;
}
#endif

static esp_err_t dap_page_get_handler(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, kDapHtml, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t dap_js_get_handler(httpd_req_t *req)
{
    httpd_resp_set_type(req, "application/javascript");
    httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
    httpd_resp_set_hdr(req, "Cache-Control", "public, max-age=86400");
    return httpd_resp_send(req, (const char *)kDapJsGz, (ssize_t)kDapJsGzLen);
}

static esp_err_t ws_dap_handler(httpd_req_t *req)
{
    if (req->method == HTTP_GET) { // handshake
#ifndef CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT
        // Fallback for configurations without the pre-handshake hook: IDF has
        // already sent the 101 response here, so close the socket on rejection.
        if (access_control_has_pin() &&
            !access_control_is_allowed(web_client_ip4(req))) {
            ESP_LOGW(TAG, "WS DAP rejected: unlock with the PIN first");
            return ESP_FAIL;
        }
        if (!origin_ok(req)) {
            ESP_LOGW(TAG, "WS DAP rejected by Origin check");
            return ESP_FAIL;
        }
        if (!dap_session_acquire(DAP_SESSION_WEBSOCKET)) {
            ESP_LOGW(TAG, "WS DAP rejected: busy (%s)", dap_session_owner_name());
            return ESP_FAIL;
        }

        int fd = httpd_req_to_sockfd(req);
        if (fd < 0) {
            dap_session_release(DAP_SESSION_WEBSOCKET);
            return ESP_FAIL;
        }
        atomic_store(&s_dap_fd, fd);
#endif
#ifdef CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT
        if (atomic_load(&s_dap_fd) != httpd_req_to_sockfd(req)) {
            ESP_LOGW(TAG, "WS DAP handshake without a session");
            return ESP_FAIL;
        }
#endif
        ESP_LOGI(TAG, "WS DAP connected");
        return ESP_OK;
    }

    if (atomic_load(&s_dap_fd) != httpd_req_to_sockfd(req)) {
        ESP_LOGW(TAG, "WS DAP frame on an unauthenticated socket");
        return ESP_FAIL;
    }

    httpd_ws_frame_t frame = {0};
    esp_err_t err = httpd_ws_recv_frame(req, &frame, 0);
    if (err != ESP_OK)
        return err;

    if (frame.type == HTTPD_WS_TYPE_CLOSE)
        return ESP_OK;

    if (frame.type != HTTPD_WS_TYPE_BINARY || frame.len == 0 ||
        frame.len > WS_DAP_MAX_FRAME) {
        ESP_LOGW(TAG, "WS DAP bad frame type=%d len=%u",
                 (int)frame.type, (unsigned)frame.len);
        return ESP_FAIL; // close; release in web_dap_on_close()
    }

    uint8_t reqbuf[WS_DAP_MAX_FRAME];
    frame.payload = reqbuf;
    err = httpd_ws_recv_frame(req, &frame, frame.len);
    if (err != ESP_OK)
        return err;

    if (!dap_request_ok(reqbuf, frame.len, WS_DAP_RESP_SIZE)) {
        ESP_LOGW(TAG, "WS DAP rejected unsafe request");
        return ESP_FAIL;
    }

    uint8_t resp[WS_DAP_RESP_SIZE];
    int n = dap_execute_locked(reqbuf, resp, 1000);
    if (n <= 0) {
        ESP_LOGW(TAG, "WS DAP command failed");
        return ESP_FAIL;
    }

    httpd_ws_frame_t out = {
        .type = HTTPD_WS_TYPE_BINARY,
        .payload = resp,
        .len = (size_t)n,
    };
    return httpd_ws_send_frame(req, &out);
}

// ---------------------------------------------------------------------------
// Registration
// ---------------------------------------------------------------------------

esp_err_t web_dap_register(httpd_handle_t server)
{
    static const httpd_uri_t uri_page = {
        .uri = "/dap", .method = HTTP_GET, .handler = dap_page_get_handler };
    static const httpd_uri_t uri_js = {
        .uri = "/dap.js", .method = HTTP_GET, .handler = dap_js_get_handler };
    static const httpd_uri_t uri_ws = {
        .uri = "/ws/dap", .method = HTTP_GET, .handler = ws_dap_handler,
        .is_websocket = true,
#ifdef CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT
        .ws_pre_handshake_cb = ws_dap_pre_handshake,
#endif
    };

    esp_err_t err = httpd_register_uri_handler(server, &uri_page);
    if (err != ESP_OK)
        return err;
    err = httpd_register_uri_handler(server, &uri_js);
    if (err != ESP_OK)
        return err;
    return httpd_register_uri_handler(server, &uri_ws);
}

void web_dap_on_close(int sockfd)
{
    int expected = sockfd;
    if (atomic_compare_exchange_strong(&s_dap_fd, &expected, -1)) {
        dap_session_release(DAP_SESSION_WEBSOCKET);
        ESP_LOGI(TAG, "WS DAP disconnected");
    }
}

void web_dap_force_release(void)
{
    int fd = atomic_exchange(&s_dap_fd, -1);
    if (fd >= 0) {
        dap_session_release(DAP_SESSION_WEBSOCKET);
        ESP_LOGI(TAG, "WS DAP force released");
    }
}

#else // CONFIG_HTTPD_WS_SUPPORT

esp_err_t web_dap_register(httpd_handle_t server)
{
    (void)server;
    return ESP_ERR_NOT_SUPPORTED;
}

void web_dap_on_close(int sockfd)
{
    (void)sockfd;
}

void web_dap_force_release(void)
{
}

#endif // CONFIG_HTTPD_WS_SUPPORT

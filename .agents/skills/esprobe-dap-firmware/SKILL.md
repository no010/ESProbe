---
name: esprobe-dap-firmware
description: ESProbe wireless CMSIS-DAP debug probe firmware for ESP32-C3, based on ESP-IDF 5.5.x. Use when working with the fw/ directory, building/flashing firmware, modifying DAP/SWD/JTAG behavior, adapting GPIO pin mappings, adding or debugging network transports (CMSIS-DAP over TCP 4441, pyOCD JSON 5555, elaphureLink 3240, optional USBIP), or updating WiFi/web/OTA/PIN features.
---

# ESProbe DAP Firmware

Wireless CMSIS-DAP probe firmware. The default build exposes native CMSIS-DAP over TCP (4441), a pyOCD remote-probe JSON server (5555) and elaphureLink (3240); USBIP (3240) is compiled out by default. A web portal provides WiFi setup, status, OTA, a serial terminal, a Web DAP console and optional PIN access control.

User-facing documentation lives in `docs/user-manual.md`; developer documentation in `fw/README.md`. This skill records the technical facts an AI coder needs.

## Project Layout

```
fw/
├── CMakeLists.txt              # Project root, IDF_TARGET=esp32c3
├── sdkconfig.defaults          # Default Kconfig for ESP32-C3
├── main/
│   ├── main.c                  # app_main: NVS, PIN, OTA confirm, DAP, WiFi, mDNS, web, tasks
│   ├── Kconfig.projbuild       # Transport switches, WiFi credentials, AP fallback
│   ├── wifi_handle.c           # STA, multi-AP rotation, AP fallback, static IP
│   ├── wifi_config_store.c     # NVS WiFi credentials (Kconfig fallback)
│   ├── web_server.c            # HTTP portal, /status, /ota, /terminal, /ws/uart, endpoint registration
│   ├── web_dap.c               # /dap, /dap.js, /ws/dap
│   ├── access_control.c        # Optional PIN gate (NVS + per-IP sessions)
│   ├── dap_session.c           # Single-owner arbitration
│   ├── dap_frame_guard.c       # CMSIS-DAP request bounds checking
│   ├── dapjs_bundle.c          # gzip dapjs bundle served at /dap.js
│   ├── tcp_server.c            # TCP 3240 listener (USBIP + elaphureLink dispatch)
│   ├── usbip_server.c          # USBIP stage1/2 state machine
│   ├── tcp_dap_server.c        # CMSIS-DAP over TCP (default 4441)
│   ├── pyocd_server.c          # pyOCD remote-probe JSON server (default 5555)
│   ├── DAP_handle.c            # Ringbuffer + execute lock + DAP worker
│   ├── uart_bridge.c           # UART1 <-> TCP 1234 / WebSocket, shared claim
│   ├── led_status.c            # Status LED patterns
│   ├── button_handle.c         # BOOT button: clear WiFi / target nRESET
│   ├── timer.c                 # DAP timestamp via esp_timer (1 MHz)
│   ├── ota_rollback.c          # OTA image confirmation after 10 s
│   ├── dap_configuration.h     # FW version, WinUSB, packet size, SPI SIO
│   └── wifi_configuration.h    # WiFi list, static IP, feature toggles
├── components/
│   ├── DAP/                    # CMSIS-DAP core + GPIO/SPI adaptation
│   ├── USBIP/                  # USB descriptors + MSOS20
│   └── elaphureLink/           # elaphureLink handshake + DAP framing
├── scripts/
│   ├── verify_build.ps1        # Build gate (loads IDF env, builds, checks binary)
│   ├── test_uart_bridge.py     # UART bridge test (needs hardware)
│   └── gen_dapjs_bundle.py     # Regenerates dapjs_bundle.c
├── test_host/
│   └── test_protocol.c         # Host-side protocol unit tests
└── managed_components/
    └── espressif__mdns/        # Component manager dependency (1.11.0)
```

## Build & Flash

Prerequisites (Windows):
- ESP-IDF v5.5.4
- Launch IDF PowerShell: `& . 'C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1'`
- Target: ESP32-C3-WROOM-02-N4

```powershell
cd fw
idf.py build
idf.py -p COMxx flash monitor
```

Project-owned verification (build + binary check, auto-loads IDF env):

```powershell
pwsh -File fw/scripts/verify_build.ps1
```

Run it after any firmware change; exit code 0 confirms `fw/build/esprobe_dap.bin` was produced.

Host-side protocol tests (no hardware):

```bash
gcc -Wall -Wextra -Werror -I fw fw/test_host/test_protocol.c -o test_protocol && ./test_protocol
```

CI (`.github/workflows/build.yml`) runs the host tests and an ESP-IDF v5.5.4 firmware build, and uploads the app, bootloader, partition table and `ota_data_initial.bin`.

Partition layout (`two_ota`, 4 MB): nvs 0x9000/0x4000, otadata 0xD000/0x2000, phy_init 0xF000/0x1000, factory 0x10000/1 MB, ota_0 0x110000/1 MB, ota_1 0x210000/1 MB. Verify with `idf.py partition-table`.

`idf.py flash` writes `ota_data_initial.bin` as well, which normally resets the boot pointer. If you write only the app manually, or need to clear OTA state, erase otadata (or `idf.py erase-flash`) before expecting a factory image to boot.

## Key Configuration

### Transports and web (main/Kconfig.projbuild + sdkconfig.defaults)

| Option | Default | Notes |
|--------|---------|-------|
| `CONFIG_USE_TCP_DAP_SERVER` | y | CMSIS-DAP over TCP |
| `CONFIG_TCP_DAP_PORT` | 4441 | frame: `DAP\0` + u16le len + type |
| `CONFIG_USE_PYOCD_SERVER` | y | pyOCD remote-probe JSON |
| `CONFIG_PYOCD_JSON_PORT` | 5555 | newline-delimited JSON |
| `CONFIG_USE_ELAPHURELINK` | y | Keil AGDI path on TCP 3240 |
| `CONFIG_USE_USBIP_SERVER` | n | Legacy USBIP, shares TCP 3240 |
| `CONFIG_USE_AP_FALLBACK` | y | After 10 failed STA attempts |
| `CONFIG_WIFI_SSID_1/2` | OTA / DAP | Placeholder credentials; NVS overrides SSID 1 |
| `CONFIG_AP_SSID_PREFIX` | ESProbe | AP SSID becomes `ESProbe-XXXX` |
| `CONFIG_AP_PASSWORD` | empty | Open AP by default |

`CONFIG_USE_WEBSOCKET_DAP` remains in Kconfig but is not referenced by code.

### Feature toggles (headers)

| Macro | Default | Purpose |
|-------|---------|---------|
| `ESPROBE_FW_VERSION` | 1.0.0 | DAP_Info firmware version |
| `USE_WINUSB` | 1 | WinUSB bulk (512 B packets) |
| `USE_SPI_SIO` | 1 | MOSI only, no MISO loopback |
| `USE_UART_BRIDGE` | 1 | UART1 TCP bridge on 1234 |
| `USE_STATIC_IP` | commented out | Enables hardcoded 192.168.137.123 in `wifi_handle.c` |
| `USE_MDNS` | 1 | `dap.local` |
| `USE_WEB_SERVER` | 1 | HTTP portal on 80 |
| `DAP_JTAG` | 0 | JTAG disabled, SWD only |

### Hardware Pin Mapping (ESP32-C3)

| Signal | GPIO | Note |
|--------|------|------|
| SWCLK | 6 | FSPICLK, IOMUX, SPI accelerated |
| SWDIO | 7 | FSPID / MOSI, SIO mode |
| UART1 TX | 4 | TCP bridge TX |
| UART1 RX | 5 | TCP bridge RX |
| nRESET | 2 | Open-drain, pull-up |
| nTRST/TDI | 10 | JTAG disabled, reserved |
| LED (blue) | 0 | Active low |
| BOOT | 9 | Active low; long press clears WiFi |

CPU_CLOCK is 160 MHz. Drive strength for SWCLK/SWDIO is 5 mA.

### SDKConfig critical values

- `CONFIG_PARTITION_TABLE_TWO_OTA=y`
- `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y`
- `CONFIG_HTTPD_WS_SUPPORT=y`
- `CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT=y`
- `CONFIG_ESP_WIFI_STATIC_RX_BUFFER_NUM=25`
- `CONFIG_ESP_WIFI_RX_BA_WIN=32`
- `CONFIG_ESP_WIFI_TX_BA_WIN=32`
- `CONFIG_UART_ISR_IN_IRAM=y`

## Common Modifications

### Changing WiFi credentials
Preferred: use the web portal (`POST /save`), which stores credentials in NVS and reboots. Compile-time defaults live under `wireless dap config → WiFi Configuration` in `menuconfig`; `wifi_config_store` overrides entry 0 with NVS credentials and keeps entry 1 as fallback.

### Changing static IP
`USE_STATIC_IP` is commented out. When enabled, the address is hardcoded in `wifi_handle.c` (`ESP_IP4TOADDR`); the `DAP_IP_*` macros in `wifi_configuration.h` are not wired.

### Disabling SPI acceleration
There is no single toggle. SPI mode is selected at runtime by `DAP_SPI_Init()` / `DAP_SPI_Deinit()` in `spi_switch.c`. To force GPIO mode, stub `DAP_SPI_Init()` or keep the requested clock below 10 MHz.

### Adding a transport
1. Add an owner to `dap_session.h`.
2. Gate with `access_control_is_allowed()` and `dap_session_acquire()`.
3. Execute commands through `dap_execute_locked()`.
4. Create the task from `main.c` under a Kconfig switch.
5. Add the port to `/status` and mDNS TXT records.

### Adding a new ESP target
1. Add `CONFIG_IDF_TARGET_*` blocks in `DAP_config.h`, `gpio_op.h`, `gpio_common.h`, `spi_switch.c`, `wifi_handle.c`, `uart_bridge.c`, `led_status.c`, `button_handle.c`.
2. Use `gpio_ll_*` HAL for RISC-V targets.
3. Verify SPI2 IOMUX register names in the new TRM.

## Architecture Notes

### Tasking model

| Task | Priority | Stack | Core | Role |
|------|----------|-------|------|------|
| `tcp_server` | 14 | 8192 | 0 | TCP 3240 USBIP/elaphureLink |
| `DAP_Task` | 10 | 8192 | 0 | USBIP ringbuffer worker |
| `tcp_dap` | 10 | 8192 | 0 | TCP 4441 |
| `pyocd` | 10 | 8192 | 0 | TCP 5555 |
| `uart_server` | 2 | 2048 | any | UART/TCP bridge |
| `httpd` | IDF default | 12288 | any | HTTP + WebSocket |
| `ws_uart` | 3 | 3072 | any | Per Web terminal client |

`dap_session.c` allows only one owner at a time. `/dap/release` force-releases web/tcp/pyocd; USBIP/elaphureLink must be disconnected by the host.

### DAP execution paths
- USBIP: ringbuffer + `DAP_Task` + notifications
- elaphureLink: synchronous `DAP_ExecuteCommand()` in `tcp_server`
- TCP DAP / WebSocket DAP / pyOCD: `dap_execute_locked()` with a mutex
- `dap_frame_guard.c` bounds block counts and read lengths before execution

### Web endpoints
`GET /`, `POST /save`, `GET /status`, `POST /ota`, `POST /unlock`, `POST /pin`, `GET /terminal`, `POST /dap/release`, `GET /dap`, `GET /dap.js`, `WS /ws/dap`, `WS /ws/uart`.

When a PIN is set, write endpoints require `X-ESProbe-PIN`; debug/UART ports and WebSockets require the client IP to be unlocked via `POST /unlock` (4 sessions, until reboot). PIN is plain HTTP, LAN deterrent only.

## Known Issues & Constraints

- **SPI acceleration unverified**: `spi_op.c` timing needs logic-analyzer validation. Fallback: keep SWD clock below 10 MHz.
- **JTAG disabled**: `DAP_JTAG 0`; SWD only.
- **USBIP default off**: unstable on some Windows hosts; enable only when needed. elaphureLink and USBIP share TCP 3240.
- **Single DAP owner**: all transports share one physical DAP.
- **Web DAP fixed at 1 MHz GPIO mode**: browser console is for sanity checks only.
- **pyOCD server is a subset**: connect/transfer/reset/SWJ, no SWO/trace; remote clients must pass `--target`.
- **PIN not cleared by BOOT long-press**: only WiFi NVS is cleared. Erase NVS/flash to reset a forgotten PIN.
- **Static IP hardcoded**: `wifi_configuration.h` macros are not wired.
- **OTA first migration**: moving from a single-app table to `two_ota` requires a USB full flash; NVS offset changes can invalidate old WiFi credentials.
- **Stale sdkconfig**: if OTA reports "No OTA partition", delete `fw/sdkconfig` and rebuild from defaults.
- **Timestamp wrap**: `esp_timer_get_time()` wraps after ~71 minutes.
- **Task WDT not initialized**: `CONFIG_ESP_TASK_WDT_INIT` is not set, so stuck tasks do not auto-reset.
- **elaphureLink proxy**: `components/elaphureLink` implements handshake/DAP framing; `DAP_vendor.c` still stubs `ID_DAP_Vendor8`.

## References

- User manual: `docs/user-manual.md`
- Firmware developer guide: `fw/README.md`
- Hardware: `hardware/README.md`
- DAP core & SPI: `references/dap-core.md`
- USBIP protocol & descriptors: `references/usbip-protocol.md`
- Hardware pinout & SoC differences: `references/hardware-pinout.md`
- ESP-IDF migration: `references/idf-migration.md`

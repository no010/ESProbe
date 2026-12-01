# ESProbe 固件开发文档

基于 ESP-IDF 5.5.4 的无线 CMSIS-DAP 固件，目标芯片 ESP32-C3（模组 ESP32-C3-WROOM-02-N4，4 MB Flash）。

文档更新：**2026-12-01**。

使用者请先读 [ESProbe 使用手册](../docs/user-manual.md)。本文面向需要构建、修改或移植固件的开发者。

---

## 1. 架构概览

```text
主机工具
├── Keil µVision ── elaphureLink ── TCP 3240 ─┐
├── probe-rs ───── CMSIS-DAP TCP ── TCP 4441 ─┤
├── pyOCD ──────── remote JSON ─── TCP 5555 ──┤
├── OpenOCD/IAR ── USBIP ───────── TCP 3240 ──┤
├── 浏览器 ─────── WebSocket DAP ── TCP 80 ────┤
└── 串口工具 ───── UART/TCP ────── TCP 1234 ──┤
                                             ▼
                                   dap_session 单会话仲裁
                                             ▼
                                   DAP 核心（CMSIS-DAP v2.1.0）
                                             ▼
                                   SWD：GPIO bit-bang / SPI2 加速
                                             ▼
                                          目标 MCU
```

所有传输共用同一个 DAP 和同一组 SWD 引脚。`dap_session.c` 保证同一时间只有一个占用者；第二个客户端会收到 busy 并断开。

---

## 2. 环境要求

| 项目 | 版本 / 路径 |
|------|-------------|
| ESP-IDF | v5.5.4 |
| Python | 3.13（ESP-IDF 安装器提供的 venv） |
| 目标芯片 | ESP32-C3 |
| 模组 | ESP32-C3-WROOM-02-N4，4 MB Flash |
| 构建系统 | CMake + Ninja |
| 托管组件 | `espressif/mdns` 1.11.0 |

Windows 下先加载 IDF 环境（路径按本机安装调整）：

```powershell
& 'C:\Program Files\PowerShell\7\pwsh.exe' -ExecutionPolicy Bypass -NoProfile -Command "& {. 'C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1'}"
```

---

## 3. 构建、烧录与验证

### 3.1 构建

```bash
cd fw

# 首次或修改 sdkconfig 后建议完整构建
idf.py fullclean
idf.py build

# 烧录并查看串口日志
idf.py -p COMxx flash monitor
```

构建产物：

- `build/esprobe_dap.bin`（应用）
- `build/bootloader/bootloader.bin`
- `build/partition_table/partition-table.bin`
- `build/ota_data_initial.bin`

日志同时输出到 UART0（TXD0/RXD0 测试点，115200）和 USB-C 的 ESP32-C3 原生 USB-Serial/JTAG（CDC）；`idf.py monitor` 按所选端口使用对应通道，USB CDC 不需要设置波特率。

### 3.2 验证门

每次修改固件后运行：

```powershell
pwsh -File fw/scripts/verify_build.ps1
```

脚本会：

1. 自动定位并加载 ESP-IDF PowerShell profile
2. 清除 Git Bash 的 `MSYSTEM`（否则 IDF 5.5 可能静默跳过 main）
3. 执行 `idf.py build`
4. 校验 `build/esprobe_dap.bin` 存在

退出码 0 表示构建通过。

### 3.3 主机端协议单测

不需要硬件：

```bash
gcc -Wall -Wextra -Werror -I fw fw/test_host/test_protocol.c -o test_protocol
./test_protocol
```

覆盖：

- elaphureLink 握手报文和 wire-format ABI
- USBIP stage1/stage2 头结构与命令码
- 大端读取、未对齐访问等纯逻辑

### 3.4 CI

`.github/workflows/build.yml` 在 push/PR 到 `main` 且改动 `fw/**` 时执行：

- **host-tests**：编译并运行 `fw/test_host/test_protocol.c`
- **firmware**：用 `espressif/esp-idf-ci-action`（IDF v5.5.4）构建 ESP32-C3 固件
- 上传 `esprobe_dap.bin`、bootloader、分区表和 `ota_data_initial.bin`

### 3.5 串口桥接测试

需要真机：

```bash
python fw/scripts/test_uart_bridge.py --host <IP> --loopback
python fw/scripts/test_uart_bridge.py --host <IP> --baud 921600 --throughput 10
```

`--loopback` 需要短接 IO4 和 IO5。

---

## 4. 分区与烧录布局

当前 `two_ota` 默认布局（4 MB）：

| 分区 | 偏移 | 大小 | 用途 |
|------|------|------|------|
| nvs | 0x009000 | 0x004000 | WiFi 凭证、PIN |
| otadata | 0x00D000 | 0x002000 | OTA 启动记录 |
| phy_init | 0x00F000 | 0x001000 | RF 校准 |
| factory | 0x010000 | 0x100000 | 出厂应用 |
| ota_0 | 0x110000 | 0x100000 | OTA 槽 0 |
| ota_1 | 0x210000 | 0x100000 | OTA 槽 1 |

查看当前工程实际分区：

```bash
idf.py partition-table
```

手动全量烧录：

```bash
esptool.py --chip esp32c3 -p COMxx -b 460800 write_flash \
  0x0     build/bootloader/bootloader.bin \
  0x8000  build/partition_table/partition-table.bin \
  0xd000  build/ota_data_initial.bin \
  0x10000 build/esprobe_dap.bin
```

`idf.py flash` 会同时写入 `ota_data_initial.bin`，通常会重置启动指针。如果你只手动写 app，或要彻底清空 OTA 状态，再擦除 otadata：

```bash
esptool.py --chip esp32c3 -p COMxx erase_region 0xd000 0x2000
```

或直接 `idf.py -p COMxx erase-flash` 后重新烧录。

---

## 5. 项目结构

```text
fw/
├── CMakeLists.txt              # 根 CMake，IDF_TARGET=esp32c3
├── sdkconfig.defaults          # IDF Kconfig 默认值
├── main/
│   ├── main.c                  # app_main：NVS、访问控制、OTA 确认、DAP、WiFi、mDNS、Web、任务
│   ├── Kconfig.projbuild       # 传输开关、WiFi、AP 回退
│   ├── wifi_handle.c/h         # STA、多 AP 轮询、AP 回退、静态 IP、mDNS 前初始化
│   ├── wifi_config_store.c/h   # NVS WiFi 凭证（Kconfig 回退）
│   ├── web_server.c/h          # HTTP 门户、状态、OTA、Web 终端、Web DAP 注册
│   ├── web_dap.c/h             # /dap、/dap.js、/ws/dap
│   ├── access_control.c/h      # PIN、NVS、IP 会话白名单
│   ├── dap_session.c/h         # 单会话仲裁
│   ├── dap_frame_guard.c/h     # DAP 请求边界检查
│   ├── dapjs_bundle.c/h        # 浏览器 dapjs gzip bundle
│   ├── tcp_server.c/h          # TCP 3240：USBIP + elaphureLink 协议分发
│   ├── usbip_server.c/h        # USBIP Stage1/2 状态机
│   ├── tcp_dap_server.c/h      # CMSIS-DAP over TCP（4441）
│   ├── pyocd_server.c/h        # pyOCD remote probe JSON（5555）
│   ├── DAP_handle.c/h          # DAP ringbuffer、执行锁、工作线程
│   ├── uart_bridge.c/h         # UART1 <-> TCP 1234 / WebSocket
│   ├── led_status.c/h          # 状态 LED
│   ├── button_handle.c/h       # BOOT 键：清 WiFi / nRESET
│   ├── timer.c/h               # DAP 时间戳（esp_timer，1 MHz）
│   ├── ota_rollback.c/h        # OTA 镜像确认/回滚
│   ├── dap_configuration.h     # 固件版本、WinUSB、包大小、SPI SIO
│   └── wifi_configuration.h    # WiFi 列表、静态 IP、mDNS、UART/Web 开关
├── components/
│   ├── DAP/                    # CMSIS-DAP v2.1.0 + ESP32 GPIO/SPI 适配
│   ├── USBIP/                  # USB 描述符、MSOS20、控制请求
│   └── elaphureLink/           # elaphureLink 握手与 DAP 帧
├── scripts/
│   ├── verify_build.ps1        # 构建验证门
│   ├── test_uart_bridge.py     # UART 桥接测试
│   └── gen_dapjs_bundle.py     # 生成 dapjs_bundle.c
├── test_host/
│   └── test_protocol.c         # 主机端协议单测
├── managed_components/
│   └── espressif__mdns/        # Component Manager 依赖
└── dependencies.lock
```

---

## 6. 配置系统

修改配置前先确认层级，避免改错位置。

### 6.1 `sdkconfig.defaults`（IDF Kconfig）

- Flash：DIO，80 MHz，4 MB
- 分区表：`CONFIG_PARTITION_TABLE_TWO_OTA=y`
- 回滚：`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y`
- WebSocket：`CONFIG_HTTPD_WS_SUPPORT=y`、`CONFIG_HTTPD_WS_PRE_HANDSHAKE_CB_SUPPORT=y`
- 默认传输：
  - `CONFIG_USE_TCP_DAP_SERVER=y`，`CONFIG_TCP_DAP_PORT=4441`
  - `CONFIG_USE_PYOCD_SERVER=y`，`CONFIG_PYOCD_JSON_PORT=5555`
  - `CONFIG_USE_ELAPHURELINK=y`
  - `CONFIG_USE_USBIP_SERVER=n`
- CPU：160 MHz
- 蓝牙：关闭
- WiFi：AMPDU TX/RX、32 BA 窗口、25 静态 RX、64 动态 TX/RX
- LWIP：主机名 `esprobe`、MSS 1440、SND/WND 5744、18 个 socket
- mDNS：最多 10 个服务
- UART ISR 放 IRAM
- main task 栈 3584

> 注意：`sdkconfig.defaults` 里的 watchdog 两行是注释。当前 `sdkconfig` 中 Task WDT 已启用但未初始化（`CONFIG_ESP_TASK_WDT_INIT` 未设置），Interrupt WDT 关闭。

### 6.2 `main/Kconfig.projbuild`

传输开关：

| 配置 | 默认 | 说明 |
|------|------|------|
| `USE_WEBSOCKET_DAP` | 未使用 | 历史遗留，当前代码不引用 |
| `USE_USBIP_SERVER` | n | TCP 3240 上的 USBIP |
| `USE_TCP_DAP_SERVER` | y | CMSIS-DAP over TCP |
| `TCP_DAP_PORT` | 4441 | TCP DAP 端口 |
| `USE_ELAPHURELINK` | y | TCP 3240 上的 elaphureLink |
| `USE_PYOCD_SERVER` | y | pyOCD remote probe |
| `PYOCD_JSON_PORT` | 5555 | pyOCD 端口 |

WiFi 与 AP 回退：

| 配置 | 默认 |
|------|------|
| `WIFI_SSID_1` / `WIFI_PASS_1` | `OTA` / `12345678`（占位） |
| `WIFI_SSID_2` / `WIFI_PASS_2` | `DAP` / `12345678`（占位） |
| `USE_AP_FALLBACK` | y |
| `AP_FALLBACK_MAX_RETRIES` | 10（范围 3–100） |
| `AP_SSID_PREFIX` | `ESProbe` |
| `AP_PASSWORD` | 空（开放） |

### 6.3 头文件配置

| 头文件 | 宏 | 默认 | 说明 |
|--------|----|------|------|
| `main/dap_configuration.h` | `ESPROBE_FW_VERSION` | `1.0.0` | DAP_Info 返回的版本 |
| | `USE_WINUSB` | 1 | 1=WinUSB bulk，0=HID |
| | `USE_SPI_SIO` | 1 | MOSI 单线，无需 MISO |
| | `USE_USB_3_0` | 0 | 端点 512 / 1024 |
| | `DAP_PACKET_SIZE` | 512 | WinUSB 512，HID 255 |
| | `USE_FORCE_SYSRESETREQ_AFTER_FLASH` | 0 | 复位时强制写 SYSRESETREQ |
| `main/wifi_configuration.h` | `wifi_list[]` | Kconfig | 多 AP 轮询 |
| | `USE_STATIC_IP` | 注释掉 | 启用后使用硬编码地址 |
| | `USE_MDNS` | 1 | `dap.local` |
| | `USE_UART_BRIDGE` | 1 | TCP 1234 |
| | `UART_BRIDGE_PORT` | 1234 | 串口桥接端口 |
| | `UART_BRIDGE_BAUDRATE` | 115200 | 默认波特率 |
| | `USE_WEB_SERVER` | 1 | HTTP 80 |
| `components/DAP/config/DAP_config.h` | `PIN_SWCLK` | IO6 | FSPICLK |
| | `PIN_SWDIO` | IO7 | FSPID |
| | `PIN_nRESET` | IO2 | 开漏 |
| | `DAP_JTAG` | 0 | 仅 SWD |
| | `CPU_CLOCK` | 160 MHz | 时钟计算 |

> `USE_STATIC_IP` 的地址目前硬编码在 `wifi_handle.c`（`ESP_IP4TOADDR`），`DAP_IP_ADDRESS` 等宏没有接入。改地址请直接改 `wifi_handle.c`。

---

## 7. 运行时架构

### 7.1 任务

| 任务 | 优先级 | 栈 | 核心 | 职责 |
|------|--------|----|------|------|
| `tcp_server` | 14 | 8192 | 0 | TCP 3240，USBIP/elaphureLink 分发 |
| `DAP_Task` | 10 | 8192 | 0 | USBIP ringbuffer 消费者，执行 DAP 命令 |
| `tcp_dap` | 10 | 8192 | 0 | TCP 4441，CMSIS-DAP over TCP |
| `pyocd` | 10 | 8192 | 0 | TCP 5555，pyOCD JSON |
| `uart_server` | 2 | 2048 | 未指定 | UART1/TCP 1234 桥接 |
| `button` | 2 | 2048 | 未指定 | BOOT 键轮询 |
| `led_status` | 1 | 2048 | 未指定 | LED 闪烁 |
| `httpd` | IDF 默认 | 12288 | 未指定 | HTTP/WebSocket 服务 |
| `ws_uart` | 3 | 3072 | 未指定 | 每个 Web 终端客户端的推送任务 |
| `ota_confirm` | 5 | 3072 | 未指定 | OTA 启动确认 |
| `restart` | 5 | 2048 | 未指定 | Web 保存/OTA 后延迟重启 |

### 7.2 同步与仲裁

- `dap_session.c`：单会话仲裁，owner 为 usbip/elaphurelink/web/tcp/pyocd
- `DAP_handle.c`：ringbuffer + mutex，USBIP 走异步 ringbuffer；TCP/WS/pyOCD 走 `dap_execute_locked()`
- `dap_frame_guard.c`：在执行前检查 block 数量/读取长度，防止越界
- `access_control.c`：PIN + 4 个 IP 会话，原子操作
- `wifi_handle.c`：事件组等待 IP/AP ready，队列分发 UART netconn 事件

### 7.3 启动顺序（`app_main`）

1. `nvs_flash_init`
2. `access_control_init`（先加载 PIN，再启动任何监听）
3. `ota_rollback_init`（必要时启动 10 秒确认任务）
4. `dap_session_init`
5. `led_status_init`
6. `usb_descriptor_set_serial_from_mac`
7. `uart_bridge_init`
8. `wifi_init`（NVS 凭证优先，Kconfig 回退，AP 回退）
9. `DAP_Setup`、`dap_handle_init`、`timer_init`
10. `button_handle_init`
11. `mdns_setup`
12. `web_server_start`
13. 按 Kconfig 创建 `tcp_server`/`DAP_Task`、`tcp_dap`、`pyocd`、`uart_server`

---

## 8. 传输与协议

### 8.1 TCP 3240：USBIP + elaphureLink

`tcp_server.c` 读取前 4 字节判断协议：

- `0x8a656c70`（`EL_LINK_IDENTIFIER`）→ elaphureLink
- `(header & 0xFFFF) == 0x8005` → USBIP `OP_REQ_DEVLIST`
- `(header & 0xFFFF) == 0x8003` → USBIP `OP_REQ_IMPORT`
- 其他 → `Unknown protocol`

USBIP 编译关闭时，对应请求会被拒绝；elaphureLink 独立开关。

USBIP 数据流：

1. Stage1：主机请求设备列表/导入，固件回复描述符
2. Stage2：48 字节 URB 头循环
   - EP1 OUT → DAP 命令 → ringbuffer → `DAP_Task`
   - EP1 IN → `fast_reply()` 从响应 ringbuffer 取数据
   - EP0 → USB 控制请求（WinUSB/MSOS20）
3. UNLINK 时清理响应 ringbuffer，避免陈旧响应

详细描述符与 URB 结构见 `.agents/skills/esprobe-dap-firmware/references/usbip-protocol.md`。

### 8.2 TCP 4441：CMSIS-DAP over TCP

帧格式：

```text
请求：'D' 'A' 'P' 0x00 | len(u16le) | 0x01 | 0x00 | payload
响应：'D' 'A' 'P' 0x00 | len(u16le) | 0x02 | 0x00 | payload
```

- 最大请求载荷 1024 字节
- 响应缓冲 1280 字节
- payload 是原始 CMSIS-DAP v2 包
- 每个连接先经过 PIN/会话检查，再进入请求-响应循环

### 8.3 TCP 5555：pyOCD JSON

- 每行一个 JSON 对象，`\n` 结尾
- 请求 `{id, request, arguments}`，响应 `{id, status, result/error}`
- 实现 connect/disconnect、transfer/block、reset、SWJ clock/pins/sequence
- 使用 MEM-AP 访问目标内存
- 与 TCP/WS 一样通过 `dap_execute_locked()` 串行化

### 8.4 WebSocket

- `/ws/uart`：二进制 UART 数据；首个消息作为波特率命令
- `/ws/dap`：二进制 CMSIS-DAP 包；检查 Origin 与 PIN，单会话
- `/dap.js`：gzip 压缩的 dapjs bundle

### 8.5 UART 桥接

- TCP 1234 或 WebSocket `/ws/uart`
- 首个 2–7 位数字包设置波特率（<2 Mbps）
- Web 终端占用时，TCP 桥接暂停 RX 转发但保持连接
- UART1 引脚：IO4 TX、IO5 RX

---

## 9. Web 服务

`web_server.c` 注册的端点：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 配置门户 |
| POST | `/save` | 保存 WiFi，重启 |
| GET | `/status` | 状态 JSON |
| POST | `/ota` | 原始 `.bin`，OTA |
| POST | `/unlock` | PIN 解锁客户端 IP |
| POST | `/pin` | 设置/清除 PIN |
| GET | `/terminal` | Web 串口终端 |
| POST | `/dap/release` | 释放 Web/TCP/pyOCD 会话 |
| GET | `/dap` | Web DAP 控制台 |
| GET | `/dap.js` | dapjs bundle |
| WS | `/ws/dap` | CMSIS-DAP over WebSocket |
| WS | `/ws/uart` | UART over WebSocket |

写端点鉴权：设置 PIN 后要求 `X-ESProbe-PIN` 头。读页面和 `/status` 不鉴权。WebSocket 需要已解锁 IP。

`httpd` 配置：栈 12288、最多 5 个 socket、16 个 handler、LRU purge。

---

## 10. 安全模型

- 默认无鉴权
- PIN 存储在 NVS namespace `authcfg`
- PIN 最长 16 字符，最多 4 个 IP 会话，重启失效
- 门控范围：TCP 3240/1234/4441/5555、WebSocket、Web 写操作
- PIN 通过明文 HTTP 传输，仅作为受信局域网的门禁
- 长按 BOOT 只清 WiFi，不清 PIN
- 所有传输均无 TLS

---

## 11. 测试与验证

### 11.1 编译级

```powershell
pwsh -File fw/scripts/verify_build.ps1
```

### 11.2 主机协议单测

```bash
gcc -Wall -Wextra -Werror -I fw fw/test_host/test_protocol.c -o test_protocol && ./test_protocol
```

### 11.3 CI

GitHub Actions：

- `host-tests`：协议单测
- `firmware`：ESP-IDF v5.5.4 构建 + 产物上传

### 11.4 真机冒烟清单

- [ ] USB-C 上电，LED 状态符合预期
- [ ] AP 配网 / 保存 WiFi / 重启后能联网
- [ ] `GET /status` 端口和 `dap_owner` 正确
- [ ] Keil elaphureLink 能连接并读 IDCODE
- [ ] probe-rs 能连接并烧录
- [ ] pyOCD remote 能连接（指定 `--target`）
- [ ] TCP 1234 串口回环（短接 IO4/IO5）
- [ ] Web 终端能收发
- [ ] OTA 后版本/分区变化
- [ ] 设置 PIN 后未解锁客户端被拒绝，解锁后可用
- [ ] 长按 BOOT 清 WiFi，PIN 仍保留

---

## 12. 已知限制

- **SPI 加速未验证**：`spi_op.c` 在 ESP32-C3 上的时序尚未用逻辑分析仪验证；不稳定时把 SWD 时钟降到 10 MHz 以下，强制 GPIO bit-bang
- **JTAG 禁用**：仅 SWD，nTRST/TDI 保留
- **USBIP 默认关闭**：在部分 Windows 主机上不稳定；OpenOCD/IAR 需要时再编译开启
- **单 DAP 会话**：同一时间只能有一个调试客户端
- **Web DAP 固定 1 MHz GPIO 模式**：仅用于自检，不支持高速
- **pyOCD 服务器是子集**：没有 SWO/跟踪，目标支持依赖 pyOCD
- **PIN 是明文 HTTP**：不是加密安全
- **静态 IP 硬编码**：`wifi_configuration.h` 的宏未接入
- **OTA 首次迁移**：从单 App 分区表切到 `two_ota` 需要 USB 全量烧录，NVS 偏移变化可能导致 WiFi 凭证失效
- **sdkconfig 可能陈旧**：如果本地 `sdkconfig` 在 `two_ota` 默认值加入前生成，OTA 会报 “No OTA partition”；删除 `fw/sdkconfig` 重新构建
- **时间戳回绕**：`esp_timer_get_time()` 约 71 分钟回绕
- **Task WDT 未初始化**：当前不会自动复位卡死任务

---

## 13. 移植与扩展

### 13.1 换芯片

根 `CMakeLists.txt` 固定：

```cmake
set(IDF_TARGET "esp32c3")
```

要换目标，需要同时适配：

- `DAP_config.h`：引脚、`CPU_CLOCK`、JTAG/nRESET 宏
- `gpio_op.h` / `gpio_common.h`：GPIO HAL
- `spi_switch.c`：SPI2 IOMUX 初始化
- `wifi_handle.c`：LED 引脚
- `uart_bridge.c`：UART 端口/引脚
- `led_status.c`：`PIN_LED_STATUS`
- `button_handle.c`：BOOT 引脚

### 13.2 加新传输

1. 在 `dap_session.h` 增加 owner
2. 实现协议任务，使用 `access_control_is_allowed()` + `dap_session_acquire()`
3. 通过 `dap_execute_locked()` 执行 DAP 命令
4. 在 `main.c` 按 Kconfig 创建任务
5. 在 `web_server.c` 的 `/status` 增加端口字段
6. 更新 `mdns_setup()` 的 TXT 记录
7. 加主机端协议单测（如果能抽成纯逻辑）

### 13.3 ESP-IDF 升级

参考 `.agents/skills/esprobe-dap-firmware/references/idf-migration.md`。重点检查：

- GPIO `gpio_ll_*` API
- SPI2 IOMUX 寄存器字段
- `esp_http_server` WebSocket 配置项
- `esp_ota_ops` / 回滚 API
- mDNS 组件版本

---

## 14. 相关文档

- [使用手册](../docs/user-manual.md)
- [文档索引](../docs/README.md)
- [硬件说明](../hardware/README.md)
- [AI 编码指南](AGENTS.md)
- [项目技能](../.agents/skills/esprobe-dap-firmware/SKILL.md)
- [DAP 核心与 SPI 加速](../.agents/skills/esprobe-dap-firmware/references/dap-core.md)
- [USBIP 协议](../.agents/skills/esprobe-dap-firmware/references/usbip-protocol.md)
- [硬件引脚](../.agents/skills/esprobe-dap-firmware/references/hardware-pinout.md)
- [IDF 迁移](../.agents/skills/esprobe-dap-firmware/references/idf-migration.md)

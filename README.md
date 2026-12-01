# ESProbe

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

ESProbe 是一款基于 **ESP32-C3** 的无线 CMSIS-DAP 调试探针。它把 CMSIS-DAP 命令通过 WiFi 送到目标板，让 SWD 调试和 UART 串口都不再依赖 USB 线。

与早期版本只提供 USBIP 不同，当前固件同时提供多条主机接入路径：

| 路径 | 端口 | 适用工具 | 默认状态 |
|------|------|----------|----------|
| CMSIS-DAP over TCP | 4441 | probe-rs、支持该后端的 OpenOCD | 开启 |
| pyOCD remote probe JSON | 5555 | pyOCD | 开启 |
| elaphureLink | 3240 | Keil µVision | 开启 |
| USBIP | 3240 | OpenOCD、IAR、其他 USB 工具 | **关闭（需编译开启）** |
| WebSocket DAP | 80（`/dap`） | 浏览器自检 | 开启 |
| UART over TCP / WebSocket | 1234 / `/terminal` | 串口终端 | 开启 |

> 默认固件以 TCP 4441 + pyOCD 5555 + elaphureLink 3240 为主路径，USBIP 作为兼容选项保留。所有调试端口同一时间只允许一个客户端占用。

---

## 30 秒了解能力

- **无线 SWD 调试**：CMSIS-DAP v2.1.0，SWD 时钟可由主机请求，SPI 硬件加速最高 40 MHz（时序仍在验证）
- **多种主机接入**：TCP 4441、pyOCD 5555、elaphureLink 3240，USBIP 可选
- **无线串口**：UART1（GPIO4/5）经 TCP 1234 或浏览器终端透传
- **Web 配置门户**：WiFi 配网、状态、OTA、Web 串口终端、Web DAP 自检
- **OTA 升级与回滚**：双 OTA 槽 + 启动确认窗口，升级失败可回滚
- **AP 回退**：STA 连续失败后自动开热点，仍可打开配置页
- **PIN 访问控制**：可选 PIN，按客户端 IP 解锁调试端口
- **mDNS**：`dap.local`，并广播固件版本、协议和端口
- **无需 SWO 的 RTT**：通过标准 SWD 内存读写使用 Segger RTT
- **低成本硬件**：ESP32-C3-WROOM-02-N4，单面 PCB，立创 EDA 设计

当前固件版本：`1.0.0`。

---

## 5 分钟上手

### 1. 上电

用 USB-C 给 ESProbe 供电。蓝色状态灯先慢闪（启动），再快闪（连接 WiFi）：

- 已配置过 WiFi：连接成功后蓝灯常亮
- 连不上 WiFi：约 10 次重试后进入 AP 回退，蓝灯双闪

### 2. 首次配网

如果设备还没有可用的 WiFi：

1. 电脑或手机连接热点 `ESProbe-XXXX`（默认开放，XXXX 是 MAC 末两字节）
2. 浏览器打开 `http://192.168.4.1`
3. 填写 2.4 GHz WiFi 的 SSID 和密码，点击 **Save & Reboot**
4. 设备重启后重新连回你的路由器，蓝灯常亮

> ESP32-C3 只支持 2.4 GHz WiFi，不支持 5 GHz。

### 3. 打开 Web 门户

在同一局域网访问：

```text
http://dap.local
```

mDNS 不可用时，在路由器里查设备 IP，或让设备进入 AP 模式后访问 `http://192.168.4.1`。门户里的 `/status` 会列出当前 IP、RSSI、固件版本、运行分区和所有可用端口。

### 4. 选择一条调试路径

| 你使用的工具 | 推荐路径 | 下一步 |
|--------------|----------|--------|
| Keil µVision | elaphureLink，TCP 3240 | [使用手册：Keil](docs/user-manual.md#4-keil-µvisionelaphurelink) |
| probe-rs | CMSIS-DAP over TCP，4441 | [使用手册：probe-rs](docs/user-manual.md#5-probe-rstcp-4441) |
| pyOCD | remote probe JSON，5555 | [使用手册：pyOCD](docs/user-manual.md#6-pyocd5555--适配器) |
| OpenOCD / IAR | USBIP，3240（需编译开启） | [使用手册：OpenOCD / IAR](docs/user-manual.md#7-openocd--iar--usbip) |
| 只想快速确认目标是否在线 | 浏览器打开 `http://dap.local/dap` | [使用手册：Web DAP](docs/user-manual.md#94-web-dap-控制台) |
| 串口调试 | TCP 1234 或 `http://dap.local/terminal` | [使用手册：无线串口](docs/user-manual.md#8-无线串口uart1) |

如果设备设置了 PIN，先用浏览器在门户里 **Unlock debug ports**；解锁按客户端 IP 生效，重启后失效。

### 5. 开始调试

按上表准备主机软件即可。完整步骤、命令示例和排障见 **[ESProbe 使用手册](docs/user-manual.md)**。

---

## 文档地图（由浅入深）

| 层级 | 你会得到什么 | 建议阅读 |
|------|--------------|----------|
| 0 认识 | 项目能做什么、有哪些路径 | 本 README |
| 1 上手 | 配网、门户、第一条调试/串口链路 | [使用手册 1–3 章](docs/user-manual.md#1-认识-esprobe) |
| 2 日常 | Keil / probe-rs / pyOCD / OpenOCD / 串口 / OTA / PIN | [使用手册 4–11 章](docs/user-manual.md#4-keil-µvisionelaphurelink) |
| 3 进阶 | 协议细节、端口与 API、故障定位 | [使用手册 12–13 章](docs/user-manual.md#12-故障排查) |
| 4 开发 | 构建、架构、测试、移植 | [固件开发文档](fw/README.md) |

更细的阅读路径（按角色/工具分流）见 **[docs/README.md](docs/README.md)**。

---

## 硬件一览

- **主控**：ESP32-C3-WROOM-02-N4，160 MHz RISC-V，4 MB Flash，2.4 GHz WiFi
- **调试接口**：CN1，1x8P 2 mm 卧贴连接器（共 10 个触点，含 2 个 GND）
- **状态指示**：蓝色 LED（GPIO0，低电平点亮）
- **按键**：BOOT（GPIO9），短按脉冲目标 nRESET，长按 3 秒清除 WiFi 配置
- **供电**：USB-C 5V（同时提供原生 USB-Serial/JTAG 烧录/日志）；板载 3.3V 降压；CN1 可向目标输出 3.3V（经 500 mA 自恢复保险丝）
- **充电**：TP4054 锂电池充电管理 + 红色充电指示灯

### CN1 引脚

| Pin | 信号 | GPIO | 说明 |
|-----|------|------|------|
| 1 | VCC | — | 3.3V 输出给目标（经保险丝） |
| 2 | GND | — | 地 |
| 3 | UART1 TX | IO4 | TCP 桥接发送 |
| 4 | UART1 RX | IO5 | TCP 桥接接收 |
| 5 | SWCLK | IO6 | SPI CLK（IOMUX） |
| 6 | SWDIO | IO7 | SPI MOSI / SIO |
| 7 | nRESET | IO2 | 目标复位，开漏输出 |
| 8 | nTRST/TDI | IO10 | JTAG 禁用，保留 |
| 9 | GND | — | 地 |
| 10 | GND | — | 地 |

硬件设计、器件、电源和外壳细节见 **[hardware/README.md](hardware/README.md)**。

---

## 仓库结构

```text
ESProbe/
├── fw/                    # 主固件（ESP-IDF 5.5.x 项目）
│   ├── main/              # 应用层：传输、Web、WiFi、访问控制、OTA
│   ├── components/        # DAP 核心、USBIP、elaphureLink
│   ├── scripts/           # 构建验证与串口测试脚本
│   ├── test_host/         # 主机端协议单测（无需硬件）
│   └── build/             # 本地构建输出（不入库）
├── hardware/              # 立创 EDA 工程、网表、3D 外壳
├── docs/                  # 使用手册、文档索引、技术文章与配图
├── tools/                 # 主机侧辅助脚本（pyOCD 适配器）
├── .github/workflows/     # CI：固件构建 + 协议单测
├── .agents/skills/        # AI 编码助手使用的项目技能
└── docs/                  # 使用手册、文档索引、技术文章与配图
```

---

## 从源码构建

要求 ESP-IDF **v5.5.4**，目标芯片 ESP32-C3。

```bash
cd fw
idf.py build
idf.py -p COMxx flash monitor
```

项目自带的构建验证脚本（自动加载 IDF 环境并校验产物）：

```powershell
pwsh -File fw/scripts/verify_build.ps1
```

主机端协议单测（无需硬件）：

```bash
gcc -Wall -Wextra -Werror -I fw fw/test_host/test_protocol.c -o test_protocol && ./test_protocol
```

完整的环境、分区表、协议和测试说明见 **[fw/README.md](fw/README.md)**。

---

## 安全提示

- 默认没有鉴权：同一局域网内的任何人都能连接调试端口或打开 Web 门户
- 建议在 Web 门户设置 PIN；设置后调试端口和 Web 写操作都需要 PIN
- PIN 通过明文 HTTP 传输，只适合受信任的局域网，不能替代 TLS
- USBIP、elaphureLink、UART 和 DAP 数据都没有加密
- WiFi 凭证保存在 NVS；长按 BOOT 只清除 WiFi 凭证，不会清除 PIN

---

## License

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE)。

固件中的 CMSIS-DAP 代码版权归 ARM Limited 所有，采用 Apache-2.0 许可证。

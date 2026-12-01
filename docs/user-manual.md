# ESProbe 使用手册

适用固件：**1.0.0**（ESP-IDF 5.5.4，ESP32-C3）

文档更新：**2026-12-01**。如与代码不一致，以工作区代码和配置为准。

本手册按“认识硬件 → 联网 → 选调试方式 → 日常功能 → 排障与参考”的顺序编写。第一次使用建议从第 1 章顺序阅读；已经能联网的读者可以直接跳到第 3 章选择工具。

```text
第 1 章  认识 ESProbe          ← 第一次使用从这里开始
第 2 章  首次上电与联网
第 3 章  选择调试方式
第 4–7 章 Keil / probe-rs / pyOCD / OpenOCD
第 8 章  无线串口
第 9 章  Web 门户与 HTTP API
第 10 章 安全：PIN 访问控制
第 11 章 固件升级（OTA / USB）
第 12 章 故障排查
第 13 章 参考
```

---

## 1. 认识 ESProbe

### 1.1 它是什么

ESProbe 是一个无线 CMSIS-DAP 调试探针：

```text
PC 调试工具（Keil / probe-rs / pyOCD / OpenOCD / 浏览器）
        │  WiFi + TCP
        ▼
ESProbe（ESP32-C3）
        │  SWD：SWCLK / SWDIO / nRESET
        ▼
目标 MCU
```

它不负责目标芯片的 Flash 算法、断点管理或 GDB 协议，这些仍由 OpenOCD、pyOCD、Keil 等主机工具完成。ESProbe 负责把 CMSIS-DAP 命令变成 SWD 电信号。

能力边界：

- 支持 **SWD**，JTAG 已禁用（`DAP_JTAG=0`）
- 没有 SWO 引脚，但支持通过 SWD 内存读写使用 Segger RTT
- 支持 UART1 无线串口，不桥接 UART0
- 同一时间只允许一个调试客户端占用 DAP

### 1.2 接口与引脚

**CN1 调试连接器**（1x8P，2 mm 间距，含 2 个 GND 触点，共 10 个）：

| Pin | 信号 | GPIO | 说明 |
|-----|------|------|------|
| 1 | VCC | — | 3.3V 输出给目标（经 500 mA 自恢复保险丝） |
| 2 | GND | — | 地 |
| 3 | UART1 TX | IO4 | 串口桥接发送（3.3V TTL） |
| 4 | UART1 RX | IO5 | 串口桥接接收（3.3V TTL） |
| 5 | SWCLK | IO6 | SWD 时钟，SPI2 IOMUX |
| 6 | SWDIO | IO7 | SWD 数据，SPI2 MOSI / SIO |
| 7 | nRESET | IO2 | 目标复位，开漏输出 |
| 8 | nTRST/TDI | IO10 | JTAG 禁用，保留 |
| 9 | GND | — | 地 |
| 10 | GND | — | 地 |

**USB-C**：供电 + ESP32-C3 原生 USB-Serial/JTAG（CDC），用于烧录和日志，不是调试数据通道。UART0 引到板上 TXD0/RXD0 测试点（TP3/TP4）。

**接线注意**：

- 目标板与 ESProbe 必须共地
- UART1 是 3.3V 逻辑，不要直接接 5V 串口
- nRESET 是开漏输出，目标板自带上拉即可
- 不建议用 CN1 的 3.3V 给大电流目标供电；它经过保险丝，适合小电流或作为参考电平

### 1.3 LED 状态

蓝色 LED 在 GPIO0，低电平点亮：

| 状态 | 闪烁方式 | 含义 |
|------|----------|------|
| 启动 | 慢闪：500 ms 亮 / 500 ms 灭 | 固件正在初始化 |
| 连接 WiFi | 快闪：100 ms 亮 / 100 ms 灭 | 正在连接或重连 |
| 已连接 | 常亮 | STA 已拿到 IP |
| AP 回退 | 双闪：100/100/100/700 ms | 已切换为热点模式 |
| 错误/长按提示 | 极快闪：50 ms 亮 / 50 ms 灭 | 长按 2 秒时的提示，或异常状态 |

红色 LED 是充电指示，由 TP4054 控制：充电时亮，充满后熄灭。

### 1.4 BOOT 键

BOOT 键接 GPIO9，低电平按下：

| 操作 | 行为 |
|------|------|
| 短按（大于 50 ms，小于 3 s） | 向目标输出约 50 ms 的 nRESET 脉冲 |
| 长按 3 秒 | 清除 NVS 中保存的 WiFi 凭证并重启 |
| 上电时按住 | 进入 ESP32-C3 串口下载模式（ROM 行为） |

注意：长按只清除 WiFi 凭证，**不会清除 PIN**。如果忘记 PIN，需要擦除 NVS 或整片 Flash，见 11.4。

### 1.5 首次使用检查清单

- [ ] 目标板已共地，SWCLK/SWDIO 没有接反
- [ ] 目标板供电正常（ESProbe 不会给目标提供大电流）
- [ ] 使用 2.4 GHz WiFi
- [ ] 电脑与 ESProbe 在同一网段
- [ ] 没有其他调试器占用同一个 DAP（见 3.2）

---

## 2. 首次上电与联网

### 2.1 上电

用 USB-C 供电。蓝灯先慢闪，再快闪：

- 如果 NVS 或 Kconfig 中的 WiFi 可用，几秒后蓝灯常亮
- 如果连续失败约 10 次，设备进入 AP 回退，蓝灯双闪

### 2.2 方式 A：AP 配网（推荐首次使用）

1. 电脑或手机搜索 WiFi，连接 `ESProbe-XXXX`
   - `XXXX` 是 MAC 末两字节的十六进制，例如 `ESProbe-A1B2`
   - 默认没有密码；如果编译时设置了 `CONFIG_AP_PASSWORD`，使用该密码
2. 浏览器打开 `http://192.168.4.1`
3. 在 **WiFi** 卡片填写路由器的 SSID 和密码
4. 点击 **Save & Reboot**
5. 设备重启后连接路由器，蓝灯常亮

AP 模式下 Web 门户、OTA、串口和调试端口都可用，适合现场没有路由器时直接调试。

### 2.3 方式 B：使用预配置 WiFi

固件可以在编译时写入两组默认 WiFi：

```text
idf.py menuconfig
  → wireless dap config
    → WiFi Configuration
      → WiFi SSID 1 / Password 1
      → WiFi SSID 2 / Password 2
```

默认值是占位网络 `OTA` / `DAP`，密码都是 `12345678`。**量产或共享固件前务必改掉。**

运行时优先级：

1. NVS 中通过 Web 门户保存的 WiFi
2. Kconfig 的 `WIFI_SSID_1`
3. Kconfig 的 `WIFI_SSID_2`

断连后固件会在多个 SSID 之间轮询；连续失败达到阈值后进入 AP 回退。

### 2.4 打开 Web 门户

在同一局域网访问：

```text
http://dap.local
```

mDNS 不可用时：

- 在路由器 DHCP 列表里查 ESP32-C3 的 IP
- 或让设备进入 AP 模式，访问 `http://192.168.4.1`

门户首页包含：

- WiFi 配置
- 实时状态 JSON
- 安全/PIN 设置
- Web 串口终端入口
- Web DAP 自检入口
- OTA 上传

### 2.5 状态接口

`GET /status` 返回：

```json
{
  "fw_version": "1.0.0",
  "mode": "sta",
  "ip": "192.168.1.50",
  "rssi": -52,
  "uptime_s": 3600,
  "partition": "factory",
  "usbip_port": 0,
  "elaphurelink_port": 3240,
  "dap_tcp_port": 4441,
  "pyocd_port": 5555,
  "uart_port": 1234,
  "auth": false,
  "dap_owner": "none"
}
```

字段说明：

| 字段 | 含义 |
|------|------|
| `mode` | `sta` 正常联网，`ap` 热点回退 |
| `rssi` | WiFi 信号强度，AP 模式下为 0 |
| `partition` | 当前运行的固件分区（factory / ota_0 / ota_1） |
| `*_port` | 对应传输端口，`0` 表示该传输未编译进固件 |
| `auth` | 是否设置了 PIN |
| `dap_owner` | 当前占用 DAP 的客户端：none/usbip/elaphurelink/web/tcp/pyocd |

### 2.6 固定 IP（开发者选项）

默认使用 DHCP。固件保留了静态 IP 代码，但目前**地址硬编码在 `fw/main/wifi_handle.c`**，`wifi_configuration.h` 里的宏并未接入：

```c
// 需要时取消 wifi_configuration.h 中的注释
#define USE_STATIC_IP 1
```

启用后地址为 `192.168.137.123/24`，网关 `192.168.137.1`。如果要改地址，直接改 `wifi_handle.c` 中的 `ESP_IP4TOADDR`。

一般使用建议保持 DHCP，并在路由器上做地址保留。

### 2.7 换网络与恢复出厂

- **换 WiFi**：Web 门户填写新 SSID/密码，保存后自动重启
- **忘记 WiFi**：长按 BOOT 3 秒，清除 NVS 凭证并重启；之后会使用 Kconfig 默认值或进入 AP 模式
- **AP 回退不是永久的**：设备进入 AP 模式后会保持到重启；修好路由器或保存新凭证后重启即可回到 STA

---

## 3. 选择调试方式

### 3.1 一张表选路径

| 工具/场景 | 推荐路径 | 端口 | 主机侧准备 |
|-----------|----------|------|------------|
| Keil µVision | elaphureLink | 3240 | elaphureLink.Wpf + AGDI 驱动 |
| probe-rs | CMSIS-DAP over TCP | 4441 | probe-rs 0.32+ |
| pyOCD | remote probe JSON | 5555 | pyOCD（支持 remote probe） |
| pyOCD（旧版本/需要自动解锁） | 适配器脚本 + TCP 4441 | 4441 | `tools/pyocd_esprobe.py` |
| OpenOCD | USBIP | 3240 | usbip-win2 + 编译开启 USBIP |
| IAR | USBIP | 3240 | usbip-win2 + 编译开启 USBIP |
| 浏览器自检 | WebSocket DAP | 80 / `dap.js` | 浏览器 |
| 串口 | UART over TCP | 1234 | nc / PuTTY / 串口助手 |
| 串口（浏览器） | WebSocket UART | 80 `/terminal` | 浏览器 |

默认固件：

- `USE_TCP_DAP_SERVER=y`，端口 4441
- `USE_PYOCD_SERVER=y`，端口 5555
- `USE_ELAPHURELINK=y`，端口 3240
- `USE_USBIP_SERVER=n`，端口 3240（关闭）
- `USE_WEB_SERVER=y`，端口 80
- `USE_UART_BRIDGE=y`，端口 1234

### 3.2 单会话规则

USBIP、elaphureLink、WebSocket DAP、TCP DAP 和 pyOCD 共用同一个 DAP 和同一组 SWD 引脚，同一时间只能有一个占用者：

- 第二个客户端会被拒绝，日志里显示 `DAP busy (<owner>)`
- `/status` 的 `dap_owner` 可以看到当前占用者
- Web 门户的 **Release web DAP** 可以强制释放 WebSocket DAP、TCP DAP 和 pyOCD；USBIP/elaphureLink 需要断开对应主机工具
- 切换工具前，先关闭上一个调试会话

### 3.3 PIN 对调试端口的影响

设置 PIN 后：

- TCP 3240、1234、4441、5555 只接受已解锁的客户端 IP
- WebSocket `/ws/dap`、`/ws/uart` 也只接受已解锁 IP
- Web 写操作（保存 WiFi、OTA、改 PIN、释放 DAP）需要 `X-ESProbe-PIN` 请求头
- `GET /`、`/status` 以及页面本身保持开放

解锁方法见第 10 章。

---

## 4. Keil µVision（elaphureLink）

elaphureLink 是 Keil 的 AGDI 调试插件，不模拟 USB 设备，直接通过 TCP 3240 发送 CMSIS-DAP 命令。相比 USBIP + WinUSB，它少了 USB 枚举和驱动层，连接更快、失败模式更简单。

### 4.1 准备

- Keil MDK（建议 5.29 及以上；旧版对 CMSIS-DAP v2 的识别有问题）
- [elaphureLink.Wpf](https://github.com/windowsair/elaphureLink/releases)
- .NET Framework 4.7.2（Windows 10/11 通常已自带）
- ESProbe 与电脑在同一网段

### 4.2 步骤

1. 解压并运行 `elaphureLink.Wpf.exe`
2. 点击 **Install Driver**，注册 Keil 的 AGDI 插件（只需一次）
3. 在地址栏输入：

   ```text
   dap.local:3240
   ```

   或直接用 IP：

   ```text
   192.168.1.50:3240
   ```

4. 点击 **Connect**
5. 打开 Keil 工程 → **Options for Target** → **Debug**
6. 在调试器下拉框选择 **elaphureLink**
7. 打开 **Settings**，确认能识别目标，然后下载/调试

### 4.3 如果设置了 PIN

elaphureLink 本身不发送 PIN。先在**同一台电脑**上用浏览器打开 `http://dap.local`，输入 PIN 并点击 **Unlock debug ports**。解锁按客户端 IP 生效，之后 elaphureLink 的 TCP 3240 连接会被放行。

### 4.4 常见问题

| 现象 | 检查 |
|------|------|
| elaphureLink 连不上 | IP/端口是否正确、是否同一网段、Windows 防火墙是否放行 |
| 连上但 Keil 调试失败 | 目标供电、SWD 接线、目标芯片配置 |
| 提示 DAP busy | 关闭 USBIP、pyOCD、Web DAP 等其他会话 |
| 连接很慢或频繁断开 | WiFi 信号弱、AP 隔离、信道拥塞 |

---

## 5. probe-rs（TCP 4441）

固件在 4441 端口提供 CMSIS-DAP over TCP。帧格式是 `DAP\0` + 长度 + 类型，载荷是原始 CMSIS-DAP 包，兼容 probe-rs 0.32+ 的 TCP probe 选择方式。

### 5.1 准备

- probe-rs 0.32 或更新版本
- 目标芯片的 probe-rs 支持（`probe-rs list --targets` 或项目配置）
- 同一网段，PIN 已解锁（如果设置了 PIN）

### 5.2 命令

把 `<IP>` 和 `<CHIP>` 换成实际值：

```bash
# 查看本地探针（远程 TCP 探针不一定出现在列表里）
probe-rs list

# 烧录并运行
probe-rs run --chip <CHIP> --probe 0000:0001:<IP>:4441 firmware.elf

# 附加到正在运行的目标
probe-rs attach --chip <CHIP> --probe 0000:0001:<IP>:4441
```

`0000:0001` 是固件 TCP 探针选择器使用的占位 VID:PID，真正决定连接对象的是后面的 `<IP>:4441`。

### 5.3 SWD 时钟

- probe-rs 会按自己的策略设置 SWD 时钟
- 时钟达到 10 MHz 以上时，固件自动切换到 SPI 硬件加速（最高 40 MHz）
- SPI 加速尚未用逻辑分析仪验证；如果出现不稳定，先把时钟限制在 1–5 MHz 做对比

### 5.4 常见问题

| 现象 | 检查 |
|------|------|
| 连接超时 | 4441 是否在 `/status` 中非 0、防火墙、IP |
| 提示 busy | 关闭其他调试会话，或重启设备 |
| 能连但读写失败 | SWD 接线、目标供电、时钟过高 |
| 烧录后校验失败 | 降低 SWD 时钟，检查目标 Flash 算法 |

---

## 6. pyOCD（5555 / 适配器）

固件在 5555 端口实现了 pyOCD 的 remote probe JSON 协议：一行一个 JSON 请求，一行一个 JSON 响应。pyOCD 可以把它当成远程探针使用。

### 6.1 原生 remote probe

pyOCD 支持 `--uid=remote:<host>:<port>`：

```bash
# 交互式命令台
pyocd commander --uid=remote:<IP>:5555 --target <TARGET>

# 烧录
pyocd flash --uid=remote:<IP>:5555 --target <TARGET> firmware.hex

# GDB server
pyocd gdbserver --uid=remote:<IP>:5555 --target <TARGET>
```

注意：

- 远程探针**不会**出现在 `pyocd list --probes` 里
- 远程模式必须显式指定 `--target`，不能依赖自动识别
- 如果设置了 PIN，先解锁该电脑 IP

### 6.2 适配器脚本（4441 → 本地 5555）

如果 pyOCD 版本不支持 remote probe，或希望脚本自动完成 PIN 解锁，可以使用：

```bash
uv run --with pyocd==0.44.0 tools/pyocd_esprobe.py \
  --host <IP> \
  --pin <PIN>
```

脚本会连接 ESProbe 的 4441，使用 `DAP\0` 帧协议，并在本机 5555 提供标准 pyOCD remote probe 服务。然后再运行：

```bash
pyocd commander --uid=remote:localhost:5555 --target <TARGET>
```

参数：

| 参数 | 默认 | 说明 |
|------|------|------|
| `--host` | 必填 | ESProbe 的 IP 或主机名 |
| `--port` | 4441 | ESProbe 的 DAP TCP 端口 |
| `--listen-port` | 5555 | 本机 pyOCD probe server 端口 |
| `--web-port` | 80 | Web 门户端口，用于 PIN 解锁 |
| `--pin` | 无 | 可选，自动 POST `/unlock` |

### 6.3 支持的操作

固件侧的 pyOCD 服务器实现了：

- connect / disconnect
- transfer / transfer block
- reset target
- SWJ clock / pins / sequence
- 通过 MEM-AP 访问目标内存

不包含 SWO、跟踪和 pyOCD 的全部高级功能。目标芯片差异仍由 pyOCD 的 target 支持决定。

---

## 7. OpenOCD / IAR / USBIP

USBIP 让主机把 ESProbe 当成一个虚拟 USB CMSIS-DAP v2 设备。它适合只认 USB 的工具（OpenOCD、IAR 等），但需要主机安装 USBIP 客户端驱动。

> **默认固件关闭 USBIP。** 需要先在 menuconfig 中打开并重新编译：
>
> ```text
> idf.py menuconfig
>   → wireless dap config
>     → [*] Enable USBIP server on TCP 3240
> ```
>
> 或直接在 `sdkconfig.defaults` 中设置 `CONFIG_USE_USBIP_SERVER=y`。elaphureLink 与 USBIP 可以同时存在，共用一个 3240 监听器。

### 7.1 Windows：usbip-win2

1. 安装 [usbip-win2](https://github.com/vadimgrn/usbip-win2)（或 usbip-win）
2. 以**管理员** PowerShell 执行：

   ```powershell
   usbip list -r <IP>
   usbip attach -r <IP> -b 1-1
   ```

3. 等待 10–30 秒，让 Windows 完成驱动枚举
4. 设备管理器中出现 `LPC-Link-II CMSIS-DAP`（WinUSB），Keil/pyOCD/OpenOCD 即可识别

卸载：

```powershell
usbip detach -p <PORT>
```

`<PORT>` 是 `usbip list` 或 attach 输出中的端口号。

### 7.2 Linux

```bash
sudo modprobe vhci-hcd
usbip list -r <IP>
sudo usbip attach -r <IP> -b 1-1
```

### 7.3 OpenOCD

设备挂载成功后，按普通 CMSIS-DAP 使用：

```tcl
source [find interface/cmsis-dap.cfg]
transport select swd
source [find target/<target>.cfg]
```

部分 OpenOCD 构建支持 CMSIS-DAP over TCP（例如 configure 时启用 `--enable-cmsis-dap-tcp`），可以跳过 USBIP 直连 4441；具体命令随 OpenOCD 版本变化，本文不展开。对大多数用户，probe-rs 或 USBIP 路径更直接。

### 7.4 IAR

在 **Options → Debugger → Driver** 选择 **CMSIS-DAP**，再选择目标芯片。IAR 通过 USBIP 挂载后的 WinUSB 设备访问 ESProbe。

### 7.5 RTT（无需 SWO）

Segger RTT 通过标准 SWD 内存读写工作，不需要 SWO 引脚：

1. 目标固件集成 Segger RTT
2. PC 端通过 OpenOCD 连接 ESProbe（USBIP 路径）
3. 在 OpenOCD 中使用 RTT 命令：

   ```tcl
   rtt setup 0x20000000 0x1000 "SEGGER RTT"
   rtt start
   rtt read 0 1024
   ```

### 7.6 USBIP 已知问题

- 首次 attach 需要安装/枚举驱动，通常等待 10–30 秒
- Keil 5.28 及更早版本无法识别 CMSIS-DAP v2；Keil 用户建议直接用 elaphureLink
- USBIP 在部分 Windows 主机上不够稳定；本项目默认关闭它，就是为了避免把不稳定路径当成主路径
- 每次 attach 都是一次全新的 USB 枚举；不要在调试过程中反复 attach/detach

---

## 8. 无线串口（UART1）

### 8.1 接线

| ESProbe CN1 | 目标板 |
|-------------|--------|
| Pin 3（UART1 TX / IO4） | 目标 RX |
| Pin 4（UART1 RX / IO5） | 目标 TX |
| Pin 2/9/10（GND） | GND |

UART1 是 3.3V TTL，默认波特率 115200。

### 8.2 TCP 1234

使用任意 TCP 客户端：

```bash
nc <IP> 1234
```

连接后**第一段数据**如果是 2–7 位纯数字，会被当作波特率命令，例如发送：

```text
115200
```

之后的数据原样透传。如果第一段不是合法波特率，则按当前波特率直接发送。

支持范围：大于 0 且小于 2,000,000。常用值：9600、57600、115200、230400、460800、921600。

### 8.3 Web 串口终端

浏览器打开：

```text
http://dap.local/terminal
```

1. 选择波特率
2. 点击 **Connect**
3. 输入内容，回车发送（自动追加 CRLF）

规则：

- 第一个 WebSocket 消息会被当作波特率命令
- 同一时间只允许一个 Web 终端
- Web 终端占用 UART 接收时，TCP 1234 桥接不会断开，但会暂停向 TCP 转发 RX 数据
- 设置 PIN 后，WebSocket 连接需要先解锁该电脑 IP

### 8.4 注意

- UART0 是板上 TXD0/RXD0 测试点（TP3/TP4）的日志/烧录串口，115200；它不是 UART1 桥接
- USB-C 走 ESP32-C3 原生 USB-Serial/JTAG（CDC），不需要设置波特率
- 不要把目标的 5V 串口直接接到 IO4/IO5
- 如果收到乱码，先确认波特率、TX/RX 是否交叉、是否共地

### 8.5 测试脚本

```bash
python fw/scripts/test_uart_bridge.py --host <IP> --loopback
python fw/scripts/test_uart_bridge.py --host <IP> --baud 921600 --throughput 10
```

`--loopback` 需要短接 ESProbe 的 IO4 和 IO5。

---

## 9. Web 门户与 HTTP API

### 9.1 页面

| 页面 | 地址 | 用途 |
|------|------|------|
| 配置门户 | `/` | WiFi、状态、PIN、OTA、入口链接 |
| 串口终端 | `/terminal` | WebSocket UART |
| Web DAP 控制台 | `/dap` | 浏览器内做 SWD 自检 |

Web DAP 控制台固定 1 MHz GPIO 模式，只用于快速确认目标是否可连，不适合正式调试。

### 9.2 HTTP API

| 方法 | 路径 | 鉴权 | 说明 |
|------|------|------|------|
| GET | `/` | 无 | 配置门户 HTML |
| GET | `/status` | 无 | 状态 JSON |
| POST | `/save` | PIN 头 | 保存 WiFi（`ssid`、`pass`），重启 |
| POST | `/ota` | PIN 头 | 请求体为原始 `.bin`，写入 OTA 槽并重启 |
| POST | `/unlock` | PIN 在表单 | 校验 PIN，解锁客户端 IP |
| POST | `/pin` | PIN 头 | 设置/清除 PIN（`old`、`new`） |
| GET | `/terminal` | 无 | 串口终端 HTML |
| GET | `/dap` | 无 | Web DAP 控制台 HTML |
| GET | `/dap.js` | 无 | dapjs 浏览器 bundle |
| WS | `/ws/uart` | 解锁 IP | 二进制 UART 数据 |
| WS | `/ws/dap` | 解锁 IP + Origin | 二进制 CMSIS-DAP 数据 |
| POST | `/dap/release` | PIN 头 | 强制释放 Web/TCP/pyOCD 会话 |

“PIN 头”指 `X-ESProbe-PIN: <PIN>`。设置 PIN 后，缺少或错误该头会返回 401。使用自定义头而不是表单字段，是为了避免跨站表单伪造。

### 9.3 curl 示例

```bash
# 状态
curl http://dap.local/status

# 解锁当前电脑 IP
curl -X POST --data "pin=1234" http://dap.local/unlock

# 保存 WiFi（设置 PIN 后需要请求头）
curl -X POST \
  -H "X-ESProbe-PIN: 1234" \
  --data "ssid=MyWiFi&pass=MyPassword" \
  http://dap.local/save

# 上传固件
curl -X POST \
  -H "X-ESProbe-PIN: 1234" \
  --data-binary @fw/build/esprobe_dap.bin \
  http://dap.local/ota

# 修改 PIN（old 为空表示当前没有 PIN）
curl -X POST \
  -H "X-ESProbe-PIN: 1234" \
  --data "old=1234&new=5678" \
  http://dap.local/pin

# 释放卡住的 Web/TCP/pyOCD 会话
curl -X POST -H "X-ESProbe-PIN: 1234" http://dap.local/dap/release
```

### 9.4 Web DAP 控制台

浏览器打开：

```text
http://dap.local/dap
```

控制台通过 `/ws/dap` 发送原始 CMSIS-DAP 包，支持：

- Connect / Disconnect
- 读 DP IDCODE
- Halt / Resume / Reset
- 按地址读写目标内存

限制：

- SWD 时钟固定 1 MHz，GPIO 模式，不启用 SPI 加速
- 只适合快速确认目标是否在线，不适合正式调试或大批量烧录
- 同一时间只能有一个 DAP 占用者；如果被其他工具占用，页面会提示 `probe owner`
- 设置 PIN 后，需要先在同一页面解锁，或先在门户解锁该电脑 IP

### 9.5 mDNS

设备主机名：`dap.local`

广播的服务：

```text
_dap._tcp   端口随主传输变化（默认 4441）
  TXT: fw=1.0.0
       device=ESProbe
       proto=cmsis-dap-tcp
       uart_port=1234
       tcp_dap_port=4441
       elaphurelink_port=3240
       pyocd_port=5555
       （USBIP 编译开启时还会有 usbip_port=3240）

_http._tcp  端口 80
```

Windows 需要 Bonjour 或支持 mDNS 的工具才能解析 `dap.local`；解析失败时直接用 IP。

### 9.6 会话释放

`POST /dap/release` 会关闭：

- WebSocket DAP
- TCP DAP（4441）
- pyOCD（5555）

不会关闭 USBIP/elaphureLink。要释放这两者，断开主机工具或重启设备。

---

## 10. 安全：PIN 访问控制

### 10.1 设置与清除

Web 门户 **Security** 卡片：

- 输入当前 PIN（首次为空）
- 输入新 PIN（留空表示关闭 PIN）
- 点击 **Save PIN**

API：

```bash
# 设置
curl -X POST --data "old=&new=1234" http://dap.local/pin

# 修改
curl -X POST -H "X-ESProbe-PIN: 1234" --data "old=1234&new=5678" http://dap.local/pin

# 清除
curl -X POST -H "X-ESProbe-PIN: 1234" --data "old=1234&new=" http://dap.local/pin
```

PIN 最长 16 个字符（门户输入框限制 15 个）。

### 10.2 生效范围

设置 PIN 后：

- TCP 3240 / 1234 / 4441 / 5555 只接受已解锁的客户端 IP
- WebSocket `/ws/dap`、`/ws/uart` 只接受已解锁 IP
- Web 写操作需要 `X-ESProbe-PIN` 头
- `GET /`、`/status` 和页面本身保持开放

解锁：

```bash
curl -X POST --data "pin=1234" http://dap.local/unlock
```

或门户里的 **Unlock debug ports**。

### 10.3 限制

- 最多同时解锁 **4 个客户端 IP**
- 解锁状态只保存在内存，**重启后失效**
- PIN 通过明文 HTTP 传输，不是加密安全，只适合受信任局域网
- 没有登录会话、没有速率限制；PIN 只是防误触和轻量门禁
- 长按 BOOT 不会清除 PIN

### 10.4 忘记 PIN

需要擦除 NVS 或整片 Flash：

```bash
# 整片擦除（会同时清除 WiFi 凭证）
idf.py -p COMxx erase-flash
idf.py -p COMxx flash
```

也可以只擦除 NVS 分区（偏移 0x9000，大小 0x4000）：

```bash
esptool.py --chip esp32c3 -p COMxx erase_region 0x9000 0x4000
```

擦除后重新上电，PIN 为空，WiFi 回到 Kconfig 默认值或 AP 模式。

---

## 11. 固件升级（OTA / USB）

### 11.1 OTA 步骤

1. 编译得到 `fw/build/esprobe_dap.bin`
2. 打开 `http://dap.local`
3. 在 **Firmware Update (OTA)** 选择 `.bin`
4. 点击 **Upload & Flash**
5. 等待上传完成，设备自动重启
6. 重新打开 `/status`，确认 `fw_version` 和 `partition` 已变化

OTA 只接受应用镜像 `.bin`，不要上传 bootloader 或分区表。

### 11.2 分区布局

当前 `two_ota` 默认布局（4 MB Flash）：

| 分区 | 偏移 | 大小 | 用途 |
|------|------|------|------|
| nvs | 0x009000 | 0x004000 | WiFi/PIN 等 |
| otadata | 0x00D000 | 0x002000 | OTA 启动记录 |
| phy_init | 0x00F000 | 0x001000 | RF 校准 |
| factory | 0x010000 | 0x100000 | 出厂应用 |
| ota_0 | 0x110000 | 0x100000 | OTA 槽 0 |
| ota_1 | 0x210000 | 0x100000 | OTA 槽 1 |

可以用 `idf.py partition-table` 查看当前工程实际布局。

### 11.3 回滚

固件启用了 `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`：

1. OTA 后新镜像处于 `PENDING_VERIFY`
2. 启动后 10 秒内如果没有崩溃/重启，固件确认新镜像
3. 如果 10 秒内反复重启，bootloader 回滚到上一个可用镜像

因此 OTA 后不要立刻断电，给设备至少十几秒的稳定启动时间。

### 11.4 USB 全量烧录

首次从旧的单 App 分区表迁移，或设备无法启动时，用 USB-C 全量烧录：

```bash
cd fw
idf.py -p COMxx flash monitor
```

`idf.py flash` 会同时写入 `ota_data_initial.bin`，通常会把启动指针重置到 factory。如果你只手动写 app，或想彻底清空 OTA 状态，再擦除 otadata 或整片擦除：

```bash
esptool.py --chip esp32c3 -p COMxx erase_region 0xd000 0x2000
# 或
idf.py -p COMxx erase-flash
```

然后再执行全量烧录。

手动 esptool 方式（偏移与当前分区表对应）：

```bash
esptool.py --chip esp32c3 -p COMxx -b 460800 write_flash \
  0x0     build/bootloader/bootloader.bin \
  0x8000  build/partition_table/partition-table.bin \
  0xd000  build/ota_data_initial.bin \
  0x10000 build/esprobe_dap.bin
```

注意：

- 从单 App 分区表切到双 OTA 分区表时，NVS 偏移会变化，旧 WiFi 凭证可能失效，需要重新配网
- 烧录时按住 BOOT 再上电可进入下载模式
- 串口日志可从 USB-C 的原生 USB CDC 查看（无需波特率）；UART0 测试点（TP3/TP4）为 115200

### 11.5 编译

```bash
cd fw
idf.py build
```

或使用项目验证脚本：

```powershell
pwsh -File fw/scripts/verify_build.ps1
```

---

## 12. 故障排查

### 12.1 先看 LED

| LED | 含义 | 下一步 |
|-----|------|--------|
| 慢闪 | 启动中 | 等待几秒 |
| 快闪 | 正在连 WiFi | 检查 2.4 GHz、SSID/密码 |
| 常亮 | 已联网 | 打开 Web 门户 |
| 双闪 | AP 回退 | 连 `ESProbe-XXXX`，访问 192.168.4.1 |
| 极快闪 | 长按提示/错误 | 松开按键；检查串口日志 |

### 12.2 常见问题

| 现象 | 可能原因 | 处理 |
|------|----------|------|
| 找不到 `dap.local` | 主机不支持 mDNS、不同网段 | 用 IP；安装 Bonjour；检查路由器 |
| 打不开 Web 门户 | IP 错、防火墙、AP 隔离 | 看路由器 DHCP；关闭 AP 隔离；用 AP 模式 |
| WiFi 连不上 | 5 GHz、密码错、信号弱 | 改用 2.4 GHz；长按 BOOT 重配 |
| 调试工具提示 busy | 另一个会话占用 DAP | 看 `/status` 的 `dap_owner`；关闭旧会话；`/dap/release` |
| Keil 看不到设备 | 用了 USBIP 且 MDK 太旧/驱动未就绪 | 改用 elaphureLink；等待枚举；升级 MDK |
| USBIP attach 失败 | 非管理员、驱动未装、端口被防火墙拦 | 管理员运行；装 usbip-win2；放行 3240 |
| probe-rs 连接超时 | 4441 未开启、IP 错、PIN 未解锁 | 看 `/status`；解锁；检查防火墙 |
| pyOCD 报 target 错误 | 未指定 `--target`、芯片支持缺失 | 显式 `--target`；安装 pack |
| 串口乱码 | 波特率、TX/RX、地线 | 先发波特率；交叉 TX/RX；共地 |
| OTA 失败 | 上传了非应用镜像、分区表旧、断电 | 只传 `esprobe_dap.bin`；全量烧录；保持供电 |
| OTA 后反复重启 | 新镜像启动失败，已回滚 | 看串口日志；重新烧录；检查分区 |
| 设备反复重启 | 供电不足、看门狗、镜像损坏 | 换 USB 电源；看 115200 日志；全量烧录 |
| 忘记 PIN | PIN 存在 NVS | 擦 NVS 或整片 Flash（见 10.4） |

### 12.3 看日志

USB-C 连接电脑，打开 ESP32-C3 的 USB CDC 串口；或使用 UART0 测试点（115200）。也可以直接：

```bash
idf.py -p COMxx monitor
```

日志里可以看到：

- WiFi 连接/断开原因
- AP 回退
- 各传输的监听端口
- `DAP busy (<owner>)`
- OTA 写入/回滚
- Web/PIN 拒绝原因

### 12.4 恢复顺序

1. 断电重启
2. 长按 BOOT 3 秒清 WiFi，重新配网
3. 换 USB 电源和线
4. USB 全量烧录
5. 整片擦除后重新烧录

---

## 13. 参考

### 13.1 端口

| 端口 | 协议 | 默认 | PIN 门控 |
|------|------|------|----------|
| 80 | HTTP / WebSocket | 开启 | 读开放，写需要 PIN 头；WS 需要解锁 IP |
| 1234 | UART1 over TCP | 开启 | 是 |
| 3240 | USBIP / elaphureLink | elaphureLink 开启，USBIP 关闭 | 是 |
| 4441 | CMSIS-DAP over TCP | 开启 | 是 |
| 5555 | pyOCD remote probe JSON | 开启 | 是 |

### 13.2 默认配置

| 配置 | 默认值 | 位置 |
|------|--------|------|
| WiFi SSID 1 / 2 | `OTA` / `DAP`（占位） | `main/Kconfig.projbuild` |
| AP 回退 | 开启，10 次失败 | `CONFIG_USE_AP_FALLBACK` |
| AP SSID | `ESProbe` + MAC 末两字节 | `CONFIG_AP_SSID_PREFIX` |
| AP 密码 | 空（开放） | `CONFIG_AP_PASSWORD` |
| AP IP | 192.168.4.1 | ESP-IDF 默认 |
| TCP DAP | 开启，4441 | `CONFIG_USE_TCP_DAP_SERVER` |
| pyOCD | 开启，5555 | `CONFIG_USE_PYOCD_SERVER` |
| elaphureLink | 开启，3240 | `CONFIG_USE_ELAPHURELINK` |
| USBIP | 关闭 | `CONFIG_USE_USBIP_SERVER` |
| UART 桥接 | 开启，115200 | `main/wifi_configuration.h` |
| mDNS | 开启，`dap.local` | `USE_MDNS` |
| 静态 IP | 关闭（DHCP） | `USE_STATIC_IP` |
| JTAG | 关闭 | `DAP_JTAG` |
| SPI 加速 | 开启，≥10 MHz 切换 | `DAP_SWJ_Clock()` |
| 固件版本 | 1.0.0 | `main/dap_configuration.h` |

### 13.3 CMSIS-DAP over TCP 帧格式

请求：

```text
偏移  内容
0     'D' 'A' 'P' 0x00
4     payload_len（小端 u16）
6     0x01（request）
7     0x00（reserved）
8     CMSIS-DAP v2 原始请求包
```

响应：

```text
0     'D' 'A' 'P' 0x00
4     payload_len（小端 u16）
6     0x02（response）
7     0x00（reserved）
8     CMSIS-DAP v2 原始响应包
```

限制：请求载荷最大 1024 字节，响应缓冲 1280 字节。

### 13.4 elaphureLink

- 端口：TCP 3240
- 标识：前 4 字节 `0x8A 0x65 0x6C 0x70`（`"…elp"`，即 `EL_LINK_IDENTIFIER = 0x8a656c70`）
- 握手：3 个 big-endian u32
- 主机工具：elaphureLink.Wpf（Keil AGDI 插件）

### 13.5 USB 身份

| 字段 | 值 |
|------|-----|
| 厂商字符串 | `KEIL - Tools By ARM` |
| 产品字符串 | `LPC-Link-II` |
| 接口字符串 | `LPC-Link-II CMSIS-DAP` |
| 序列号 | 设备 MAC 的 12 位十六进制 |
| USBIP busid | `1-1` |
| 端点 | EP1 bulk，512 字节包（WinUSB） |

### 13.6 相关文档

- [文档索引](README.md)
- [固件开发文档](../fw/README.md)
- [硬件说明](../hardware/README.md)
- [AI 编码指南](../fw/AGENTS.md)

---

## 14. 下一步

- 想改固件：读 [fw/README.md](../fw/README.md) 和 [fw/AGENTS.md](../fw/AGENTS.md)
- 想理解 USBIP / elaphureLink 的取舍：读 [技术文章索引](README.md#技术文章按主题)
- 想换芯片或引脚：读 [硬件引脚参考](../.agents/skills/esprobe-dap-firmware/references/hardware-pinout.md) 和 [IDF 迁移清单](../.agents/skills/esprobe-dap-firmware/references/idf-migration.md)

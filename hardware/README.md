# ESProbe 硬件

ESProbe 采用立创 EDA 设计，单面 PCB，核心为 ESP32-C3-WROOM-02-N4 模组。板载 USB-C 供电/下载、锂电池充电、3.3V 降压和状态指示。

文档更新：**2026-12-01**。

> 本文依据 `Netlist_Main_2026-04-13` 整理。PCB 工程 `ESProbe.eprj2` 可能已更新；如原理图与本文冲突，以立创工程为准。

---

## 1. 主要器件

| 位号 | 型号 | 说明 |
|------|------|------|
| U1 | ESP32-C3-WROOM-02-N4 | 主控模组，RISC-V 160 MHz，4 MB Flash，2.4 GHz WiFi |
| U10 | M3406-ADJ | 1.5 MHz 800 mA 同步降压，产生 3.3V |
| U8 | TP4054 | 单节锂电池线性充电管理，最大约 535 mA |
| U9 | MSK12C02G15-B | 电源滑动开关 |
| Q1 | AO3401A | P 沟道 MOSFET，电池/USB 供电切换 |
| SW1 | TS-1088-AR02016 | BOOT 按键，接 GPIO9，低电平按下 |
| U2 | XL-1005UBC | 蓝色状态 LED，接 GPIO0，低电平点亮 |
| LED1 | XL-1005SURC | 红色充电指示灯，由 TP4054 CHRG 控制 |
| D1 | USBLC6-2SC6 | USB D+/D- ESD 保护 |
| CN1 | HCZZ0451-8 | 1x8P，2 mm 间距，卧贴调试连接器（10 个触点含 GND） |
| USB1 | USB-TYPE-C-018 | Type-C 16P，供电 + 原生 USB-Serial/JTAG 烧录/日志 |
| U3 | SMD0805B050TF | 500 mA 自恢复保险丝，串在 CN1 3.3V 输出上 |
| L1 | FHD201610S-2R2MT | 2.2 µH 降压电感 |
| TP1–TP4 | 测试点 | GND、BAT+、TXD0、RXD0 |

---

## 2. 调试连接器 CN1

CN1 为 1x8P、2 mm 间距卧贴连接器，实际有 10 个触点（含两个 GND）：

```text
Pin 1  ── IF_3V3   (3.3V 输出至目标，经 500 mA 保险丝)
Pin 2  ── GND
Pin 3  ── IO4      (UART1 TX)
Pin 4  ── IO5      (UART1 RX)
Pin 5  ── IO6      (SWCLK / FSPICLK)
Pin 6  ── IO7      (SWDIO / FSPID)
Pin 7  ── IO2      (nRESET，开漏)
Pin 8  ── IO10     (nTRST / TDI，当前 JTAG 禁用)
Pin 9  ── GND
Pin 10 ── GND
```

注意：

- Pin 1 是**输出**，不要把外部 3.3V 电源倒灌进来
- 3.3V 输出经过 500 mA 自恢复保险丝，适合小电流目标或参考电平
- UART1 为 3.3V TTL，不要直接接 5V 串口
- nRESET 为开漏输出，目标板自带上拉即可

---

## 3. LED 与按键

### 3.1 蓝色状态 LED（U2 / GPIO0）

低电平点亮。固件状态：

| 状态 | 闪烁方式 | 含义 |
|------|----------|------|
| BOOTING | 500 ms 亮 / 500 ms 灭 | 启动 |
| WIFI_CONNECTING | 100 ms 亮 / 100 ms 灭 | 正在连接 WiFi |
| WIFI_CONNECTED | 常亮 | 已获取 IP |
| AP_MODE | 100/100/100/700 ms | AP 回退 |
| ERROR | 50 ms 亮 / 50 ms 灭 | 长按提示/异常 |

### 3.2 红色充电 LED（LED1）

由 TP4054 的 `CHRG` 引脚控制：

- 充电中：亮
- 充满：灭

### 3.3 BOOT 键（SW1 / GPIO9）

| 操作 | 行为 |
|------|------|
| 短按（>50 ms，<3 s） | 向目标 nRESET 输出约 50 ms 低脉冲 |
| 长按 ≥3 s | 清除 NVS WiFi 凭证并重启 |
| 上电时按住 | 进入 ESP32-C3 串口下载模式 |

长按只清除 WiFi 凭证，不会清除 Web 门户设置的 PIN。

---

## 4. 供电

```text
USB-C 5V ──┬── U10 M3406 降压 ── 3.3V ── U1 / 外设 / CN1（经 U3 保险丝）
           └── U8 TP4054 充电 ── BAT+ ── Q1 供电切换 ── U9 电源开关
```

- **USB-C**：5V 输入 + ESP32-C3 原生 USB-Serial/JTAG（CDC），用于烧录和日志
- **UART0**：TXD0/RXD0 测试点（TP3/TP4），115200，可接 USB-TTL 查看日志或烧录
- **3.3V**：M3406 同步降压，最大 800 mA（芯片能力，实际受输入和散热限制）
- **电池**：TP4054 单节锂电充电，BAT+ 测试点 TP2；红色 LED 指示充电。使用带保护板的单节锂电，注意极性
- **电源开关**：U9 控制板级供电
- **CN1 3.3V 输出**：经 U3 500 mA 自恢复保险丝

调试目标时建议目标板自供电，CN1 的 3.3V 只作为参考或小电流辅助。

---

## 5. PCB 与天线

- ESP32-C3-WROOM-02 使用板载 PCB 天线
- 天线区域保持净空：禁止铺铜、走线、放元件
- 建议板厚 1.0 mm 或 1.2 mm，适配 3D 打印外壳
- SWCLK/SWDIO 走线尽量短，避免与 UART、电源大电流路径平行
- USB D+/D- 已加 USBLC6 ESD 保护

---

## 6. 设计文件

| 文件 | 格式 | 说明 |
|------|------|------|
| `ESProbe.eprj2` | 立创 EDA 专业版 | 原理图 + PCB 工程 |
| `Netlist_Main_2026-04-13.json` | JSON | 立创 EDA 导出网表（本地生成，`.gitignore` 未入库） |
| `Netlist_Main_2026-04-13.enet` | 立创网表 | 备用格式（本地生成，`.gitignore` 未入库） |
| `3d/*.stl` | STL | 外壳 3D 打印模型 |
| `ESProbe_backup/` | 立创 EDA | 自动备份历史版本（本地，不入库） |

---

## 7. 制板与装配

1. 用立创 EDA 打开 `ESProbe.eprj2`，检查 DRC 后导出 Gerber
2. 确认天线净空和板厚
3. CN1 推荐回流焊，注意卧贴方向与外壳开口对齐
4. USB-C、BOOT 键、电源开关位置需与外壳开孔匹配
5. 首次上电先测 3.3V 和对地阻抗，再插 USB

---

## 8. 外壳

`3d/` 目录包含 STL 格式的上下壳模型，FDM 打印（PLA/PETG 均可）：

1. 将 PCB 放入下壳
2. 扣合上壳
3. 确认 CN1 从侧面开口露出、USB-C 和按键可操作

---

## 9. 相关文档

- [使用手册](../docs/user-manual.md)
- [固件开发文档](../fw/README.md)
- [硬件引脚参考](../.agents/skills/esprobe-dap-firmware/references/hardware-pinout.md)
- [文档索引](../docs/README.md)

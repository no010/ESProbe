# ESProbe 文档索引

文档最后整理：**2026-12-01**。

本目录保存 ESProbe 的使用文档、开发文档和技术文章。文档按“先会用，再懂原理，最后改代码”的顺序组织。

> 事实来源优先级：**工作区代码与配置 > 使用手册/固件文档 > 技术文章**。文章写于对应日期，保留当时的语境；端口、默认开关和命令以使用手册与代码为准。

---

## 我该读哪一篇？

| 你的情况 | 从这里开始 | 预计时间 |
|----------|------------|----------|
| 刚拿到硬件，想先跑起来 | [根 README 的 5 分钟上手](../README.md#5-分钟上手) → [使用手册第 1–3 章](user-manual.md#1-认识-esprobe) | 30–60 分钟 |
| 用 Keil µVision | [使用手册：Keil](user-manual.md#4-keil-µvisionelaphurelink) | 15 分钟 |
| 用 probe-rs | [使用手册：probe-rs](user-manual.md#5-probe-rstcp-4441) | 10 分钟 |
| 用 pyOCD | [使用手册：pyOCD](user-manual.md#6-pyocd5555--适配器) | 15 分钟 |
| 用 OpenOCD / IAR / USBIP | [使用手册：OpenOCD / IAR / USBIP](user-manual.md#7-openocd--iar--usbip) | 20 分钟 |
| 只想调串口 | [使用手册：无线串口](user-manual.md#8-无线串口uart1) | 10 分钟 |
| 要配网、改 PIN、升级固件 | [使用手册：Web 门户](user-manual.md#9-web-门户与-http-api) → [OTA](user-manual.md#11-固件升级ota--usb) | 20 分钟 |
| 设备连不上/调试掉线 | [故障排查](user-manual.md#12-故障排查) | 按需 |
| 要改固件、加功能、移植 | [固件开发文档](../fw/README.md) | 1 小时起 |
| 想理解 USBIP、elaphureLink、SWD 设计 | [技术文章](#技术文章按主题) | 按需 |

---

## 四条阅读路径

### 路径 A：第一次使用（推荐顺序）

1. [根 README](../README.md)：了解能力边界和传输矩阵
2. [使用手册第 1 章](user-manual.md#1-认识-esprobe)：接口、LED、BOOT 键、供电
3. [使用手册第 2 章](user-manual.md#2-首次上电与联网)：AP 配网、Web 门户、状态
4. [使用手册第 3 章](user-manual.md#3-选择调试方式)：按工具选一条路径
5. 对应工具章节：Keil / probe-rs / pyOCD / OpenOCD
6. [使用手册第 8 章](user-manual.md#8-无线串口uart1)：串口链路
7. 遇到问题再看 [第 12 章](user-manual.md#12-故障排查)

### 路径 B：日常使用与运维

1. [Web 门户与 HTTP API](user-manual.md#9-web-门户与-http-api)
2. [PIN 访问控制](user-manual.md#10-安全pin-访问控制)
3. [OTA 与 USB 烧录](user-manual.md#11-固件升级ota--usb)
4. [端口、mDNS、协议参考](user-manual.md#13-参考)

### 路径 C：原理与设计（按主题）

1. [ESProbe 技术原理：从 IDE 到 SWD](wechat-esprobe-technical-principle.md)
2. [USBIP 的 Windows 生态：usbip-win / usbip-win2](wechat-usbip-win-usbip-win2.md)
3. [Keil 为什么看不见 USBIP 设备，以及 elaphureLink 路径](wechat-usbip-keil-elaphurelink.md)
4. [USBIP 稳定性排查实录](wechat-usbip-win2-stability-debug.md)
5. [Web 配置门户、OTA、mDNS 的产品化设计](wechat-esprobe-web-ota-mdns.md)
6. 系列文章：DAP 队列、SWD 时序、UART 桥接（见 `docs/wechat-series-*.md`）

### 路径 D：二次开发

1. [固件开发文档](../fw/README.md)：环境、构建、分区、任务、协议、测试
2. [AI 编码指南](../fw/AGENTS.md)：编码风格、架构惯例、协作约定
3. [项目技能](../.agents/skills/esprobe-dap-firmware/SKILL.md)：技术事实、构建门禁、已知限制
4. 深入参考：
   - [DAP 核心与 SPI 加速](../.agents/skills/esprobe-dap-firmware/references/dap-core.md)
   - [USBIP 协议与描述符](../.agents/skills/esprobe-dap-firmware/references/usbip-protocol.md)
   - [硬件引脚与 SoC 差异](../.agents/skills/esprobe-dap-firmware/references/hardware-pinout.md)
   - [ESP-IDF 迁移清单](../.agents/skills/esprobe-dap-firmware/references/idf-migration.md)

---

## 当前维护的文档

| 文档 | 面向 | 内容 |
|------|------|------|
| [../README.md](../README.md) | 所有人 | 项目入口、5 分钟上手、路径选择、文档地图 |
| [user-manual.md](user-manual.md) | 使用者 | 从开箱到日常调试、Web/OTA/PIN、排障、参考 |
| [../fw/README.md](../fw/README.md) | 固件开发者 | 构建、架构、传输、配置、测试、移植 |
| [../hardware/README.md](../hardware/README.md) | 硬件/装配 | 器件、引脚、电源、PCB、外壳 |
| [../fw/AGENTS.md](../fw/AGENTS.md) | AI 编码助手 | 编码风格、并发模型、配置层级 |
| [../.agents/skills/esprobe-dap-firmware/SKILL.md](../.agents/skills/esprobe-dap-firmware/SKILL.md) | AI 编码助手 | 当前技术事实、构建门禁、已知限制 |

---

## 技术文章（按主题）

这些文章用于解释设计取舍和排障过程，不是操作手册。文章中的端口、默认值和代码片段可能停留在写作日期，操作时以 [user-manual.md](user-manual.md) 为准。

| 文章 | 主题 | 日期 |
|------|------|------|
| [wechat-esprobe-blink.md](wechat-esprobe-blink.md) | 从 LED 点灯开始验证硬件 | 2026-07 |
| [wechat-hello-world-idf55.md](wechat-hello-world-idf55.md) | ESP-IDF 5.5 环境与 Hello World | 2026-07 |
| [wechat-esprobe-technical-principle.md](wechat-esprobe-technical-principle.md) | IDE / OpenOCD / pyOCD / USBIP 的分层关系 | 2026-04 |
| [wechat-esprobe-web-ota-mdns.md](wechat-esprobe-web-ota-mdns.md) | Web 门户、OTA、mDNS 元数据、MAC 序列号 | 2026-07 |
| [wechat-usbip-keil-elaphurelink.md](wechat-usbip-keil-elaphurelink.md) | Keil 识别 USBIP 设备失败与 elaphureLink 路径 | 2026-07 |
| [wechat-usbip-win-usbip-win2.md](wechat-usbip-win-usbip-win2.md) | Windows USBIP 客户端选型 | 2026-04 |
| [wechat-usbipd-win.md](wechat-usbipd-win.md) | usbipd-win 与 WSL 的 USB 边界 | 2026-04 |
| [wechat-usbip-win2-stability-debug.md](wechat-usbip-win2-stability-debug.md) | USBIP 稳定性问题定位过程 | 2026-04 |
| `wechat-series-dap-queue.md` | DAP 命令队列与并发 | 2026-11 |
| `wechat-series-swd-design.md` | SWD 时序与 SPI 加速 | 2026-11 |
| `wechat-series-uart-bridge.md` | UART 桥接设计 | 2026-11 |
| `wechat-series-esprobe-plan.md` | 系列文章规划 | 2026-11 |

配图与渲染源文件在 [assets/](assets/)；公众号发布笔记与草稿状态保留在本地，不入库。

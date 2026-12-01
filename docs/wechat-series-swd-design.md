---
title: "ESP32-C3 做调试器：SWD 能直接当 SPI 用吗？"
author: FunIO
digest: "ESProbe 用两根信号线接入目标芯片。拆开代码看 GPIO、单线 SPI 和 SWD 时钟选择，也说清高速路径还缺哪些实测。"
tags: [ESProbe, ESP32-C3, SWD, 嵌入式调试]
---

# ESP32-C3 做调试器：SWD 能直接当 SPI 用吗？

同样是时钟加数据，为什么做一个 SWD 调试器，还要费心切换 GPIO 和 SPI？

拆开 [ESProbe](https://github.com/no010/ESProbe) 的实现，答案藏在一根数据线上：SWDIO 不是一直由探针发送。请求发完后，探针得松开它，等目标芯片回答；读完之后，还要在正确的时机把控制权拿回来。

ESProbe 是一个基于 ESP32-C3 的无线 CMSIS-DAP 调试探针，固件基于 [wireless-esp8266-dap](https://github.com/windowsair/wireless-esp8266-dap) 移植。上篇文章我们从电脑一路看到了 Wi-Fi 和调试命令；这次把镜头推到板子边缘，看两根信号线背后的设计。

先说明一个重要边界：本文分析的是仓库中已提交的实现。**ESP32-C3 的 SPI 加速路径尚缺真实目标和波形验证；代码里的 40 MHz 是配置目标，不是本文的实测结果。**

![从调试命令到 SWD 信号线的设计示意](assets/series-swd-flow.png)

*图：从命令到 SWD 信号的逻辑关系；SPI 路径仍需硬件验证。*

## 一根线，两个人轮流说话

常见的四线 SPI 把主机发和主机收分在 MOSI、MISO 上；SWD 的基本信号则是 SWCLK 和双向数据线 SWDIO，再加上共地。根据具体目标和接线，还可能使用 nRESET 等信号。

可以把 SWDIO 想成一支在两个人之间传递的麦克风：

```text
探针驱动 SWDIO：发送请求
       ↓
探针释放 SWDIO：方向转换（turnaround）
       ↓
目标驱动 SWDIO：返回 ACK
       ↓
读操作：目标继续返回数据和校验位
写操作：方向转换后，由探针发送数据和校验位
```

这只是帮助理解的一次传输示意，省略了空闲周期等细节。重点是方向切换：如果探针和目标同时驱动数据线，就可能发生总线争用；如果切换时机不对，读回的数据也可能不可靠。

目标回复的 ACK 不只有成功。Arm 的 CMSIS-DAP 文档列出了 SWD 下的 `OK`、`WAIT`、`FAULT` 等返回状态，调试工具要据此判断下一步，而不是只看线有没有翻转。

## GPIO 方案：把协议动作写清楚

ESProbe 的 ESP32-C3 配置将 **GPIO6 用作 SWCLK，GPIO7 用作 SWDIO**。当前配置关闭 JTAG，本篇只讨论 SWD。

先看 GPIO 路径。在 `SW_DP.c` 的 `SWD_Transfer_GPIO()` 里，一次请求按顺序写出 Start、读写方向、地址、校验、Stop 和 Park 等位；随后调用 `PIN_SWDIO_OUT_DISABLE()`，释放探针对 SWDIO 的输出，经过 turnaround 周期后读取 ACK。

收到 OK ACK 后，如果是读请求，代码继续采集 32 位数据和校验位；如果是写请求，则在方向转换之后调用 `PIN_SWDIO_OUT_ENABLE()`，再把数据发出去。WAIT 或 FAULT 会走其他处理分支。

这段实现很适合学习协议：每一步都能在代码里找到对应动作，遇到问题时也便于把波形上的时钟与软件阶段对起来。代价是 CPU 要参与这些逐位操作；最终速率和稳定性不能只靠代码行数推断。

## SPI 方案：借用外设，但协议仍由固件负责

SWD 需要连续时钟和按位传输。一个自然的工程想法是：能不能把部分时序交给 SPI 外设？

ESProbe 的高速路径正是沿这个方向实现的。在 ESP32-C3 分支，`DAP_SPI_Init()` 配置 SPI2，并把 GPIO6、GPIO7 分别接到 FSPICLK、FSPID 对应的 IO MUX 功能；配置中启用 `USE_SPI_SIO`，利用单线收发模式处理数据方向。代码还设置了半双工、低位先行和时钟相关寄存器。

这不意味着 SWD 变成了普通 SPI 设备。**SPI 在这里承担的是生成时钟和搬运位流的工作；请求、方向转换、ACK、数据和校验仍然需要按 SWD 协议组织。**

例如，ESP32-C3 的 `DAP_SPI_Send_Header()` 将请求头和后续接收阶段安排到 SPI 的不同阶段，再从接收结果提取 ACK。`DAP_SPI_Read_Data()` 还要把数据和校验位分开。要判断这种映射在真实目标上是否正确，最终仍得看芯片手册、波形和传输结果。

这里还有一个容易忽略的区别：仓库里这条路径直接配置 SPI 寄存器，并不等同于直接调用 ESP-IDF 的通用 SPI Master 驱动。乐鑫文档适合用来理解 ESP32-C3 的 SPI 外设与 IO MUX，但不能单凭驱动文档证明这个项目的寄存器配置已经验证通过。

## 10 MHz 是分支门槛，不是实测频率

看 `DAP.c` 里的 `DAP_SWJ_Clock()`，当前代码根据调试器请求的时钟选择实现：

- 请求低于 2 MHz：选择带软件延时的 GPIO 路径。
- 请求从 2 MHz 到低于 10 MHz：选择不插入软件延时的快速 GPIO 路径。
- 请求至少 10 MHz，且当前不是 JTAG：初始化 SPI，并选择 SPI 路径。

**这些数字首先是代码的分支条件，不是示波器读数。** 尤其是 SPI 分支：代码注释写的是使用 40 MHz SPI，ESP32-C3 的初始化使用名为 `SPI_40MHz_DIV` 的分频设置；它并没有针对每个大于等于 10 MHz 的请求值分别计算对应 SPI 分频。

因此，不能简单地说“调试器设置 10 MHz，目标板上的 SWCLK 就是 10 MHz”。在尚未实测前，更不能承诺所有目标都能以 40 MHz 稳定调试。对于目标芯片允许的调试时钟、接线长度、电平和实际波形，都需要按自己的硬件条件确认。

## 如何把这条路径验证清楚？

如果你手边有 ESProbe、支持 SWD 的目标板和逻辑分析仪或示波器，可以把下面的流程当作一次**验证计划**，而不是本文已经完成的测试：

1. **确认接线与电平。** 按实际板卡资料连接 SWCLK、SWDIO 和 GND；是否连接 nRESET、目标供电如何处理，以目标板和探针电气规格为准。不要把引脚表当成通用供电方案。
2. **建立低速基线。** 选择目标明确支持的较低请求时钟，例如 1 MHz，尝试识别目标并记录结果；同时抓取 SWCLK、SWDIO。保留芯片型号、固件版本、调试工具及接线条件。
3. **观察方向交接。** 在波形上找一次请求、turnaround、ACK 和读写数据阶段；核对 ACK 与工具报告。如果连请求或 ACK 都不稳定，先检查电平、共地、接线和目标状态。
4. **再对照 SPI 分支。** 先确认目标、接线及测试设备能承受该分支可能产生的高速时钟；仅凭目标支持 10 MHz 不够，因为代码的 SPI 配置目标是 40 MHz。条件不满足就跳过这一项。条件允许时，再尝试使请求值跨过 10 MHz 门槛，测量实际 SWCLK、占空比和方向交接，并重复读取同一个适合只读验证的寄存器，记录成功次数和错误类型。
5. **记录原始证据。** 保存工具日志与波形，记录请求值和实测值。比较时尽量只改一个变量；高速失败并不能自动证明是 SPI 分支本身的问题。

这里刻意没有给出“测一次成功就算通过”的性能结论。一次能连上，说明这次条件下链路走通；要讨论稳定性，还需要重复次数、时钟、电平、线缆和目标芯片等上下文。

## 写在最后

ESProbe 把无线连接留在主机到探针这一侧；到了目标板前，仍要回到 SWCLK、SWDIO 和目标芯片真正能接受的时序。

这个设计有意思的地方，在于它把同一套 SWD 协议映射到两种执行方式：GPIO 路径方便逐位理解，SPI 路径尝试利用外设处理高速位流。代码已经把分工摆出来了，下一步最有价值的工作，是用可复核的波形和目标芯片测试，回答它在什么条件下可靠。

你在做无线调试器或移植 DAP 时，更容易卡在网络连接、SWD 时序，还是目标板的电气接口？欢迎留言交流。

## 推荐阅读

- [ESProbe | 技术原理：IDE 以为连着 USB，其实中间跑了一段 WiFi](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489282&idx=1&sn=07109b454db0987262056b9bcccd4115&chksm=84ad92c1b3da1bd7bc1772182aaa0a44f6b93e80f87b80bfc2ef1f359fad354c438ea926a98a#rd)
- [ESProbe | 不要小看 Blink：ESProbe 的第一颗“心跳灯”](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489277&idx=1&sn=af5c7710734f53729e1a1588b7f27ec0&chksm=84ad953eb3da1c28e6668d6d671bdd5970d9d37bfe8a38563d775fae749b1bc416284a9a56d8#rd)

## 资料来源

- [ESProbe 开源仓库](https://github.com/no010/ESProbe)：`fw/components/DAP/source/DAP.c`、`SW_DP.c`、`spi_switch.c`、`spi_op.c` 与 `config/DAP_config.h`。
- [Arm CMSIS-DAP：DAP_Transfer](https://arm-software.github.io/CMSIS_5/DAP/html/group__DAP__Transfer.html)；[DAP_SWD_Configure](https://arm-software.github.io/CMSIS_5/DAP/html/group__DAP__SWD__Configure.html)。
- [Espressif：ESP32-C3 SPI Master Driver](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32c3/api-reference/peripherals/spi_master.html)；[ESP32-C3 硬件设计指南](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html)。
- [wireless-esp8266-dap 原项目](https://github.com/windowsair/wireless-esp8266-dap)。

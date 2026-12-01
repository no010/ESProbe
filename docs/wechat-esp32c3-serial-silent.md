---
title: "ESP32-C3 串口没日志，先别急着重烧：一次真实排查记录"
author: FunIO
digest: "ESP32-C3 烧录校验通过，串口却没有日志，现场又出现 Wi-Fi 热点。一次真实排查，拆开看写入、启动与日志采集。"
tags: [ESP32-C3, 嵌入式, 串口调试]
---

# ESP32-C3 串口没日志，先别急着重烧：一次真实排查记录

烧录工具报了成功，串口却没有一行应用日志。排查时，现场又出现了一个 Wi‑Fi 热点。

这件事发生在我的 ESP32-C3 无线调试器项目 [ESProbe](https://github.com/no010/ESProbe) 上。后来，调整串口采集和复位时序后，我们抓到了启动日志。回查时没有找到热点来源的断电对照记录，也没有足够的单变量实验，**所以热点归属和故障根因仍未证实**。

不过，排查过程留下了一条有用的线索：遇到“板子没反应”，可以先把烧录、启动和日志采集拆开检查。

![三条证据分别回答三个不同的问题](assets/wechat-esp32c3-three-signals.png)

*图 1：烧录校验、外部行为和串口日志，观察的是三个不同环节。示意图，非现场截图。*

## 第一幕：烧录过了，程序就一定跑起来了吗？

当时，Windows 上能看到 ESP32-C3 的 USB Serial/JTAG 设备，但串口一开始打不开。一次按住 BOOT 后重新插拔的操作后，端口恢复可用，随后完成了烧录。历史会话记录显示，烧录工具对 bootloader、分区表、OTA 数据和应用镜像都报告了校验通过。

这是一个好消息，但它回答的问题是：**写入的数据与工具要写的数据是否一致。**

它还不能单独证明：芯片随后进入了正确的启动模式，也不能证明应用初始化走到了哪一步，更不能证明日志已经到达电脑。

排查中我们还看到过 `waiting for download` 和 `DOWNLOAD` 启动模式。这个信息尤其关键：如果设备此刻停在下载模式，串口上看不到应用日志，并不意外，因为此时它没有按正常路径启动应用。

这里先别急着追根因。先记下当时看到的启动模式，再检查 BOOT 按键状态、复位操作和串口连接。不同开发板的自动下载电路不一样，不能把某一块板的复位技巧直接套到所有板子上。

## 第二幕：没有日志，热点却出现了

我们多次等待串口输出，依然没有捕获到预期的应用日志。就在这时，现场出现了另一条线索：**Wi‑Fi 热点已经出现。**

这条线索很有用，但要先做一个小确认：确保扫描到的热点确实来自正在测试的那块板，而不是旁边另一台设备。可以断电再上电，对照热点消失和出现的时间；若现场有同型号设备，还要结合自己的设备标识区分。

断电会中断设备工作，应先确认现场允许。确认来源后，结论就比“好像没反应”具体了：设备至少执行过热点启动相关流程；热点本身不能证明刚烧录的版本正在运行，也不能证明调试器的全部功能正常。而此时串口为空，下一步应同时检查**观察链路**：

- 电脑打开的是不是目标板对应的端口？
- 固件的主 console 和可选的次级输出分别配置在哪里？USB Serial/JTAG 与 UART 也可能同时输出。
- 监视器打开得够早吗？复位后有没有抓住启动阶段？
- 当前是在正常启动，还是仍停在下载模式？
- 是否有另一个程序占用了串口？

这些问题都能解释“看不到日志”，但单靠这次现象无法确定是哪一个。最有价值的变化，是排查范围终于从“整块板是不是坏了”，缩小到了几个可以逐一检查的环节。

## 第三幕：换一种采集时序，启动日志回来了

后来，我们保持端口打开，并调整了 DTR、RTS 的操作顺序，历史会话记录中随后出现了项目名、版本和启动分区等信息。

这个结果说明：**在那次环境和操作组合下，启动日志最终被捕获到了。** 它并不等于“所有 ESP32-C3 串口空白都是 DTR/RTS 的锅”。这次回查没有取得完整的原始工具输出，也缺少对每个控制线动作分别进行的 A/B 对照；主机驱动、板级连接和复位时机都可能影响结果。

乐鑫文档也提醒，不同串口接线下，RTS/DTR 的状态可能影响启动；而 ESP32-C3 的原生 USB Serial/JTAG 与外接 USB 转串口的复位行为需要区别对待。具体以你的板卡电路和对应版本文档为准。［[串口连接指南](https://docs.espressif.com/projects/esp-idf/en/v5.2/esp32c3/get-started/establish-serial-connection.html)｜[复位选项说明](https://docs.espressif.com/projects/esptool/en/latest/esp32c3/esptool/advanced-options.html)］

## 遇到同样的空白屏幕，可以这样查

下面不是让你复现我们的故障，而是一份从容易验证的地方开始的检查顺序。适用于 ESP32-C3 和 ESP-IDF；其他芯片可借用思路，具体接口和启动方式请查对应手册。

**1. 先确认你连接的是哪条日志通道。**

查原理图和本次构建实际使用的 `sdkconfig`。在 Windows 的 ESP-IDF 工程目录，可以先筛出配置：

```powershell
Select-String -Path .\sdkconfig -Pattern 'CONFIG_ESP_CONSOLE_'
```

例如，当前 ESProbe 工作区的配置里有下面两项：

```text
CONFIG_ESP_CONSOLE_UART_DEFAULT=y
CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG=y
```

这表示主 console 使用默认 UART，USB Serial/JTAG 同时作为次级输出。 **次级 console 只提供标准输出；默认 `stdin` 仍从主 console 接收。** 这不妨碍应用另行配置其他输入接口。这个配置仅是当前工作区的例子，并不能证明你板上烧录的固件采用了同样配置。详细行为见 [ESP-IDF 标准 I/O 文档](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32c3/api-guides/stdio.html)。

接着依据实际配置和板卡连接确认端口。拔插设备时，留意系统中新出现的端口；线缆也要支持数据，不只是供电。

**2. 分开记录烧录和启动的结果。**

记录芯片型号、固件版本、烧录端口，以及烧录工具的校验结果。烧录工具只有明确报告校验通过，才能据此确认它检查过的写入数据与镜像一致；接下来还要确认设备正常启动。

**3. 打开监视器，再观察一次启动。**

在已配置好的 ESP-IDF 环境中，先进入目标工程根目录，再将 `COMx` 换成实际端口。注意：IDF Monitor 默认连接时会尝试复位目标板，应先确认允许中断设备。

```powershell
idf.py -p COMx monitor
```

观察是否有启动模式、bootloader 和应用初始化信息。如果只想先观察当前输出，ESP-IDF 5.5.3 可以用 `idf.py -p COMx monitor --no-reset` 禁用监视器连接时的自动复位；但它无法找回已经过去的启动日志，也不保证所有硬件在打开串口时都不受控制线影响。

若现场允许复位，可根据板卡说明重启；RTS 复位连接可用时，也可以按 `Ctrl+T`、再按 `Ctrl+R`。按 `Ctrl+T`、再按 `Ctrl+L` 可开始或停止把后续日志保存到工程目录，分享前记得遮去敏感信息。退出监视器用 `Ctrl+]`。详见 [IDF Monitor 官方说明](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32c3/api-guides/tools/idf-monitor.html)。

**4. 如果看到 `DOWNLOAD`，先处理启动模式。**

检查 BOOT 是否被按住、接线是否异常，并按板卡说明退出下载模式后重新启动。BOOT 在应用运行时还可能承担其他功能，先查具体固件说明，避免随意长按。不要在还没确认启动路径时，就把空白屏幕归因于应用代码。

**5. 如果仍然没有日志，找第二条独立证据。**

热点、明确由固件控制的 LED、预期网络服务或目标设备的实际行为，都可能提供线索。先确认信号来自这块板，再问：它能证明程序走到了哪一步？它不能证明什么？

![从串口空白到下一步检查的路线](assets/wechat-esp32c3-check-path.png)

*图 2：每一步先确认一个问题，再选择下一项检查；只有捕获到启动信息时才能判断其中是否显示 `DOWNLOAD`。这是排查示意图，不是现场截图或故障诊断结论。*

## 三个现象，下一步怎么查？

- **烧录校验通过**：说明工具检查过的写入数据与镜像一致；接下来确认启动模式和应用行为。
- **启动信息显示 `DOWNLOAD`**：这次启动处于下载模式；检查 BOOT 按键和复位方式。
- **没有日志，但确认目标板的热点出现**：设备至少执行过热点启动流程；继续查 console 配置、端口和采集时机。仅凭热点不能确认固件版本。

我们常把“看不到日志”说成“程序没运行”。这次的热点提醒我，中间其实隔着一整条观察链路：固件要输出、输出要走对接口、电脑要打开对端口，还要在合适的时间接收。

下次屏幕空白时，不妨先找一个独立信号。它也许不能立刻告诉你答案，却能帮你缩小排查范围。

你遇到过哪些“程序其实在跑，但你以为它死了”的现场？欢迎在留言区分享当时的现象和最终证据。

## 推荐阅读

- [ESProbe | 不要小看 Blink：ESProbe 的第一颗“心跳灯”](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489277&idx=1&sn=af5c7710734f53729e1a1588b7f27ec0&chksm=84ad953eb3da1c28e6668d6d671bdd5970d9d37bfe8a38563d775fae749b1bc416284a9a56d8#rd)：从闪灯入手验证板级基础链路。
- [ESProbe | Hello World！](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489272&idx=1&sn=8c80c37641282404da8da4670f05cabe&chksm=84ad953bb3da1c2d37d65eb863bc1f9cac0733ad26e48fb2af86b1081be12d889fe248171fe2#rd)：了解工程搭建、烧录与串口监视。
- [ESProbe | 技术原理：IDE 以为连着 USB，其实中间跑了一段 WiFi](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489282&idx=1&sn=07109b454db0987262056b9bcccd4115&chksm=84ad92c1b3da1bd7bc1772182aaa0a44f6b93e80f87b80bfc2ef1f359fad354c438ea926a98a#rd)：看看无线调试链路如何连接起来。
- [别再「肉眼解析协议、手动点串口」了：我开源了一个生产级串口调试工具箱](https://mp.weixin.qq.com/s?__biz=MzA3NzMyNTIyOA==&mid=2651489949&idx=1&sn=7e1cc5474526a1e31f12b7dcdc736409&chksm=84ad905eb3da19480bf57660962c5554b4550212fed1f23504fb64a99843a4360948aff07496#rd)：了解串口调试工具和常见使用场景。

**技术参考**：[ESP32-C3 串口连接与下载模式](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32c3/get-started/establish-serial-connection.html) · [ESP-IDF 5.5.3 Monitor](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32c3/api-guides/tools/idf-monitor.html) · [ESProbe 项目](https://github.com/no010/ESProbe)

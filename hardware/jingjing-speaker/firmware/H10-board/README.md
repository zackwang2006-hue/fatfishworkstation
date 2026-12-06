# H10 ESP32-S3 板级诊断固件

本批已在 Windows 后台实际编译 ESP-IDF 工程并生成 ELF / BIN / MAP；**没有烧录、枚举串口、连接设备或完成硬件验收**。这不是完整音箱固件：AEC、唤醒词、ASR、TTS、联网、重连和工作台协议尚未集成。原始四槽 PCM 不能直接称为消回声后的单声道语音。

## 已实现的边界

- `app_main` 第一个硬件动作预置 GPIO48 低，再配置输出；ROM/bootloader 阶段仍依赖板上 R35 10 kΩ 下拉，须实测启动毛刺。Codec 驱动的 PA 引脚设为 `-1`，仅板级安全逻辑可使能 PA。
- GPIO6 只读，任一边沿使原始采音失效；恢复后等待 100 ms 并持续排空 RX。物理开关切断麦供电和模拟信号，软件不覆盖它。
- I2C 使用 GPIO17/18、100 kHz、外部上拉；探测 ES7210 `0x40` 和 ES8311 `0x18`，初始化后逐寄存器读回关键字长、模式和时钟配置，错误锁定为 PA 关闭。
- RX I2S0：16 kHz、四个 16-bit 槽、MCLK 256fs（4.096 MHz），BCLK 1.024 MHz，WS 高宽 32 bit；TX I2S1：独立 2×16-bit，BCLK 512 kHz，GPIO16 的物理 MCLK 只由 RX 输出并同时供两 codec。实际频率、相位、四槽次序仍待逻辑分析仪验证。
- 采集只保留一次 100 ms / 1600 帧 / 12,800 byte 的 RAW4；显式 `dump` 才输出十六进制。候选槽序 `[ADC1, ADC3, ADC2, ADC4]` 未经实机确认；所有四槽完整保留。`safety_core.c` 的 M/M/reference 变换仅为待确认测试函数，设备不自动使用它做 AEC。
- `cancel` / `clear` 先拉低 PA、取消许可、擦除采音，再静音 DAC，并停 TX、给全部六个 DMA 缓冲预装零、重新启 TX。故障不自动重试；重启没有保存任务或自动重播。I2C/DMA 失败、命令溢出会关闭/取消播放。
- 默认 PA 始终关闭。唯一播放是显式台架解锁后最长 2 s、约 −30 dBFS 的 1 kHz 正弦测试音；不支持任意上传音频。

TUSB320 的 3 A 门控、eFuse PG/电流及 VBUS 电压均没有 MCU 遥测。固件不能判定适配器真的提供 3 A，也不能提前收到保证的欠压回调。GPIO5/7 不虚构为已装状态灯；GPIO4 按键暂未实现交互。

## 后台复现

从仓库根目录执行（仅准备 / 编译 / 离线检查）：

```powershell
python hardware/jingjing-speaker/firmware/H10-board/bootstrap_portable.py
python hardware/jingjing-speaker/firmware/H10-board/build_headless.py
python hardware/jingjing-speaker/verification/h10/firmware/verify_firmware.py
```

准备入口只下载固定官方 SDK / 工具归档，并建立本目录 `.tools/python-env`；不运行安装器、不修改全局 PATH、不使用 CAD 的 Python 环境。需要现有 Python 3.12、Git、CMake；已验证本机 CMake 4.4.4。第三条的实际 C 主机测试还需要已有 MinGW GCC。SDK 为 ESP-IDF v6.0.1 / `8c19b156084a0753687347cca1f5355782893533`；Xtensa GCC 为 `esp-15.2.0_20251204`；codec 为 ESP-ADF `af7b72fb2b73d4f513d3cede01c13518ab216735` 内 `esp_codec_dev` 1.6.2。所有源码、编译器和 Python 下载锁见 `verification/h10/firmware`。仓库归档没有 `.git`，构建脚本生成 `version.txt`，并限制 Git 向上搜索；没有更改 SDK 源码。

`.tools` 与 `build` 是本机缓存，不在交付包内。交付的 `build-artifacts` 包含应用、bootloader、partition-table、MAP 及配置记录。准备入口所需约束文件和 Python 精确 hash 锁均在交付目录中。`bootstrap_portable.py` 已完成调用链/输入/语法核对；本次准备由相同各阶段实际执行组成，未为验证包装入口重新下载 408 MB 工具链。可复现源码/依赖不等于跨路径/时间的 BIN 字节可重现承诺。

## 以后由台架人员执行的命令

本批没有打开控制台。将来授权烧录并完成无扬声器/假负载安全检查后，USB Serial/JTAG 文本命令为：

| 命令 | 行为 |
|---|---|
| `status` | 当前启动标识、初始化/故障、PA 许可与 GPIO6 状态；不是供电遥测 |
| `capture100` / `dump` | 取消播放后采 RAW4；完成后显式导出；遇静音边沿擦除 |
| `clear` / `cancel` | 撤销许可并清缓存 |
| `arm <boothex> I_HAVE_5V3A_LOAD_SCOPE` | 操作者确认假负载/示波器/5 V 3 A 台架，建立 10 s 一次性许可；不代表固件检测了这些条件 |
| `tone <boothex>` | 消耗当前启动许可，最长 2 s 低幅正弦；DAC 保持寄存器 0 dB，数字波形限制幅度 |

先测 PA reset/初始化/取消/故障全过程低，再验证时钟与 I2C、四槽注入、静音缓存擦除，最后才允许低幅假负载测试音。欠压恢复必须重新启动且不自动重播；此行为的电气实测、扬声器音量/THD、供电瞬态和真实声学全部待测。完整空表和硬件先决条件沿用 H9 台架资料，H10 不将它们改为通过。

官方接口依据：[ESP-IDF 6.0.1 I2S](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-reference/peripherals/i2s.html)；codec 寄存器实现见本工程随附的固定提交 vendor 源码和对应 Git blob 锁。

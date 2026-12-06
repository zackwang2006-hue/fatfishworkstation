# H13：AFE 输出分帧构建候选

这是接到真实 ESP-SR AFE fetch 路径的设备代码和本机编译交付，不是已在 ESP32 上跑通的联网语音系统。没有烧录、串口枚举/连接、真实 WiFi、TLS、账户或 ASR/TTS 操作。默认 RAW4 诊断、PA 关闭；物理四槽顺序仍须台架测量并显式声明。

H11 的 codec/I2S/AFE 和安全核仅复制到本目录；旧 H10/H11/H12 源码、日志及产物不改。GPIO6 仅感知硬静音、GPIO48 控制 PA；没有虚构 CC/VBUS/PG/ILM 遥测。

## 实际实现与协议

单 worker 查询 `get_feed_chunksize/get_feed_channel_num/get_fetch_chunksize`，从成功的 `fetch_with_delay(0)` 取 PCM16 mono，校验字节数后直接调用 `h13_framer_push`；到指定采集终点调用 `finish`。它不是未接入的测试模块。AFE 仍使用 MMR、AEC、SE、WebRTC NS、VADNet1 medium，未启用 WakeNet/AGC/网络。

二进制 record 为 **20 字节小端头 + count×2 字节 PCM16LE**；不直接传 C struct，避免 padding/ABI 差异。

| 偏移 | 字段 |
|---:|---|
| 0..3 | ASCII `H13F` |
| 4 | version=1 |
| 5 | flags：仅 bit0，短尾=1；其他位不得置位 |
| 6..7 | count uint16，1..320 |
| 8..11 | session uint32，非零 |
| 12..15 | generation uint32，非零 |
| 16..19 | sequence uint32，从 0 连续递增 |
| 20.. | count 个 signed16-bit little-endian 样本 |

完整帧为 320 样本/20ms；末尾不足 320 时只输出实际样本，既不补零也不丢弃；整除时不额外输出零长尾。流整体还需结束声明及预期样本/帧数，单个 record 不能证明流完整。

纯 C 核心上限 960,000 样本、每次 push 1..4096、partial 固定 320。板端诊断另限 **1..16,000 个输出样本**，50×660 字节帧槽，加 32,000 字节 mono 缓冲。最后一个 AFE chunk 超出显式录制窗口的部分不属于本次录音；不能据此声称无界连续录制。持续消费 fetch 数据，不另追加语音起点的 VAD 缓存，避免重复样本。

所有帧暂存本地 PSRAM；同步 memory sink 的 receipt 是测试内存确认，**不是网关 ACK 或身份认证**。session 的非零随机数只用于关联。主机的 mTLS/网关互操作另有报告，不能反推设备已有网络栈集成。

## 撤销与使用边界

队列 send/reset、输出 commit、分帧及 receipt 同一 mutex 串行化。generation/session/sequence/count 全匹配才推进；旧 sink 完成不能推进或清除替换后的 context。取消、硬静音、清除和 `link_reset` 都撤销本模块数据；`link_reset` 是诊断撤销命令，不是实际重连。新连接/复位没有自动上传、转写或重放行为。

5 秒 AFE 截止保留在 worker 接收前检查；它依赖调度和 vendor 调用能返回，不是硬实时截止。应用自有缓冲显式清零，但不承诺 FreeRTOS 队列底层、vendor DSP、allocator、console 已发送字节被安全擦除。输出途中隐私变化产生 abort，接收方必须丢弃整个未完成流。物理中断至最后一个字节的延迟未实测。

下列是未来授权台架命令，本批未执行：

```text
status
capture100
dump
afe_samples <本次boothex> <mic1slot> <mic2slot> <reference_slot> 1603 I_MEASURED_SLOT_MAPPING
status
framedump
cancel
```

`afe1000` 仍采集 16000 个输出样本，`afedump` 保留 H11 mono 格式。`framedump` 与 `afedump` 消费同一录音，任何一个完成后都撤销，不能重复导出。三个槽必须 0..3 且互异；声明不是固件测得的槽序。AFE 启动关闭 PA；`arm/tone` 取消 AFE，因此没有本批双工扬声器刺激/AEC 声学证明。

帧诊断为：

```text
H13_FRAMES_HEX frames=6 samples=1603 rate=16000 session=<decimal> generation=<decimal> NO_NETWORK
<每行一个完整 H13F record 的 hex；末行仅实际短尾>
H13_END
```

中途撤销输出 `H13_ABORT_PRIVACY`，不得当成成功结束。可变样本 mono 输出仍为 `AFE_PCM16LE_HEX samples=N ...` 至 `AFE_END`。

## 后台复现

在项目 `hardware/jingjing-speaker` 目录：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python firmware/H13-framing/prepare_dependencies.py
python verification/h13/firmware/run_host_tests.py
python firmware/H13-framing/build_headless.py build
python verification/h13/firmware/collect_build_evidence.py
python verification/h13/firmware/finalize_firmware.py
```

需要已存在、与 H10 锁一致的便携 ESP-IDF 6.0.1/编译器/Python/Ninja/ROM 包；默认只读使用 H10 `.tools`，也可通过 `H13_PORTABLE_TOOLS` 指向相同工具版本。缺工具明确失败，不执行安装器。依赖管理器仅在缺件时从锁定官方源下载；当前 H13 有独立复制的完整依赖缓存。新的 build、constraints、IDF 状态、组件缓存和日志只写 H13，不改全局 PATH 或旧 Python 环境。

审阅包不含 `.tools/build/managed_components`，不是离线全依赖包。包含精确锁、1,806 个依赖文件 SHA、官方 URL、许可证和已有工具锁；未保存的原 archive SHA 明记 null。ESP-SR 许可证的 Espressif 产品限制按原文保留。可执行宿主 C 测试要求 console GCC；`H13_HOST_CC` 可指定路径。

实际 ELF/BIN/MAP、bootloader、partition-table 和 srmodels 在 `verification/h13/firmware/build-artifacts`。最终测试/编译/源 SHA 以同目录 `delivery-manifest.json` 与 `final-firmware-verification.json` 为准。32-bit identity、receipt 和 host 回归不替代设备 DSP、网络鉴权、实时性能、PSRAM 或真实声学验收。原 34 项与 8 个 MAN 编号保留于 requirements 中。

下一批先在获准台架确认四槽/时钟/PSRAM、实际 fetch 长度与帧拼接，再量取消/静音延迟；设备 TLS/网关传输、AEC 声学和真实联网另行实现及验收。

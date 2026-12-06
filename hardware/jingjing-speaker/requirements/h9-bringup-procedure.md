# H9 通电与语音链路验收

**H1G 的 3A 判定和 Buck 使能由硬件完成。MCU 没有 CC 状态、VBUS 电压、eFuse PG/ILM 的读回线路，也不能控制 SYS_ENABLE。现无鲸鲸音箱 ESP32 可编译工程；本批只有真实执行的主机契约、故障注入和现有 WAV 纯函数检查。设备固件、真实联网语音、通电和声学全部待测。**

输入以 H1G 最终回读及 `h9-bringup-contract.json` 为准。旧 `firmware-interface.md` 是保留的 H0 草案；旧 IDC、大板、50 mm 线等描述不能替代当前 FH12 20 针接口。H1G/H8 及原 34 项和 8 个 MAN 编号均不回写。实测填写新副本，保留空白原表、原始波形和失败。

## 可以立即执行的入口

在项目根目录运行：

```powershell
python hardware/jingjing-speaker/verification/h9/bringup/run_headless.py
```

此命令不打开应用、不连接网络、不实例化数据库/服务器、不读账号、不烧写设备。失败返回非零，报告带 UTC 时间戳，不覆盖旧失败。它交叉核对 H1G 原生焊盘网名，测试离线状态模型，并由 Node 调用 `foundation/voice-runtime.mjs` 的真实 `validateVoiceWav`。Python 模型没有 GPIO、编解码器驱动、AEC、HPF、真实 TTS 或固件构建能力。通过不能推导实机通过。

## 硬件时序与不可观测项

USB_VBUS_RAW → U6 TPS259474A → 5V_SYS；后者直接给 PAM8302 和 AON LDO。TUSB320LAI OUT1/2 同为低时，双 NPN 才释放 SYS_ENABLE，Buck 输出 3V3_DIG 经磁珠供 3V3_AUDIO。GPIO48 经 1k 控制 PA_SD_N，10k 下拉保证静态默认关闭；5V_SYS 可以早于 MCU 上电，掉电过程仍须示波器验证。

U4 ADDR 悬空使用 GPIO 模式，PORT 接地为 Sink：OUT1/2=11 未连接，10 为默认电流，01 为 1.5A，00 为 3A。前三种不应启动 Buck。此表用于台架探测，不是新增软件 GPIO 或 USB-PD 协商。官方来源：[TUSB320LAI Rev D，p3/p12](https://www.ti.com/lit/ds/symlink/tusb320lai.pdf)。

U6 是 **TPS259474A 自动重试断路器**，不是持续恒流钳位。R3/R4 设置 UVLO；估计升压接通 4.188V、下降切断 3.804V。含 1% 电阻与手册门限的静态角见 `power-threshold-estimates.json`，不含动态压降/温漂/泄漏。欠压可以直接让 MCU 复位；本板不能承诺在断电前由软件感知电压并优雅退出。新的 boot/session 必须默认 PA 关闭、丢弃旧播放/录音任务，禁止断电恢复自动重播。依据：[TPS25947 Rev C，2026-05，p9/p30–31](https://www.ti.com/lit/ds/symlink/tps25947.pdf)。

未来固件初始化顺序：最早配置 GPIO48 输出低 → 只读 GPIO6 → 开 I2S0 RX/MCLK → 初始化 ADC/DAC 并核写读 → 开 I2S1 TX、先填零 → 等测得的稳定窗口 → 接受新会话播放请求 → 最后释放 PA。初始化失败、DMA 出错或取消立即拉低 PA。计划停机先关闭 PA/清播放，再停止 TX，最后停共用 MCLK；硬件突然掉电不依赖这些回调一定执行。

## 板级配置契约

| 功能 | ESP32-S3 GPIO | 模组焊盘 |
|---|---:|---:|
| 共用 MCLK | 16 | 9 |
| SDA / SCL | 17 / 18 | 10 / 11 |
| ADC BCLK / LRCK / DIN | 11 / 12 / 10 | 19 / 20 / 18 |
| DAC BCLK / LRCK / DOUT | 9 / 14 / 8 | 17 / 22 / 12 |
| PA enable / 硬静音只读 / 用户键 | 48 / 6 / 4 | 25 / 6 / 4 |
| USB D− / D+ | 19 / 20 | 13 / 14 |

GPIO5/7 没有已装状态灯；不得按草案点灯。ES7210 的 7 位地址 0x40，ES8311 为 0x18；`esp_codec_dev 1.6.2` 控制配置使用左移后的 0x80/0x30，底层再右移，不能混用。先 100kHz I2C，400kHz 须测上升时间后采用。

候选音频为 16kHz PCM16：I2S0 RX 主机，ADC 从机，4×16bit TDM，BCLK 1.024MHz，GPIO16 输出 MCLK 4.096MHz；I2S1 TX 主机、DAC 从机，2×16bit 标准 I2S，BCLK 512kHz，MCLK GPIO 留空但 DAC 实际接同一 GPIO16。两路 WS 均 16kHz；具体 slot/WS/1bit shift 字段见 JSON。来源为已固定的 IDF v6.0.1 与 codec 1.6.2；未编译，不能推导相位/长期漂移已合格。[IDF I2S 官方文档](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-reference/peripherals/i2s.html)

ES7210 开全部四物理通道。参考驱动的 DMA 顺序是 MIC1、MIC3、MIC2、MIC4，候选重排 `[0,2,1]` 为 M1/M2/R，第四通道丢弃；必须用两麦与 DAC 分别注入信号实证，不能靠左右听感推断。AFE 输入 `MMR` 为交织 int16/16k；feed 样本数运行时查询，**20ms 网络帧不是强制 AFE chunk**。当前无 AEC 引擎或唤醒模型。[ESP-SR AFE 官方文档](https://docs.espressif.com/projects/esp-sr/en/latest/esp32s3/audio_front_end/README.html)

AEC 从 DAC 差分模拟支路进入 MIC3，位于 PA 前；不采扬声器 BTL 输出。MIC4 为终止通道。PGA 初值 MIC1/2 为 30dB，参考/终止为 0dB，均待幅度、相位、延迟与饱和验证。双麦物理间距和声孔局部几何沿用现有机械证据，仍不是声学通过。

R36/R37=150k 时典型 PA 电压增益约 0.9375；用 DAC 满幅差分 1.8Vrms 假设，4Ω 得约 0.712W，−3dBFS 时约 0.357W，二者不能混用。内部电阻/实际负载/失真有误差，不能承诺永不削顶。首播从 −30dBFS 开始，候选上限 −3dBFS；150Hz HPF、硬功率限制和校准尚未实现。此估算沿用缓存原厂 PAM8302A 资料，本次官方 PDF 链接无法访问，未冒称新版已核。

硬静音开关直接关 MIC 供电并把两模拟输入钳到 GND；GPIO6 只能读状态，不能绕过。软件应清采集缓存、停止上传、丢弃解除静音后初始 100ms（起始策略待实测），并保持播放所需的共用 MCLK。ADC 本底噪声不等于隐私泄漏，数字样本不应被要求机械为零；同时检验残余可辨人声、串扰和缓存内容。

## 台架执行顺序和通过边界

所有项当前 `pending_device`；记录板号/硬件版本、固件 SHA、仪器/校准、负载、适配器/线束、环境温度、原始文件及操作者。无设备/无固件/无真实服务时填 `blocked` 和具体缺口，不填模拟值。原始空表为 `h9-bringup-measurement-template.json`。

1. **断电检查**：确认制造/贴装缺口已关闭，极性、焊桥、插接 1→1、静音开关与 PA 下拉；测各电源对地，不以某一固定阻值替代板级判断。若仍使用制造候选，先按 `h9-manufacturing-open-items.json` 审核；不得直接当量产板上电。
2. **CC 和无功放启动**：使用已确认 5V/3A 广播的 C-C 台架，依次默认/1.5A/3A、两插向，分别探测 OUT1/2、SYS_ENABLE、3V3_DIG、3V3_AUDIO 和 PA_SD_N。低电流广播不得启动系统；3A 且电源稳定才启动。普通电脑 USB 口不一定广播 3A。下载调试须使用明确供电/数据方案，不通过调试器 3V3 或其它口反灌。
3. **电源波形**：测 VBUS、5V_SYS、AON、两路 3.3V、PA_SD_N 启停顺序、斜率、过冲、纹波。正常工作目标 3.3V±5% 为本项目初验窗口，芯片绝对额定值不是运行目标。TLV62569 输入工作上限 5.5V，过压/瞬态须单独验证；不要从静态 OVLO 算式推导动态保护已足够。[TLV62569 Rev C](https://www.ti.com/lit/ds/symlink/tlv62569.pdf)
4. **最小板级固件**：下一批先建立可编译 ESP-IDF 板级骨架。日志仅含版本、reset reason、状态和测量统计，不含凭据。PA 最早拉低；读 I2C 两 codec，记录写入/读回，测 MCLK/BCLK/WS 及 4 槽位身份。失败保持 PA 低，不自动切错槽模式。
5. **采音与播放分开验证**：先无 PA 采两麦/参考/终止原始 WAV，再在 4Ω 假负载上做低幅正弦及 PCM 回放，之后才接实际扬声器。BTL 两输出必须差分测量，不能把某一输出接示波器地。逐档 −30/−20/−12/−6/−3dBFS 测 Vrms、削顶、直流、频响、噪声和供电波形；高频 Class-D 载波与音频 RMS 分开处理。
6. **硬静音及 AEC**：播放、录音、重连和复位各阶段拨动开关；同时测 MIC_VDD/钳位端与上传日志，录音缓存须清除。解除后无旧片段上传。确认参考只对应当前播放、无 ADC clipping、通道/时序稳定；记录 ERLE、双讲与不同音量。声学阈值待实际基线后签定，不能凭 host 重排测试给 AEC/Wake PASS。
7. **联网与业务**：现有工作台仅提供已实现的 WAV/ASR 任务及文本聊天代码；本批未核真实服务可用，也无 TTS/ESP 语音网关。先实现并独立审设备配对、TLS、短期凭证与 TTS 接口，再操作真实测试账号。断网时关闭旧 socket，取得 IP 后新建/认证，重连不恢复旧任务；手动断网不自动重试。乱序/重复/过期音频拒绝，本地取消不等服务器。官方重连依据：[IDF Wi-Fi 事件](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-guides/wifi-driver/overview.html)。日程/笔记先预览和明确确认，不因 ASR 成功直接写入。
8. **电流突发与低压恢复**：将 Wi-Fi TX、两麦、编解码、最大批准播放并发，记录峰值/持续电流和 rails 最低值；分开记录动态脉冲、稳态输入功率和温升。仅在受控台架上缓降供电/改变 CC 广播，记录 eFuse 切断/自动重试、reset reason、PA 默认低和任务不可重播。无供电遥测不能声称“软件欠压保护已测”；突然拔电也不应依赖先发 cancel。过流验证须负载/限能/器件额定值明确，不能以硬短替代规定负载阶跃。
9. **热和持续运行**：开壳/闭壳同工况记录环境、PA/Buck/eFuse/MCU/声杯温升，输入功率中 3.3V 负载和音圈热也要计入。铜损或变换器损耗不是整机热源。先完成 30min 基线，再按批准温度边界做长时、重连、播放/静音循环；热、RF、音质和响应均需真实数据。

## 下一批入口与停止条件

先在新目录建可编译的 ESP-IDF 板级工程，固定依赖并实现 GPIO48 默认低、双 I2S、I2C 读回和原始槽位捕获，完成后台编译；再由台架执行供电和静音。任何电源过冲、异常升温、PA 默认开启、错槽/断时钟或复位后重播立即停止该层，保留波形，不跳到联网。设备网关/TTS/AFE 后续逐项接入，不以 host simulation 替代 F1-FW、F1-NET、HW-PWR/AUD/THM/Wake/LAT 或 MAN 人工验收。

# H1 音频电路与固件时钟接口审查

日期：2026-12-05；文档修订 H1-audio-C。本次新增两只麦克风实际系统库封装的铜盘/钢网差异，纠正图像Y轴与PCB右手坐标混用，记录原生PCB已采用180°旋转；未创建项目定制麦封装。保留B版确定的主板功放两臂150 kΩ、−0.56 dB、约10.94 Hz，USB-C 3 A专用供电及NC脚分类。**音频连接 JSON 未修改**，冻结 SHA256 仍为 `74709a26bebf5e5e8b1363075d0b748ea44a17d3705a4d683fcf0a6ef9e29ff3`。

交付对象为 [h1-audio-design.json](h1-audio-design.json) 的逐脚网络设计输入，68 个器件（7 个核心器件/麦克风/连接器、22 个电阻、39 个电容）。本批不修改现有工作台服务，不代表原生原理图、PCB 布线、固件编译或实机已通过。12 月 7 日的可编辑 PCB 文件交付与后续声学、功耗、温升、隐私静音实测分别验收。

## 本批确定的电气方案

ESP32-S3 两个 I2S 控制器分别产生 ADC 与 DAC 的 BCLK/LRCK，ADC 控制器的 MCLK 同时送两颗 codec。ES7210 采集两只 ZTS6216 和一路 DAC 模拟参考；ES8311 只做 DAC；主板 PAM8302AADCR / C112137 驱动扬声器。没有把 ES7210 四槽数据直接当成双声道 DAC 数据，也没有让两个主时钟输出短接。本轮电源已改为 **同一 Buck 3V3_DIG 经低 DCR 磁珠和本地去耦生成 3V3_AUDIO**，取消独立音频 LDO 主路径；AON LDO 仅供 CC 识别。网络名称和接口保持不变。

最终主板要求 **USB-C 源在 CC 上宣告 3 A，使用 5 V / 3 A 适配器**。TUSB320 的 OUT1/OUT2 各经一颗 NPN 共同抑制 SYS_ENABLE，只有两者均低才启 Buck；Default 和 1.5 A 均仅供 CC 检测/不足供流提示。eFuse 的 1.65 kΩ 设定约 2 A 断路阈值，不能称为瞬时电流钳位。该选择与默认约 0.7 W 的功放增益一起构成最终供电契约，见[跨板独立审查的预算角](../verification/h1/cross-board-review.md)。

| 项目 | ES7210 采集 | ES8311 播放 |
|---|---|---|
| MCU / codec 角色 | I2S0 RX master / codec slave | I2S1 TX master / codec slave |
| 数据格式 | Philips TDM；16 bit 数据、16 bit 槽、4 槽 | Philips standard I2S；16 bit 数据、16 bit 槽、2 槽 |
| Fs / BCLK / LRCK | 16 kHz / 1.024 MHz / 16 kHz | 16 kHz / 512 kHz / 16 kHz |
| LRCK 半帧宽度 | 32 个 BCLK 周期 | 16 个 BCLK 周期 |
| MCLK | I2S0 GPIO16 输出 4.096 MHz，256×Fs | 物理接同一 GPIO16；I2S1 mclk 引脚设 `I2S_GPIO_UNUSED` |
| 配置 | `mic_selected=0x0f`；4 槽全采；`channel_mask=0x0f` | `codec_mode=DAC`、`use_mclk=true`、`master_mode=false`、`mclk_div=256` |
| DMA 数据 | MIC1、MIC3、MIC2、MIC4 | 单声道 PCM 复制进 L/R 两槽 |
| 数字处理 | DMA 索引 `[0,2,1]` 重排为两麦+参考；丢弃索引 3 | 云端 TTS 统一重采样到 16 kHz 后播放 |

两个控制器使用同一默认 PLL 时钟源和相同采样率。ES7210 接收端采用 1 bit Philips 延迟；codec 1.6.2 的 I2S 适配器会将 TDM `left_align=true`、`ws_width=slot_bits*channel/2`。物理第四路输入经电容交流接地，但**保持第四 ADC 通道/槽开启**，避免驱动按启用通道数切换格式。本批明确覆盖旧 H0“第四路软件禁用”的草案。各通道初始 PGA：MIC1/MIC2 30 dB，MIC3 参考 0 dB，MIC4 0 dB；PGA 编号按物理 MIC 编号，不按 DMA 槽号。

这一组合有器件手册和固定版本驱动支持，尚无本板固件编译或逻辑分析仪证据。I2S0 的 MCLK 必须在 DAC 播放期间连续存在：硬静音只切麦克风供电和模拟通路，不能顺带停 RX 控制器；即使不上传声音，仍应保持 RX 时钟并丢弃数据。关闭时先让 PA 关断、输出零样本、关闭 DAC，再停 ADC 时钟。两个 I2S 不能在运行中各自改采样率。

直接照搬小智 `BoxAudioCodec` 不足以完成本设计：该实现使用同一个控制器的 RX/TX，并默认抽取一麦+参考；本板需要分离数据接口、两个控制器、四槽接收和 MMR 重排。不能宣称直接烧现成 Korvo 固件便已具备双麦 AEC。本批只冻结接口，后续在专用板支持层实现。

## GPIO、地址与板间接口

| 信号 | GPIO | 模组焊盘 | 对端 |
|---|---:|---:|---|
| AUDIO_MCLK | 16 | 9 | U101.5、U102.2 |
| I2C SDA / SCL | 17 / 18 | 10 / 11 | U101.3/4、U102.19/1 |
| ADC BCLK / LRCK / DATA | 11 / 12 / 10 | 19 / 20 / 18 | U101.9/10/11；DATA 在 U101 端串 51 Ω |
| DAC BCLK / LRCK / DATA | 9 / 14 / 8 | 17 / 22 / 12 | U102.6/8/9 |
| PA_ENABLE | 48 | 25 | 主板 PAM8302A 使能，复位默认低 |
| 物理静音状态 | 6 | 6 | 主板经 47 kΩ 只读 MIC_HW_RUN |

GPIO4 按键由主板负责；最终主板将 GPIO5/7 保留未连接，不能宣称已安装软件状态灯。不足供流指示使用 AON 硬件控制。避免 GPIO0/3/45/46 启动配置脚，以及 N16R8 的 GPIO35/36/37 PSRAM 占用。USB GPIO19/20 和恢复接口由主板保持。

ES7210 AD0/AD1 各 10 kΩ 下拉，原生 7 位 I2C 地址 `0x40`；ES8311 CE 10 kΩ 下拉，7 位地址 `0x18`。**esp_codec_dev 1.6.2 的 `audio_codec_i2c_cfg_t.addr` 接收 8 位形式 `0x80/0x30`，其内部再右移一位给 IDF**；直接使用 IDF 时给 7 位地址。两种 API 不能混用地址形式。I2C 只在主板设置一组到 3V3_AUDIO 的上拉，音频板不重复加。

| 连接器针号 | 网络 | 连接器针号 | 网络 |
|---:|---|---:|---|
| 1 | GND | 2 | 3V3_AUDIO |
| 3 | GND | 4 | AUDIO_MCLK |
| 5 | GND | 6 | ADC_BCLK |
| 7 | ADC_LRCK | 8 | ADC_SDOUT |
| 9 | GND | 10 | DAC_BCLK |
| 11 | DAC_LRCK | 12 | DAC_SDIN |
| 13 | GND | 14 | I2C_SDA |
| 15 | I2C_SCL | 16 | MIC_HW_RUN |
| 17 | GND | 18 | DAC_OUTP |
| 19 | DAC_OUTN | 20 | GND |

20 芯键控直通排线目标 ≤50 mm，装配检查 1→1。J101 已与主板同步选 [BOOMELE 2.54-2*10P 弯简牛 / C9144](https://www.lcsc.com/product-detail/C9144.html)，替换过大的带扣 C9039。硬件负责人核对的[原厂图](../sources/pdf/idc-c9144.pdf)给出主体 33.02±0.3 × 9±0.1 mm、弯脚总投影 13.9±0.2 mm、孔距 2.54 mm 和孔径 1.0 mm。原厂图只标 pin1 三角，**仍需原生库焊盘编号与插合方向检查，不能以逻辑表代替机械针序核对**。不得把 2×10 的 20 位接口误作 2×20。

针 18/19 明确是 ES8311 原始 OUTP/N **各经音频板 1 µF 隔直后的节点**，亦为本板 AEC 取样点。主板 PAM 输入还使用每臂 0.1 µF；串联等效约 90.9 nF。最终主板 R36/R37 均为 **150 kΩ / C22807**，按每臂内部 10 kΩ+外部 150 kΩ 粗估，高通约 **10.94 Hz**；增益按 `150k/(10k+150k)=0.9375`，即约 **−0.56 dB**。默认不装并联增益提升元件。

保守按 ES8311 差分满幅 1.8 Vrms，输出约 1.6875 Vrms，即 4 Ω 时约 0.712 W；加入 DAC +5% 和外阻 −1% 示例后约 0.800 W。扬声器 4 Ω±20% 的低角为 3.2 Ω，同一电压对应约 1 W。PAM 内部输入/反馈电阻只有典型值，不能保证所有最差角均不削顶；实际增益、THD、低频位移和语音音量仍待测。−3 dBFS 初始幅度与约 150 Hz 语音高通是后续固件契约。电源预算采用 3.3 V×0.70 A、PA/Buck 效率 80%/85%、AON 25 mA，在示例最低 5V_SYS≈3.632 V 角估算电流峰值约 1.461 A，相对计温漂的约 1.790 A 最小断路阈值仍有约 0.328 A 预算余量；这些效率及负载是设计假设，不是实测或保证极值，详见[跨板审查](../verification/h1/cross-board-review.md)。

## 麦克风、AEC 与未用脚

ZTS6216 采用 **1 OUT / 4 VDD / 2、3 GND**，不套用 Korvo 另一款麦克风的相反供电/输出脚号。手册 p6 外形为 2.75×1.85×1.0 mm、顶部声孔 φ0.50 mm；p7 型号文字与 PCB 声孔描述错误保留为来源缺陷。实际两实例采用嘉立创系统库 `MIC-SMD_4P-L2.8-W1.9-P1.84-TL`，**未创建项目定制封装**。已直接核验该原生封装：铜焊盘约0.60×0.60 mm，中心 x=±0.525、y=±0.995 mm；厂图1:1焊盘为0.60×0.54 mm、y=±0.965 mm。库焊盘名义覆盖器件端子，向外多出约0.06 mm焊接延伸，内侧间距不变，但铜盘外延及钢网开口仍列为生产前DFM待验，不能称为完全复刻厂图。详见[两麦实际封装复核](../verification/h1/microphone-native-footprint-review.json)。

坐标口径也已纠正：在右手PCB顶视XY中，0°时pin1/4应在+Y侧，声孔相对中心为(0,+0.625) mm；旧文档的负Y焊盘表把图像向下坐标误当成了PCB坐标。两只实际PCB麦克风已旋转180°并从保存文件读回，保持预定声孔偏移(0,−0.625) mm，未镜像器件或重编号焊盘。四个焊盘均为无孔SMD，不能给顶部声孔麦克风另加底部导声穿孔。

每只麦克风近端放 100 nF C0G / KEMET C1206C104J3GACTU / C2168319（1206），避开 Class 2 介质的微音效应。1 µF 耦合、供电 bulk 及 X5R/X7R 元件放在 ADC/开关端，布局目标离麦本体 ≥8 mm；这是本板布局目标，不是原厂给出的最小距离。两个麦输出分别经 100 Ω 到模拟开关 NO，输出 100 kΩ 泄放。开关 COM 经 1 µF 到 ADC MIC1P/MIC2P；MIC1N/MIC2N 各经 1 µF 接安静地，保留 ADC 输入偏置。

AEC 复制 Korvo 默认已装的 DAC 参考拓扑：每臂 2.2 kΩ → 470 nF → 10 kΩ → 20 kΩ → 0 Ω → 220 nF → 1 µF → MIC3P/N。跨差分对的四个元件分别为第一级 10 nF、第二级 2.2 nF、末级 4.3 kΩ 和 100 pF，**这些元件不接地**。DAC/PA 双来源选择中的 PA 分支不设计，原图 DNP 的额外 3.3 kΩ 也不装；不会把 Class-D 开关输出接到 ADC。

只忽略电抗和输入加载的电阻比为 `4.3/(2×(2.2+10+20)+4.3)=0.0626`（约 −24.1 dB）。实际频响还受多级电容、ADC 输入阻抗和 PA 输入加载影响；这是用于识别增益数量级的计算，不是频响仿真。ES7210 p8 的差分满量程为 `2×AVDD/3.3 Vrms`，低 PGA 档输入阻抗与高 PGA 档不同；参考路先设 0 dB，后续用播放测试信号核幅度、延时和削顶，再调整。AEC 参考位于功放之前，不能捕获功放削顶、扬声器非线性或结构振动，必须另外限制功放音量并验证双讲。

ES7210 所有四电源域接 3V3_AUDIO；EP33/GNDA/GNDD 接连续地平面。REFP12/REFQ12/REFP34/REFQ34/REFQM/MICBIAS12/MICBIAS34 各 1 µF 去耦，MICBIAS 不给外部麦供电。MIC4P/N 各经 1 µF 接地。12 SDOUT2/TDMIN、13 INT、14 DMIC_CLK 为明确未使用 NC。ES8311 EP21/AGND/DGND 接地，VMID/DACVREF/ADCVREF 各 1 µF，未用 MIC1P/N 按 Korvo 接地，7 ASDOUT 明确 NC；其余电源、时钟、参考脚不得用 NC 消除报错。

以上 NC 共五脚：U101.12/13/14、U102.7、U103.4。其中 U101.12 是复用双向脚，不能笼统当输出：本设计用单芯片 `REG0x12=0x02` 的 TDM I²S 模式且不级联，运行时保留 `REG0x06.bit1=0` 的 TDMIN 内部下拉；固定 codec 1.6.2 的启动函数写 `REG0x06=0x00`，满足这一条件。13 INT、14 DMIC_CLK 和 U102.7 ASDOUT 是未用输出；TPS22919 的 U103.4 则是手册明确要求悬空的 NC。详细分类、原生证据边界和寄存器读回要求见 [audio-nc-review.json](../verification/h1/audio-nc-review.json)。

## 物理静音、电容与电源状态

U103 [TPS22919DCKR / C2149796](https://www.lcsc.com/product-detail/C2149796.html) 切断 MIC_VDD；QOD5 直接接 VOUT6，关断时放电。U104 [TS5A23157DGSR / C11133](https://www.lcsc.com/product-detail/C11133.html) 双 SPDT：输入低时两个 COM 均接 NC 触点 GND，输入高时接 NO 麦克风。**该芯片 NC1/NC2 是常闭触点，不是“不连接”脚**。TPS22919 的 NC4 才是不连接脚。

主板物理开关将 MIC_HW_RUN 接 GND 或经 1 kΩ 接 3V3_AUDIO；因主板选用短接式转换触点，1 kΩ 将过渡短接电流限制约 3.3 mA。音频板唯一 10 kΩ 下拉使 RUN 约 3.0 V，高于 TS5A23157 的 0.7×V+ 高阈值；开线默认静音。GPIO6 经 47 kΩ 读取，不能绕过物理开关。无软件网络命令可代替此电气状态。

| 状态 | 供电开关 | 模拟通路 | 时钟、软件与验证 |
|---|---|---|---|
| 正常 RUN | MIC_VDD 开 | 两麦→对应 ADC 输入 | ADC 与 DAC 各自时钟运行 |
| 硬 MUTE | 关断并 QOD 放电 | COM 接地，麦 OUT 与 ADC 隔离 | ADC/DAC 仍供电，保持 MCLK；停止上传并清除待上传麦缓存 |
| RUN 恢复 | 受控上升 | 开关先接通，麦供电随后稳定 | 暂丢弃前 100 ms 采集作为初始策略；实测启动时间后收敛 |
| 控制线开路 | 10 kΩ 拉低 | COM 接地 | 默认静音；状态异常上报 |
| 3V3_AUDIO 掉电 | 芯片无保证工作状态 | 不宣称有断电隔离 | MCU 的 I2C/I2S/控制脚必须进入高阻；检查启动/关断相对时序 |

两颗开关都不被宣称为反向电流阻断器，TS5A23157 也不被宣称具备断电信号隔离。采集侧以交流耦合隔断 ADC 的直流偏置，MICBIAS 不参与供电；稳态 MUTE 有真实供电切断和输入钳位。但掉电瞬态、麦 OUT 残留电荷、开关灌电、GPIO 电源时序与隐私隔离衰减仍要示波器和声学测试。统一 Buck 源替代了“两个稳压器共用使能即同步”的错误假设，磁珠上的直流压降和瞬态仍须核对数字输入不高于芯片 PVDD/VDDP+0.3V；芯片供电稳定前不驱动音频总线。禁止热插拔板间线。

音频板直接去耦为 4.5 µF；MIC_VDD 开关后 1.0+0.1+0.1=1.2 µF；主板磁珠后 10 µF+100 nF，总名义 15.8 µF，保守按全部 +10% 为 17.38 µF。芯片参考脚去耦隔着内部电路，不简单视为直接输出并联。独立音频 LP5907 已撤销，它的输出电容上限不再约束这一网络；后续改核 Buck 允许的输出负载、磁珠 DCR/电流能力、有效电容、ESR 和 LC 阻尼。主板预留阻尼位，不把磁珠等同于无条件低噪声电源；Wi-Fi 并发底噪、供电纹波和瞬态列为 P1 实机待测。保留音频板已有分芯片去耦，不自行再加 bulk。

## 独立检查、资料版本和下一步

库里的 133 个原始 pinType=Undefined，原生 DRC=0 不能发现全部电气错误。本批新增 [validate_h1_audio.py](../sources/h1-audio/validate_h1_audio.py)，独立检查 113 项全部通过：每脚有网络或限定 NC、EP/供电、地址脚、时钟分离、单组上拉、静音连接、差分 AEC 桥接与对称支路、每个网络至少两个物理端点、电容预算与帧算术。结果与 JSON SHA256 在 [audio-intent-check.json](../sources/h1-audio/audio-intent-check.json)。这是 **JSON 设计意图检查**，不检查原生 EDA 布线，也不等价于 ERC、DRC、仿真或实测。

```powershell
python hardware/jingjing-speaker/sources/h1-audio/validate_h1_audio.py
```

`build_h1_audio.py` 是本次输入的生成记录，重新生成会覆盖 JSON；后续 root 对器件和网络的校正需同步回生成记录，不能无审查重跑。全部无源型号、封装、C 号及来源在 [passives-verified.json](../sources/h1-audio/passives-verified.json)；已读商品身份与参数，不承诺库存、价格、贴片库兼容或交期。

| 原始证据 | 固定版本及用于支持的结论 |
|---|---|
| [ES7210 原厂手册 Rev22](../sources/pdf/es7210-rev22-datasheet.pdf) | p2 引脚；p6 图2e 已渲染目检：TDM I2S 次序1、3、2、4；p7–8 供电/输入阻抗/满量程 |
| [ES8311 原厂手册 Rev10](../sources/pdf/es8311-rev10-datasheet.pdf) | p6 引脚；p8 电源与数字接口；p10 DAC 参数；p30 封装 |
| [Espressif Korvo-2 V3.1.2 原理图](../sources/pdf/korvo-2-v3.1.2-schematic.pdf) | p4 已目检：ES7210/ES8311、参考脚去耦、默认 DAC AEC 网络；未取得可编辑源工程 |
| [ZillTek ZTS6216 DS1.4](../sources/pdf/zts6216-datasheet.pdf) | p2–3 电源/性能；p6–7 引脚机械与近端 Class1 电容要求，保留 p7 文字矛盾 |
| [TI TPS22919 SLVSEN5B](../sources/h1-audio/tps22919.pdf) | p3 引脚已渲染目检；p4–6 电源/逻辑/上升和 QOD；应用章节去耦与输出放电 |
| [TI TS5A23157 SCDS165F](../sources/h1-audio/ts5a23157.pdf) | p3 引脚已渲染目检；p4 绝对最大及推荐范围；p7 3.3V 电气；p16 真值表 |
| [ESP-IDF v6.0.1](https://github.com/espressif/esp-idf/tree/8c19b156084a0753687347cca1f5355782893533) | 固定 commit `8c19b156084a0753687347cca1f5355782893533`；i2s_tdm.h、i2s_std.h、i2s_tdm.c、i2s_std.c 的格式/帧参数；[ESP32-S3 I2S 文档](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-reference/peripherals/i2s.html) |
| [esp_codec_dev 1.6.2](https://github.com/espressif/esp-adf/tree/af7b72fb2b73d4f513d3cede01c13518ab216735/components/esp_codec_dev) | 固定 commit `af7b72fb2b73d4f513d3cede01c13518ab216735`，由 Espressif 组件注册页版本指针确认。es7210.c:76、177–235、347–363、474–493；es8311.c:74、608–620；audio_codec_data_i2s.c:364–400；audio_codec_ctrl_i2c.c:51–52 |
| [小智参考](https://github.com/78/xiaozhi-esp32/tree/64fce182127080bcb7854c13206dc37a60ccd217) | 固定 commit `64fce182127080bcb7854c13206dc37a60ccd217`；box_audio_codec.cc:201–217 的通道选择与物理 gain 次序说明；idf_component.yml 锁 codec~1.6.2 / esp-sr2.4.7 / IDF≥6.0.1；不等于本板已移植 |

所有本批下载源码/PDF 哈希在 [source-manifest.json](../sources/h1-audio/source-manifest.json)。早先抓取的 esp-audio-dev `2fe2f0bae6748a5e44ec6673d92b2d42e75956f5` 主线是后续 API，只保留研究证据，**不是本设计的构建依赖**；不得与上述 codec 1.6.2 混用。原厂手册公开托管不自动等于开源许可，保留作者/版权标记，不把包含 Confidential 的镜像称为开放硬件授权。

下一步自动推进：root 按 JSON 生成并保存原生嘉立创网络，回读每个 ref/pin/net 与 JSON 比对，修正源阻尼、I2C 上拉及两板供电时序；核查已选短型连接器的原生编号与外形，器件封装核图后进入布局。113 项 JSON 检查不替代上述原生回读。固件阶段再编译专用板支持层，示波器核 MCLK/BCLK/LRCK，并分别向左右麦和参考注入信号验证 DMA 槽序，最后进行硬静音/双讲/AEC/削顶/声学/热实测。用户本批只负责外壳 3D 形象复核。

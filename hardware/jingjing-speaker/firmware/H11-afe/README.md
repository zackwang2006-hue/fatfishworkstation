# H11 ESP32-S3 AFE 构建候选

本工程已在本机后台编译并链接真实 ESP-SR AFE，产出 ELF、BIN、MAP 和模型分区。没有烧录、串口连接或板上测试；不能据此认定槽序、PSRAM、AEC 效果、实时性能或整机语音链路通过。

默认仍为四槽 RAW4 诊断、PA 关闭。GPIO6 只读硬静音，GPIO48 是 PA 控制；CC、VBUS、eFuse 状态没有 MCU 遥测，未增加虚构 GPIO。H10 源码、锁及产物只读保留。

## 后台复现

在项目 `hardware/jingjing-speaker` 目录运行：

```powershell
python firmware/H11-afe/prepare_dependencies.py
python firmware/H11-afe/build_headless.py
python verification/h11/firmware/run_host_tests.py
```

前提是已有经 H10 校验的便携 ESP-IDF 6.0.1、Python 环境、Xtensa 编译器、Ninja、ULP 和 ROM 包，默认从 `firmware/H10-board/.tools` 只读使用。可用子进程环境 `H11_PORTABLE_TOOLS` 指向相同锁版本的其他便携目录；没有工具时入口明确失败，不启动安装器。CMake 沿用已存在的 console 工具。不要运行旧失败的 H10 bootstrap 或向其环境安装新依赖。

`prepare_dependencies.py` 通过官方 IDF Component Manager 和精确 `dependencies.lock` 获取缺少的组件，随后核对 1,806 个文件。审阅包不含 `.tools`、`build` 或约 412 MiB 的 `managed_components`，因此不是离线全依赖安装包。完整依赖仍保留在工作区；官方 archive URL、组件目录 hash、逐文件 SHA 和许可证在 `verification/h11/firmware/managed-dependency-lock.json` 及 `licenses/`。官方组件目录 hash 不冒称 ZIP hash：下载器没有保留的 archive SHA 明记为 null。

所有构建子进程设置 `PYTHONDONTWRITEBYTECODE=1`；新缓存、constraints 副本、build 和日志仅写 H11。构建入口只接受 `build/reconfigure/size`，不含烧录或 monitor 行为。需要新子模块的 SPIFFS 在本工程内覆盖，未补写旧 SDK。

## 已实现的设备代码，尚未设备验证

- ES7210 以 16 kHz、4×16-bit TDM 输入；MCLK 4.096 MHz、ADC BCLK 1.024 MHz。ES8311 独立 TX 为 2×16-bit、BCLK 512 kHz，共享实际 ADC 端 MCLK。保留真实 codec 初始化和寄存器读回。
- 候选物理槽序仍未确认。操作员必须先测 RAW4，再显式选择三个不重复的 0..3 槽作为 MMR（两麦和模拟 AEC 参考）。没有自动默认映射。
- 一个 worker 独占 `create/feed/fetch_with_delay(0)/reset_buffer/destroy`。实际启用 AEC、SE、WebRTC NS、VADNet1 medium；WakeNet、MultiNet、AGC、网络和 TTS 未启用。
- 8 个 160-frame 输入队列块；输出仅收集真实 AFE fetch 的 16,000 个 mono 样本。generation、启动 nonce 和硬静音 epoch 防止旧实例提交到新采集；旧 worker 失败不能取消新 generation。
- 5 秒截止在每轮接收前检查，即使没有输入包也会检查。它依赖 worker 继续运行，不能保证 ESP-SR 内部调用阻塞时的硬实时截止。队列溢出会取消并使板级流程进入 fault。
- 应用自有 packet/feed/mono 缓冲显式清零；队列 reset 和 vendor destroy 只保证本流程撤销访问，不保证队列底层存储、分配器或 DSP 私有内存被安全擦除。

## 日后授权台架使用的命令

本批没有执行下列设备命令。供下一批在授权烧录、5V/3A 台架及示波器条件下使用：

```text
status
capture100
dump
afe1000 <本次boot的8位hex> <mic1slot> <mic2slot> <reference_slot> I_MEASURED_SLOT_MAPPING
status
afedump
cancel
```

`I_MEASURED_SLOT_MAPPING` 是操作员声明，固件无法验证其真实性。AFE 启动会关闭 PA；原有 `arm/tone` 安全测试会取消 AFE，因此当前没有同时扬声器刺激与 AFE 采集的固件命令，不能用本批声称 AEC 消回声效果已测。

完整输出的头为：

```text
AFE_PCM16LE_HEX samples=16000 rate=16000 channels=1 mapping=operator_attested slots=0,2,1 NO_NETWORK
<PCM16LE hexadecimal>
AFE_END
```

实际 slots 跟随操作员选择，上例不认证板槽序。隐私变化中断输出为 `AFE_ABORT_PRIVACY`；RAW4 格式维持 H10。根代理的离线解析器只生成诊断 WAV，不自动网络上传。

## 资源和交付

选择 N16R8 对应 Octal PSRAM 80 MHz；未检测到 PSRAM 可保留 RAW4，但拒绝 AFE。创建前要求 PSRAM 空闲至少 2 MiB、内部空闲 64 KiB，创建后内部至少 32 KiB；这些是软件门限，不是已测内存余量。完整链接占用和模型信息见验证目录的 `resource-budget.json`。

`verification/h11/firmware/build-artifacts/` 包含实际构建产物；`delivery-manifest.json` 绑定源码、配置、日志和产物。旧 34 项及 8 个 MAN 编号在 `requirements/h11-firmware-implementation.json` 保留，未借主机测试改写硬件验收状态。

下一批先测四槽顺序/电平/时钟、PSRAM 和真实 AFE chunk/heap/stack，再测试 mute/cancel/复位；最后另做受控双工刺激、AEC 和双讲质量。热、功耗、联网和声学效果继续待实测。

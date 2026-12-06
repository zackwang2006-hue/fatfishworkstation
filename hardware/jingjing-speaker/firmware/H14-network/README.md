# H14：AFE 分帧与有界异步网络构建候选

本目录已实际后台编译 ESP32-S3 ELF/BIN/MAP 和 VAD 模型，真实 AFE `fetch` 路径接入分帧器、固定队列及 `esp_http_client` HTTPS/mTLS worker。**本批没有在 ESP32 上执行联网或 DSP，没有烧写、串口操作、Wi-Fi 配网、真实凭据、ASR/TTS 或业务写入。** 主机 C 和主机 mTLS 结果不能代替设备验收。

发布配置 `network_test_config.c` 为 `enabled=false`、空 CA/客户端证书/私钥，目的地仅占位 `.invalid`；默认 RAW4、PA 低、显式槽声明不变。GPIO6 只读硬静音，GPIO48 控制 PA；没有新增 CC/VBUS/PG/ILM 遥测。

## 实际数据路径

AFE worker 查询真实 feed/fetch chunk 大小，成功取出 PCM16 mono 后调用 H13 分帧器。320 样本/20ms 一帧；精确短尾 1..319 样本，不补零、不丢弃指定窗口内样本。网络诊断窗口限定 1600..16000 样本；独立本地诊断仍为 1..16000。

生产者只做固定容量的临界区内复制，无 RTOS 等待、socket 或 TLS 调用。这不是 lock-free 或已测时延承诺。队列最多 8 个记录，另有一个在途记录；满队列、断连、错误回执、取消或隐私撤销关闭当前 context，不静默丢帧、续传或重试转写。

独立 worker 执行真实 `esp_http_client_perform`，异步 EAGAIN 继续同一请求。同 session/generation/token 复用一个 client 和可复用 TLS 连接；新的 context、end、cancel、失败均由 worker 清理。即使 link 不再 ready、取消未能发送，也回收闲置 client。重定向关闭，CA/hostname/client certificate 配置保留，固定接收 24 字节回执，严格校验 HTTP 200、Content-Type、Content-Length、非 chunked 和全部回执字段。没有应用层自动重发。

1 秒 socket timeout 与 1.5 秒 elapsed 检查均依赖 SDK 返回；不保证 DNS/TLS/vendor 阻塞时的硬实时截止。当前只有外部 IP-ready 门控，**没有 session ACK 后再启动 AFE 的 ARMING 阶段**。8 槽在纯帧情况下约为 160ms，首轮 TLS 握手可能耗尽队列并触发撤销；真实无线吞吐与 heap/stack 待测。

## 协议与显式台架入口

精确布局见 `../../requirements/h14-firmware-protocol.json` 和 `main/network_core.h`。全部小端，版本 1、reserved=0：

| POST 路径 | 消息 | 范围 |
|---|---|---|
| `/device/session` | H14S，24B | 非零 session/gen，target 1600..16000，rate 16000 |
| `/device/frame` | H13F，20B + count×2 | 连续 sequence、1..320 样本、精确短尾 |
| `/device/end` | H14E，24B | 总帧数/总样本数，**intent=0** |
| `/device/cancel` | H14C，16B | 一次 best-effort 撤销，无重试保证 |

H14A 固定 24B：magic/version/kind/status/session/gen/sequence/sample_count 必须精确匹配。memory sink receipt 只表示本地队列接纳，远程接受仅由实际 worker ACK 推进；录音完成也不代表 end ACK 已到。随机 session 与 boot nonce 仅关联/操作门控，不是身份认证。

以下命令仅供以后明确授权、独立测试配置及已建立网络接口的台架，本批未执行：

```text
net_enable <boothex> I_USE_TEST_CONFIGURATION
net_capture <boothex> <mic1slot> <mic2slot> <reference_slot> 2237 I_MEASURED_SLOT_MAPPING I_USE_TEST_CONFIGURATION
status
cancel
```

当前配置下 `net_enable` 必须拒绝。三个槽须不同且属于 0..3；人工声明不等于实测认证。没有 Wi-Fi 建链/生产证书读取，未来接口使用 IP 事件或 task-context `h14_net_link_changed`。link ready 不自动恢复录音。网络 capture 不允许用 `framedump/afedump` 再导出或伪称 `NO_NETWORK`；须另开独立本地录音。

取消/静音撤销当前 generation；旧回包不能推进替换后的 context。已发字节不能撤回，best-effort cancel 不等于服务端已确认；应用自有缓冲清零不等于 DSP/FreeRTOS/TLS/allocator 安全擦除。PA 与原安全核保持，网络 end 不发起转写、上传工作台任务或 paid provider。

## 后台复现

需要已锁定的 H10 便携 ESP-IDF 6.0.1/Python/编译器。默认只读 `../H10-board/.tools`，也可通过进程环境 `H14_PORTABLE_TOOLS` 指向同一锁定目录；全局 PATH 不变。缺少 SDK 时先按 H10 已交付的准备入口获取，不能拿本包当离线完整安装器。

从项目目录 `hardware/jingjing-speaker` 执行 console-only 命令：

```powershell
python firmware/H14-network/prepare_dependencies.py
python firmware/H14-network/build_headless.py build
python verification/h14/firmware/run_host_tests.py
python verification/h14/firmware/review_transport_source.py
python verification/h14/firmware/collect_build_evidence.py
python verification/h14/firmware/finalize_firmware.py
```

`prepare_dependencies.py` 验证包内 lwIP override；缺失时按固定官方 commit 获取并逐 Git blob 校验，然后 reconfigure 和验证锁定 managed dependencies。所有新缓存/build/日志留在 H14；旧 SDK/version、Python 环境不写入。`build_headless.py` 仅允许 build/reconfigure/size，无 flash/monitor 入口。主机 GCC 可用进程环境 `H14_HOST_CC` 指定。

发布包保留应用/配置/锁、官方 lwIP 源码及许可证、依赖每文件哈希/官方 URL 和许可证、构建工件及证据；排除 `.tools/build/managed_components` 缓存。ESP-SR 等依赖完整保留在工作区，重建可能需要官方下载；并非离线全依赖包。组件许可证（含 Espressif 专用限制）不因封包而改变。

## 本批结果与下一步

最终构建 `20261206T202143Z` exit 0，2791 个构建输入前后及交付时一致；34 项构建/来源核对通过。四个实际 C 程序 242804 条断言通过；另外 10 条 transport 源码检查属于静态审查。C 生成的 2237 样本和取消流已交根代理做独立真实 loopback mTLS，结果另见 H14 auth 报告。以上计数不相加为设备测试数量。

下一批优先实现 session ACK 后的 ARMING 和直接覆盖真实 adapter 控制逻辑的可执行故障注入；随后在另行授权台架测量首次握手、持续发送、队列峰值、隐私取消延迟和 TLS/AFE 内存。物理槽序、时钟、AFE/AEC 效果、真实网络认证与生产证书生命周期仍未验。原 34 项和 8 个 MAN 编号保留。

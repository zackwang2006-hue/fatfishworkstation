# H12 本地语音链路模拟

这是一条已实际运行的两跳 loopback HTTP 链路：**合成 AFE 单声道数据 → 20ms 分帧 → H12 网关 → 真实 foundation 语音任务逻辑**。没有连接 ESP32 或运行 DSP；输入来自测试生成的 PCM，不是 H11 板上 AFE 的实时输出。

测试工作台使用真实 `VoiceStore`、`VoiceRuntime`、WAV/任务/回执校验器，但只创建 SQLite `:memory:` 数据库、测试注入身份和内存 fake provider。没有启动 `foundation/server.mjs`、读取真实配置/凭据、调用 ASR/TTS、写业务数据库或发送聊天。它不是正式 TLS 网关或认证方案。

## 执行入口

在仓库根目录运行现有 Node 24.21.0 与 Python：

```powershell
python hardware/jingjing-speaker/verification/h12/voice/run_checks.py
```

不需要安装包。测试创建两个 `127.0.0.1:0` HTTP 监听器，操作系统分配临时端口；拒绝其他目的地址和任意代理路径。每个用例在 `finally` 中关闭监听器、全部连接、过期定时器、runtime 和内存数据库。该入口实际进行了 TCP/HTTP 往返，不是把请求直接传给对象函数。

每次运行独立保存时间戳 TAP、JSON、源码快照和工作区相对 SHA。当前通过结果及交付文件由 `verification/h12/voice/delivery-manifest.json` 指定；旧运行不会覆盖。

## 模块和数据边界

| 模块 | 行为 |
|---|---|
| `device-client.mjs` | 接收可变长度的合成 PCM16LE mono 块，串行发送；每个输入块最多 4096 样本，等待回执期间拒绝重入。 |
| `gateway.mjs` | 将测试连接映射到固定身份，检查会话/代次/录音ID/序号；仅明确转写意图才发出固定任务的 create → upload → start。 |
| `memory-workbench.mjs` | 测试专用 HTTP4 端点外壳，调用现有 foundation 任务/运行时；fake provider 只返回明确标注的合成文本。 |
| `transport.mjs` | 固定 loopback 地址、Host 校验、请求/响应字节上限、5 秒传输超时和连接关闭。 |

普通帧是 320 样本、640 B。末尾不足 320 样本时发送显式 `tail:true` 和准确 `sample_count`，不补零、不丢样；整帧倍数不发空尾帧。短尾后不允许再发帧。停止时总样本数和帧数必须完全匹配。WAV 保留精确样本数，显示毫秒按真实合同向上取整。

AFE 分帧待发缓冲固定 640 B，输入副本最多 8192 B；网关每录音最多 960000 样本/1920000 B，测试连接最多两个。单帧 JSON 请求最多 4096 B，响应最多 128 KiB；WAV 受 foundation 2 MiB 上限约束。组 WAV、HTTP 和 runtime 上传阶段存在有界副本，不能把 640 B 宣称为整条链路总内存。任务元数据/事件是有限测试运行的证据，不是生产常驻服务的留存策略。

录音到 60 秒后，每次输入/停止都会检查；另有 1 秒周期 sweep，在没有后续请求时也撤销并清本模块 PCM。测试通过注入时钟并直接调用同一 sweep 验证静默过期，不实际等待一分钟，也不声称硬实时截止。

## 取消、断连和身份

- 测试注入的连接标识不是实际证书或凭据。身份由测试映射取得，正文不能改写 server/device/epoch/credential revision；新身份不能继承旧任务。
- 重复、缺失和乱序的当前帧会废弃录音；旧 session/generation 的帧只拒绝，不取消新录音。
- 取消先撤销本地代次和待发缓存，再尽力发送后端 cancel。create 尚未落地时首个 cancel 可返回未找到；原 create 返回后使用同一 cancel ID 再撤销，仍不发 start。
- create/upload/start 的每次等待后都重新检查会话。重连新会话只允许 GET 原任务，不能继续旧上传、重新 start 或自动新建任务。
- 已经发出的 start 不能靠本地撤销“收回”。测试分别覆盖执行前取消、provider 晚返回，以及实际 start 回执 socket 丢失；未知结果只查询，provider 不会因客户端重试再次调用。
- 已完成任务不会被迟到 cancel 改写为取消。文本只作为查询结果返回，没有自动聊天、业务动作或播放。

HTTP 使用逐请求连接关闭，因此普通 TCP 连接结束不代表设备离线。测试中的 `/disconnect` 是显式逻辑掉线事件；另有真正的后端响应 socket 中断测试和静默录制过期测试，三者没有混为一种已认证设备断连机制。

## 当前结果和下一步

最终 32/32 测试通过，62 个临时监听器在用例结束时关闭；8 次 provider 调用全部为合成替身。已真实比对可变块/尾帧生成的 WAV 字节及 SHA，测试输入还实际走过 3000 帧的 60 秒样本上限。

未验证：真实 TLS、配对、设备身份/授权、实际板上 AFE、真实联网 ASR/TTS、语音质量、时延、功耗和 DSP 清理。应用自有缓冲会清零，但不声称 Node、HTTP、SQLite 或操作系统副本可法证擦除。

下一批先独立实现设备专用授权与可信 TLS 配对，再在明确授权的台架接入实际 AFE mono。当前测试模块不应直接改名作为生产网关部署。H11、原 PCB/固件历史、34 项验收编号与 8 个 MAN 编号未改。

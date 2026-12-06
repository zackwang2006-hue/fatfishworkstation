# H10 设备—工作台离线协议样例

本目录是可执行的主机端协议提案，不是 ESP32 网络固件。它直接复用当前工作台的 WAV、语音任务及回执校验器，生成请求计划并检查模拟回复；不发送网络请求，不读取密钥，不调用 ASR/TTS，不创建业务记录。

从 `C:/FatFishWorkstation` 运行：

```powershell
node --test hardware/jingjing-speaker/verification/h10/protocol/offline-adapter.test.mjs
& hardware/jingjing-speaker/.venv/Scripts/python.exe -X utf8 hardware/jingjing-speaker/verification/h10/protocol/run_checks.py
```

第二条另存带时间戳的 TAP、源文件 SHA256 及结果，不覆盖旧证据。交付时实测 Node v24.21.0；当前结果以交付清单绑定的报告为准。历史初版及审查问题保存在 `verification/h10/protocol/history` 和 `review`。

## 接口对应关系

| 设备侧动作 | 已存在的工作台 HTTP 接口 | 放行条件 |
|---|---|---|
| 创建语音任务 | `POST /v1/voice/tasks` | 明确确认转写；固定 task、provider、四个互不相同的 request ID |
| 上传音频 | `PUT /v1/voice/tasks/{id}/audio?epoch=...&request_id=...` | create 回执和该任务 awaiting_upload 快照均已确认 |
| 启动转写 | `POST /v1/voice/tasks/{id}/start` | upload 回执及当前 ready 快照；每个本地操作仅产生一次请求计划 |
| 取消 | `POST /v1/voice/tasks/{id}/cancel` | 本地先停止并清空自己持有的音频 |
| 查询状态 | `GET /v1/voice/tasks/{id}?epoch=...` | 只接受当前 owner、会话代次及 task 的快照 |

请求使用 `X-Jingjing-Protocol: 4`。`start` 是可能调用付费服务的边界；生成计划并不表示它已执行。不可变回执只证明请求被受理，不能当作最新任务状态。断线后只允许查询；不会自动重发 create、upload 或 start。超时也不自动重试。

## 音频与硬件边界

输入是**已经处理为单声道**的 16 kHz、16-bit little-endian PCM。此样例每帧 20 ms / 640 字节；这不是 ADC DMA 或 AFE 的强制块长。ESP32 板级固件的原始四槽数据不能直接传入。左右麦克风、参考槽映射、AEC/AFE 和单声道选择仍需单独实现与实测。

录音顺序号从 0 连续递增；属于当前录音的丢帧、重复或格式错误会放弃该录音，旧会话/旧录音的迟到帧仅拒绝，不得清空新录音。允许 100 ms 至 60 s，生成规范 44 字节 WAV 头，最终由真实后端校验器再次检查。硬静音默认为未放行；调用方必须在硬件稳定后显式提供可信的 `mic_run` 状态，重复的 true 观察保持幂等。静音、复位和重连后不复用旧的放行观察。时钟必须单调，`tick()` 必须由调用方定期驱动；样例本身不创建定时器。任务已终结或已有本地停止原因时，不再改标为超时。

取消、静音、断线和超时会清零本对象拥有的 PCM/WAV Buffer。已交给传输层的请求副本需要调用方 `disposeRequest(plan)` 清零。本行为不声称能清除操作系统、转储、第三方库及网络栈中的全部副本。

## 身份、快照和未实现部分

owner 由 `server_id/device_id/epoch/credential_revision` 组成，会话另带 `session_id/generation`。这些字段是**绑定条件，不是身份认证**。未来传输层必须经可信配对取得身份、校验证书并注入 owner Bearer；本样例不存储凭据，不提供一个假定存在的配对接口。

当前 foundation 服务限制 Host 为本机 localhost/127.0.0.1。因此不能把现有 URL 直接填入 ESP32 就宣称联网完成。设备网关、TLS、设备凭据生命周期、断线恢复、明确转写授权的设备交互仍未实现，工作台生产代码没有因此修改。

快照必须匹配 owner、任务、音频 SHA/长度、provider 和 language。旧版本忽略，同版本必须全字段相同，新版本不得回退状态。取消与完成竞态保留真实后端终态，不伪造 cancelled。更换 owner/epoch/凭据版本后旧任务不再复用。

当前后端没有此项目的 TTS 播放接口；`playbackRequest()` 明确返回 `TTS_NOT_IMPLEMENTED`。转写完成不自动写聊天、日程、业务记录或发声。本目录通过只表示离线状态机与当前校验合同相容，不能替代 ESP32 编译、板上时钟/音频采集、真实服务端认证或网络验收。

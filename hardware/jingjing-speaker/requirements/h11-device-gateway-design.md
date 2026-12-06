# H11 设备到工作台的接入边界

本批确定下一阶段的接口分工，**没有启动网关、生成真实凭据、注册设备或修改工作台生产代码**。已实现部分是 H11 板上 AFE 工程、本地捕获转 WAV，以及 H10 离线任务状态机；下面的 TLS/配对/在线转写部分仍是待实现设计。

```mermaid
flowchart LR
 A[H1G 四槽 ADC] --> B[H11 显式槽序声明与 AFE]
 B --> C[本地单声道捕获 / 显式导出]
 B -.待实现.-> D[设备专用 TLS 接入]
 D -.待实现.-> E[工作台本机语音网关]
 E -.HTTP4 现有接口.-> F[127.0.0.1 foundation voice1]
 F --> G[明确 start 后才调用配置的 ASR]
```

## 已存在的约束

| 真实代码 | 当前事实 | 对设备接入的影响 |
|---|---|---|
| `foundation/server.mjs` | 进程监听127.0.0.1，校验Host；业务路由要求Bearer和HTTP4。 | 不把开发服务改成0.0.0.0直接供音箱访问。设备需要独立网关入口。 |
| `foundation/store.mjs` | 只有owner/agent角色；`issueDevice`是内部发证方法，不是HTTP配对API。凭据有到期和吊销检查。 | 不能虚构现成 `/pair` 接口，或把agent角色当成已有语音专用权限。 |
| `foundation/voice-store.mjs` | voice任务要求owner，绑定原device_id和epoch。 | 一台音箱必须对应独立后端身份，网关不能让所有音箱共用一个device_id后再靠可改的请求字段区分。 |
| `foundation/contracts/voice-protocol.md` | 规范PCM16LE/16kHz/mono WAV；100ms..60s；仅start可能调用付费服务；重连只查询。 | AFE输出需要组包与明确转写意图。取消不等服务端返回，旧任务不自动重发。 |

这些是本轮读到的实际代码，最终来源 SHA 由 H11 音频/接口交付清单绑定，不把独立修改过的后端强行回退到历史版本。

## 拟采用的连接与配对方案

选择“设备主动连入独立语音网关，网关通过loopback访问现有后端”。网关不是任意HTTP代理，只映射语音state/create/upload/start/get/cancel等已审核操作，固定本机后端地址；拒绝设备提供URL、命令、聊天/业务写入或自选owner字段。

设备到网关采用独立设备证书的双向TLS。首次配置通过操作者控制的USB连接绑定设备公钥与网关身份，由工作台受信本地配置入口确认；不得把控制台的`boothex`或槽序声明当配对凭据。这套配置入口、证书签发和恢复流程尚未实现。ESP-TLS可配置CA校验及客户端证书/私钥；应保留服务端证书与主机名校验，不使用跳过验证模式。该库能力支持此设计选择，不代表本批已建立TLS连接。[ESP-IDF 6.0.1 ESP-TLS](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-reference/protocols/esp_tls.html)

网关维护“设备公钥指纹→独立后端device_id、epoch、凭据版本”的受信映射。后端Bearer仅留在工作台，不下发ESP32。Windows端拟采用当前用户范围DPAPI封装并禁用交互提示；不能误用允许同机其他用户解密的机器范围标志。这是存储方案，当前没有调用DPAPI或读取任何真实密钥。[Microsoft CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

正式部署前还需增加语音专用后端授权范围或等价隔离。目前owner凭据权限广，网关路由白名单不能改变它在后端拥有的权限。证书时间校验、到期续签、吊销、设备丢失、备份恢复后的epoch变化与重新配置都属于上线门槛；不通过关闭验证来解决设备无可信时间的问题。

## 数据与状态责任

| 阶段 | 执行者 | 必须保留的约束 |
|---|---|---|
| 采集 | ESP32 | 原四槽→声明后的三槽MMR→真实AFE。静音/取消撤销当前generation；旧feed/fetch结果不能进入新捕获。PA默认关闭。 |
| 分帧 | 设备传输适配器，待实现 | AFE块长由API取得；不要假定等于网络20ms。以有界缓冲重组为16kHz单声道，帧号连续。禁止把RAW4或参考槽直接标mono。 |
| 建立会话 | 网关，待实现 | 从已认证连接取得设备身份；绑定server_id、device_id、epoch、credential_revision、session_id与generation。消息正文无权改写这些身份。 |
| 接收与停录 | 网关，待实现 | 640B/20ms是H10传输提案；当前状态机只接受完整帧。若末帧不足，不静默补零或丢样本，需在接口实现时明定尾帧扩展并重测合同。最大60秒；重复/丢失当前帧放弃该次，旧会话帧只拒绝。 |
| 转写 | 工作台任务适配器 | 明确转写意图才创建固定task及四个request ID；create回执+awaiting_upload才上传，upload回执+ready快照才start。回执不是任务终态。 |
| 取消与断连 | 设备和网关分别执行 | 先本地停止/撤销/清本模块自有缓冲，再尝试服务端cancel；断连不重建付费任务。恢复同身份只GET旧任务；身份/epoch改变则丢弃旧上下文。 |
| 结果 | 工作台 | completed文本只展示/进入草稿，不自动发送聊天或创建业务记录。当前没有设备TTS接口，转写完成也不构成播放授权。 |

H11的串口hex日志是人工台架导出格式，未提供网络认证、帧序号或传输完整性证明。`capture-wav.mjs`只校验日志结构、字节数和WAV格式并记录SHA；不能把其成功结果直接用作网络会话授权。

## 下一阶段验收门槛

先用本地合成音频和替身传输验证身份切换、旧回包、乱序/重复、半帧、取消竞态和缓存上限，再集成真实TLS。必须能证明错误证书/吊销身份无权采纳或上传、旧generation不能影响新录音、unknown start outcome不重付费、完成态不被迟到cancel或timeout重写。后端新增权限要配合真实权限隔离测试，而不只检查字段形状。

只有这些实现和独立验证完成后，才进入明确配置的真实服务验收。本批未给出ASR准确率、AEC抑制量、唤醒率或首包延迟的实测值。

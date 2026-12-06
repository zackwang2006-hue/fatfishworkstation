# 鲸鲸工作台：0.6C 人格、记忆与本地声明 Skills

当前版本为0.7.0-alpha.1，HTTP业务协议4、schema10、chat能力2、agent能力3、memory能力1、voice能力1。新增独立服务器ASR、三步付费边界与有界PCM WAV语音转写；保留完整墓碑审核后的原ID恢复、账单导入单行纠错及版本化撤销，Agent身份绑定与跨聊天/记忆/Skills取消竞态守卫；保留受控工具循环、来源记录和独立确认审计；旧日程、图文、人生地图、成就、账单、命令重放与离线同步继续回归。真实模型理解评分、专用Codex账号生成、S23及公网部署仍待单独验收，合成测试不替代这些条件。

本批新增独立 `/v1/memory` 同步与 owner 设置/纠错/删除/任务重试；来源只取用户原话，以全文 SHA-256 和 Unicode 码点跨度核对。纠错/删除锁定事实键并推进历史上下文 cutoff：之前聊天仍可查看，但不再自动提供给模型，其他有效记忆保留。在途结果按 generation 拒绝；旧来源不回填，重启不自动重付费。自动抽取单任务串行、有界且失败/用量可见；真实模型语义召回、别名防复活评分仍未完成。

固定原创人格与两个本地声明 Skill 由服务端加载，客户端仅见安全元数据。Skill 默认关闭，`run_skill_tool` 每次核验启用状态、版本、SHA 和工具白名单后委托原 Agent 工具，业务变更仍须原确认流程；不下载或执行包代码。普通基础工具不因 Skill 停用而消失。schema7→8增加4张记忆表及独立序列；备份保留记忆/抑制/任务/设置，恢复后暂停抽取、撤销旧凭据并改变 epoch。契约和10有效/20无效黄金样例见 `contracts/memory-protocol.md`、`contracts/memory.mjs`、`contracts/memory-fixtures.json`。

聊天消息格式保持0.6A，新增独立`/v1/agent/changes`完整快照同步。模型仅可读取、提取用户明确提供的URL/附件、准备账单解析草稿及提出变更，不能调用确认/撤销。用户检查完整前后内容、来源和账单不可变修订后，提交绑定proposal version/review_hash的决定。原业务事务、版本冲突与72小时撤销继续负责实际写入。Agent拥有的底层草案或账单批次不能绕过Agent审核从旧确认接口提交。

契约见[Agent协议](contracts/agent-protocol.md)和[共享验证器](contracts/agent.mjs)，黄金样例为10有效/20无效实体。13个工具定义与完整记录示例见`agent-tools.mjs`。每次运行最多8轮/12次工具调用，工具超时20秒，单次上下文512KiB；原聊天40条/256KiB初始上下文、180秒和64KiB回复限制继续生效。源材料是资料，不能扩大权限。缺日期/账户/金额等信息应留待核对，绝不自动确认。

schema6→7仅添加3张Agent表和`agent_sequence`，保持旧业务、聊天、命令、epoch及凭据。备份包含全部新表和附件；恢复更换epoch、撤销设备凭据并使旧待确认Agent草案过期。已提交业务命令即使确认回执或审计写入丢失，也按固定command_id恢复真实结果；重启不自动执行未提交决定、重跑工具或重新付费。模型配置、密钥和Codex认证不在普通数据库/附件备份中。

以下保留历次业务实现说明；0.5账单支持原文件留存、异步解析、不可变修订预览、人工核对、整批确认、72小时原子撤销、账户/现金条目、本人互转与跨月部分退款。共享契约见`contracts/bill-protocol.md`，9有效/22无效记录及100条经济事件样本见`contracts/bill-fixtures.json`。银行模板仍未通过真实导出验证。

## 已实现

- Node.js 24 + 内置SQLite，schema8/WAL事务。v1/v2补齐payload列；v4→5只增加独立账单表、索引与账单修订计数，不改既有记录、epoch、命令指纹或回执。迁移失败整批回滚；实际升级前需一致性备份。CSV/TSV主解析为JS；XLS/XLSX/文本PDF依赖 `billing-parser-requirements.txt` 中Python库。
- 原始流水与经济事件分离；20MiB附件/最多50000行。来源交易号或文件哈希+行标识的强重复在整批确认前再校验，人工切换create不能绕过。银行卡代付、互转、退款、未知字段留待核对；相同日期/金额仅给候选。已排除的原行重导保持排除。
- 导入页/结果页每页≤200行且≤512KiB；完整修订hash与全局账单修订绑定。紧凑回执不内嵌50000记录，结果按命令固定分页；发生冲突或故障不能半入账。撤销检查整个批次及账户/关联账目版本，其他批次已引用的原账不误删。
- 金额为整数最小币种单位，币种分别统计；消费+手续费-实际退款为净支出，互转不算收入或消费。不知道期初余额，因此不声称提供钱包/银行卡余额或净资产。
- 全部业务HTTP统一协议4，旧协议1/2/3读取、上传、确认和撤销均426；公共health/capabilities仍可发现兼容要求。人生树操作按最终事务检查父节点、唯一根与环；常规关联允许环，不混为父子边。
- 子树预览返回完整成员/版本，确认时重新核对集合；并发加入/移入/修改使旧确认成为持久冲突。归档不物删资料，恢复只取原归档组且不限原72小时；本次操作可72小时撤销。预览/回执/分支撤销限制3MiB，超限拒绝并提示选择更小分支。
- 本地管理员创建设备，30 天令牌只保存摘要到数据库；撤销即时生效。owner 负责手动编辑与确认，agent 只读和提交草案，不能确认自己提出的操作。
- 手动编辑可直接提交；AI 批量操作须生成草案，用户确认后在一个事务中执行。草案 30 分钟过期；取消不写业务数据。
- 命令编号、内容和数据库 epoch 绑定；重复提交不重复执行，改内容必须换编号。冲突回执也保留，不能用旧编号偷换新操作。
- 版本检查、删除墓碑、变更游标、冲突双方留存。72 小时以内（含边界）可撤销；后续已有修改时拒绝覆盖。撤销产生新版本。
- 客户端待同步队列、服务端状态缓存分别持久化。网络失败可重试；不清空待同步数据；冲突需明确解决。缓存的实体和游标一起保存。
- 带 SHA-256 清单的数据库备份和恢复到新库；恢复后撤销旧会话、更换 epoch、取消待确认草案。旧缓存和离线命令不会静默写进恢复后的分支。
- 最大 20 MiB 原始附件上传、SHA-256 去重与校验、认证下载、中断后完整重试。文件上传不等于业务关联；日程/笔记等关联仍须版本化命令和 AI 确认。
- `jobs.mjs` 持久任务队列支持去重、定时领取、租约、有限重试和过期执行者拦截。它是至少一次执行模型，实际外部操作必须按 job.id 去重。恢复后待执行任务暂停为失败待复核；尚未连接 QQ 或系统通知执行器。
- 日程包含主活动、报名截止/截止/里程碑、完成状态、地点、来源和明确配置的提前提醒；支持每日/每周重复与单次取消、完成、改期。服务端派生时间线和提醒计划；不在此阶段执行 AI 任务拆解或自动猜测时间。
- 笔记保存完整结构化图文及内容版本，普通关联保存独立版本与删除墓碑；两者复用手动命令、AI 提案、确认、冲突、72 小时撤销和增量同步。图片及关联依赖在提交事务的最终状态统一检查。

## 运行与验证

要求 Node.js 24 或更高。在本目录执行：

```powershell
node manage.mjs device 'Windows 开发设备' owner
node manage.mjs device '鲸鲸 agent' agent
npm start
```

服务默认只监听 `http://127.0.0.1:4180`。`/health` 返回 `{"status":"ok","service":"jingjing","schema":10,"version":"0.7.0-alpha.1","protocol_version":4,"min_protocol_version":4}`，启动器可据此识别旧服务。本地凭据写入忽略跟踪的 `data/owner.credentials.local.json` 和 `data/agent.credentials.local.json`，不会打印。不要把 owner 凭据交给模型、QQ 消息或 HTML 壁纸。文件权限依赖 Windows 当前账户目录权限；这不是已完成的系统密钥库集成。

```powershell
npm test
npm run verify
node scripts/build-contract.mjs
```

`verify` 运行全部旧业务、账单50000行、聊天、受控Agent/来源/提供方/基准校验、记忆/人格/Skills与迁移恢复，以及20轮本机HTTP→文件缓存与恢复演练，输出 `evidence/0.7.0-alpha.1/tests.tap` 和 `verification.json`。源码指纹包含mjs/json/py/sha256文件，覆盖Python解析助手和固定基准摘要。准确用例数量及本机时延以该JSON为准；旧版本证据目录保持历史原样。中间失败及修复范围见该版本README。

## 0.3C 共享编辑语义

[编辑规则](contracts/rich-editor-protocol.md) 定义按块/run编辑、安全纯文字粘贴、完整预览、图片依赖、搜索和关系显示规则。`contracts/rich-editor-fixtures.json` 的20份样例均含所有块、全部格式字段、空段、中文/emoji、HTML字面量和同一PNG的重复引用；PNG附完整base64与SHA-256。执行 `node scripts/build-rich-fixtures.mjs` 可确定性重建。

`contracts/rich-editor.mjs` 提供本机空标题payload校验、正文搜索文本、去重图片依赖和活动关系可见性的纯函数。客户端可使用等价原生实现。网络命令仍使用既有record验证与不可变ID；客户端在prepare新命令前等待依赖上传，具体本地状态、上传scope/epoch保护和错误呈现需由原生端另外验收。

原记录恢复单独使用 `POST /v1/records/{id}/restore`，严格提交已展示的epoch/command_id/base_version，不接受替换正文。它恢复墓碑原ID与完整图文，支持其他设备删除及超过三天的删除记录；恢复操作本身可在72小时内撤销。版本冲突持久化，依赖错误整笔回滚；客户端需保存原请求以处理离线和响应丢失。没有新增sync mutation action，也没有放宽旧update写入墓碑的限制。

## 0.3B 本地草稿

API、事务顺序、原命令归档、冲突和纯文本编辑边界见 [草稿协议](contracts/draft-protocol.md)。`contracts/draft.mjs` 不执行 I/O；应用必须先原子落盘 inflight，再发送原命令，ack 必须读取最新草稿并只确认对应修订。0.4将传输协议提升为3、服务端schema提升为4；草稿状态版本仍1，不另建服务端草稿写入流。复杂富文本保留原完整 payload；简单文本编辑器不能覆盖其正文。

## 协议

以 `contracts/openapi.json` 为 HTTP 契约，`contracts/record.mjs` 为公共记录验证规则，`contracts/event.mjs` 为日程验证与展开规则。人生地图/成就约束及分支接口见life-protocol.md；账单见bill-protocol.md；聊天及Agent的附加能力/端点分别见chat-protocol.md和agent-protocol.md。设备身份由认证会话确定，不能用 JSON 中的 actor/device_id 声明替代。

`GET /health` 与 `GET /v1/capabilities` 无需认证或协议头，但仍检查 Host/Origin。其余 `/v1` 请求先验证设备身份，再要求精确的 `X-Jingjing-Protocol: 4`，缺少或不支持时返回 HTTP 426 / `CLIENT_UPGRADE_REQUIRED` 与 `details.required_protocol=4`；包括附件、提案、冲突和撤销。不会让旧客户端读取后丢掉新字段，也不会让旧端修改或确认新内容。JSON 请求整体仍限1MiB；账单50000行通过附件→独立修订分页→紧凑确认实现，普通提案仍≤50条。

| 接口 | 用途与权限 |
| --- | --- |
| `GET /v1/capabilities` | 公共协议与 basic/event/note/relation/life_node/achievement 内容版本发现；无需认证 |
| `GET /v1/records` | 已同步的存活记录，日程含完整 event；owner/agent |
| `POST /v1/records` | 手动提交单条命令；owner |
| `GET /v1/life-nodes/{id}/branch?action=archive或restore` | 完整子树/原归档组预览，owner，最多3MiB |
| `POST /v1/life-nodes/{id}/archive或restore-branch` | 明确确认后的版本化原子归档/恢复，owner |
| `POST /v1/records/{id}/restore` | 按所见墓碑版本恢复原ID与完整内容；owner；原删除不限三天，恢复操作可72小时撤销 |
| `GET/POST /v1/proposals` | 分页查看/创建 AI 草案；owner/agent |
| `POST /v1/proposals/{id}/decision` | confirm/cancel；owner |
| `POST /v1/commands/{id}/undo` | 三天内撤销；owner |
| `POST /v1/sync/push` | 最多 100 条；每条独立事务与结果；owner |
| `GET /v1/sync/pull` | epoch/cursor 分页增量；owner/agent |
| `GET /v1/conflicts` | 查看原命令与冲突时服务端版本；owner |
| `GET /v1/devices`、`POST /v1/devices/{id}/revoke` | 设备列表/撤销；owner |
| `GET /v1/attachments` | 附件状态与元数据；owner/agent |
| `PUT /v1/attachments/{sha256}?filename=...&epoch=...` | 原始字节与原 MIME；owner，最大 20 MiB |
| `GET /v1/attachments/{sha256}/content` | 校验后下载，强制 attachment 与 nosniff；owner/agent |
| `GET /v1/events?from=...&to=...` | 派生活动与关键节点时间线；owner/agent |
| `GET /v1/reminders/plan?from=...&to=...` | 按触发时间筛选提醒计划；owner/agent，不实际发通知 |

## 0.3A 完整记录和关联

旧 payload 保持 `{title,event?}`，不补 type 或内容版本。新笔记为 `{title,type:'note',content_version:1,content:{blocks:[...]}}`；新关联为 `{title,type:'relation',content_version:1,content:{source_id,target:{kind:'record'|'attachment',id},relation:'reference'}}`。服务端记录在 payload 基础上增加 id/version/deleted/updated_at，不嵌套第二份 payload。更新必须包含完整内容，typed 类型固定，不能互转或退回旧标题记录；本批也不支持 legacy 与 typed 的转换。原有 basic→event 及其撤销保留。

笔记块支持段落、引用、标题、列表项与图片，文字样式显式保存粗体、颜色、字号和 HTTP(S) 链接；图片只存附件 SHA-256 与说明，不保存本地路径或任意 HTML。块 ID 唯一；最多 1000 块、10000 个文字片段、200000 个 UTF-16 文字/说明单位，以及 512 KiB 序列化 UTF-8 内容。具体字段和跨平台样例见 `contracts/record-fixtures.json`。图片引用必须有 complete 的附件元数据；上传失败/尚未完成时正文不能提交成功。

关联是普通有向引用，允许 A→B→A，不承担树的父子规则。源记录和记录目标必须存在、未删除且不是关联；禁止自指和重复存活边。附件目标必须完整上传。关系可以在同一提案中先于端点列出，确认时按整个事务的最终状态校验；任一依赖无效则全部回滚。

删除端点不级联删除关联或附件，list/pull 保留关联原记录，界面按端点状态派生可见性。单独删除关联后再恢复端点，也不会复活该关联。撤销笔记/关联时既检查自身版本，又检查恢复后依赖；依赖缺失、已有重复边或后来修改都会拒绝，不能部分恢复。解除图片引用或删除笔记不物理清除文件，本批没有附件垃圾回收。带清单的 bundle 备份仍包含完整附件；数据库单独备份不包含原文件。

业务错误包括 `RECORD_TYPE_CHANGE_FORBIDDEN`、`ATTACHMENT_REFERENCE_UNAVAILABLE`、`RELATION_ENDPOINT_UNAVAILABLE`、`RELATION_SELF_REFERENCE` 和 `RELATION_DUPLICATE`；未知内容版本/类型分别返回 `CONTENT_VERSION_UNSUPPORTED` / `RECORD_TYPE_UNSUPPORTED`。依赖错误不会发布记录、回执或游标。共享缓存整页验证后才持久化，不能跳过不认识的内容继续推进游标；队列保留原命令，不在升级中补字段或改写旧指纹。

## 大内容分页

`GET /v1/sync/pull` 保持 `{epoch,cursor,has_more,changes}`，每页除条数 limit 外还有 1 MiB 的实际 UTF-8 JSON 字节预算，包含 envelope、逗号和游标数字。完整记录不拆分；合法记录至少能返回一条。即使实际条数不足 limit，也必须依据 has_more 继续拉取，不能自行认定末页。

`GET /v1/proposals?cursor=0&limit=100` 返回 `{epoch,cursor,has_more,proposals}`，按 SQLite rowid 递增分页；本表不物理删除。后续 cursor>0 必须带 epoch，越界/恢复分支错误与 sync/pull 一致。普通草案页同样不超过 1 MiB，单条草案包含完整 mutations 和 result 时可单独返回至 3 MiB；更大时明确返回 413 / `PROPOSAL_RESPONSE_TOO_LARGE`，不截正文、不跳过该行。客户端 JSON 响应读取器应允许至少 3 MiB（推荐 4 MiB 上限）。

草案游标只用于一轮列表遍历，不是状态变更的增量游标。每次刷新都从 cursor=0 完整拉取到 has_more=false；状态更新不改变 rowid。客户端应先暂存新列表，整轮成功后再替换旧列表，避免第二页失败时丢掉原来的待确认草案。后端内部 `proposals(actor)` 保留旧完整列表方法，仅 HTTP 使用分页。

首次拉取获取 epoch；创建命令时固定保存 epoch，之后不能用新 epoch 自动替换旧命令。所有业务写入携带 epoch，手动命令形如：

```json
{"epoch":"首次拉取得到的 epoch","command_id":"独立命令编号","entity_id":"记录编号","base_version":0,"action":"create","payload":{"title":"示例"}}
```

push 请求为 `{"commands":[...]}`，每条命令保留自身 epoch。已确认原操作后来被撤销，再发旧命令只返回历史回执及 `undone:true`，不会重新执行；当前状态以 pull 为准。发生版本冲突后保留原记录，通过新命令明确处理。恢复导致 `SYNC_RESET_REQUIRED` 时保留旧缓存和队列，先重新配对，再明确重置服务端缓存、全量拉取；旧离线操作逐条核对后才生成新命令。

离线队列承载手动标题记录与完整日程操作，保留 event 的所有字段。草案确认、取消和撤销使用在线命令接口；各端叠加显示、存储适配器与迁移状态以 apps 下各自 README 为准。本目录的文件适配器用于公共同步库验证。

基础 `push` 和 `OfflineQueue` 将每条命令视为独立命令。同一实体连续离线编辑的依赖由客户端维护：不能因前序冲突后的版本号碰巧吻合而提交后续编辑。Windows 开发壳提供前序冲突阻断与明确重建；Android 开发壳当前限制每个实体只能有一条尚未处理的写入。各端具体入口以其 README 为准。

## 日程契约与当前边界

`Command.payload` 为 `{title,event?}`，`Record` 保留顶层 `title` 并增加可选 `event`。没有 event 的旧记录维持原行为；已有 event 的记录更新时必须提交完整 event，旧客户端仅提交标题会收到 `EVENT_PAYLOAD_REQUIRED`。删除保留 event 墓碑，撤销恢复全部字段并生成新版本；将旧标题记录转换为日程后撤销，会恢复原来的纯标题记录。

event 的全部字段都必须明确提供：`start_at`、`end_at`、`timezone`、`all_day`、`description`、`location`、`source_url`、`completed`、`reminder_minutes`、`checkpoints`、`recurrence`、`exceptions`。时间为 UTC 毫秒整数；`timezone` 固定 `Asia/Shanghai`，本版按固定 UTC+08 北京时间计算，不处理历史夏令时与其他时区。可以只填写已知关键节点并将主活动起止时间置 null；至少要有主活动开始时间或一个关键节点，不能猜补未知时间。非空结束时间必须晚于开始时间。source_url 为空或不含账号密码的 HTTP(S) 链接。

关键节点包含 `{id,title,at,kind,completed,reminder_minutes}`，kind 为 `registration_deadline`、`deadline` 或 `milestone`。节点 id 在活动内唯一。提醒分钟由客户端显式配置，空数组表示关闭；建议活动默认 `[1440,60]`，截止类默认 `[4320,1440]`，服务端不会暗中填默认值。全天开始/结束需北京时间零点，结束时间按区间右边界处理；**全天主活动提醒以当天 09:00 为锚点再减提前分钟，关键节点始终使用其明确 at**。

重复规则仅支持 `{frequency:'daily'|'weekly',interval:1..365,until:number|null}`。必须有主活动开始时间，until 按原计划实例时间 `occurrence_at <= until` 包含边界，不自动扩展到当天结束。例外以原计划 occurrence_at 定位，字段为 `{occurrence_at,cancelled,completed,start_at,end_at}`；null 开始继承原实例时间，null 结束继承原活动时长并相对改期后的开始计算，原结束未知则仍为空。改期会把关键节点按相对原活动开始的偏移一并移动。取消只排除该实例；单次完成通过例外的 completed 表示；event.completed 表示整个活动/系列完成。checkpoint.completed 属于系列字段，本版不支持只完成某个重复实例里的一个节点。

纯 JS 共享 API 无 Node 依赖，可由两端复用或按 [跨平台样例](contracts/event-fixtures.json) 实现一致行为：

```js
import { validateEvent, expandEvents, planReminders } from './contracts/event.mjs';
const timeline = expandEvents(records, { from, to, limit: 2000, includeCompleted: true });
const alarms = planReminders(records, { from, to, limit: 5000, epoch });
```

查询使用半开区间 `[from,to)`，最长 366 天；超出数量上限会明确报错，不静默截断。时间线包含与窗口相交的活动区间，节点按 at 筛选。`expandEvents` 返回 `entity_id/version/title/event_title/kind/at/start_at/end_at/occurrence_at/checkpoint_id/timezone/all_day/description/location/source_url/completed/reminder_minutes`；另有稳定 id。非重复活动 occurrence_at 为 null。取消与删除项不进入时间线；完成项默认可见。

`planReminders` 返回 `id/epoch/entity_id/version/title/event_title/kind/occurrence_at/checkpoint_id/timezone/all_day/target_at/fire_at/minutes`，按 fire_at 查询并排除完成、取消和删除项。提醒 id 为 `JSON.stringify([epoch,entity_id,occurrence_at,checkpoint_id,minutes,target_at])`，不包含标题和版本，避免只改标题后重复投递。客户端每次同步、编辑、完成、改期或删除后都应替换整个待投递计划，投递前校验当前版本，并单独持久保存已投递 id；不得在旧计划上只追加新提醒。服务端目前只派生计划，未接通实际通知发送器、QQ 或 AI 链接提取。

`tests/events.test.mjs` 验证迁移回滚、跨版本兼容、CRUD/关键节点、批确认与撤销冲突、完整同步和恢复；`tests/event-schema.test.mjs` 验证时区、重复例外、全天提醒、半开范围与 7 组跨平台样例。这些是代码与本机 HTTP 验证，不等于真实后台通知和设备省电模式验收。

## 备份与恢复

```powershell
node manage.mjs backup-bundle data/backups/first
node manage.mjs restore-bundle data/backups/first data/restored
```

备份包包含数据库快照、快照引用的完整附件和 `manifest.json` 校验清单，排除未完成上传。命令拒绝覆盖已有目标。恢复到全新目录后验证 `integrity_check`、元数据集合与所有附件哈希，并撤销旧会话；先在隔离环境核对，再由管理员把 `JINGJING_DB` 指向新目录的 `jingjing.sqlite` 启动新库。原库保留。失败恢复留下 `.restore-incomplete` 标记，服务拒绝启动该目录。`JINGJING_PORT` 可改本机端口。重新配对可使用 `node manage.mjs device '新设备' owner owner2` 创建另一个本地凭据文件，避免覆盖旧文件。

恢复不是历史的无痕延续：备份时间之后尚未保存的数据需要另行核对，旧队列不会自动重放。旧 `backup <文件>` / `restore <文件> <新库>` 命令仅用于数据库专项测试，不替代完整备份包。当前验证覆盖进程退出和文件损坏，尚未进行实际断电测试。

## 早期 S1 后端验收记录（历史）

下表保留最初后端批次的验收边界，不代表当前双端功能仍未实现；本批后端以顶部版本及 evidence/0.7.0-alpha.1 为准，双端当前验证见 apps 各自 README。

| 方案中的验收项 | 本批证据 | 尚缺的验收条件 |
| --- | --- | --- |
| S1T01 登录/撤销 | 实际 HTTP 令牌、角色与撤销测试 | 正式配对界面、密钥库 |
| S1T02 双端 20 轮同步 | 本地 HTTP＋持久缓存计时 | Windows/Android 真机与真实网络 |
| S1T03 各 100 条离线操作 | 两个独立文件队列重开，200 条回执，零重复 | 原生数据库与进程生命周期 |
| S1T04 冲突 | 10 组修改/修改及 10 组删除/修改，双方保留 | 用户选取/合并界面 |
| S1T05 幂等 | 重传、重启、回执丢失测试 | 客户端集成回归 |
| S1T06 撤销 | 单项/批次、72h 边界、后续版本冲突 | 原生操作入口 |
| S1T07 附件 | 真实二进制 HTTP、流中断完整重试、SHA 校验与去重；客户端证据见 apps | S23 真实文件与后台场景 |
| S1T08 进程中断 | 子进程提交前/后退出，重开验证 | 系统断电、原生端生命周期 |
| S1T09 恢复 | 数据库与附件新目录恢复、哈希清单、会话/epoch重置验证 | 正式服务器恢复演练 |

Windows/Android 开发壳的构建与运行证据以各自 README 为准。S23 目前未连接；模拟器测试不能替代真机验收。阶段零的 QQ 真账号、银行脱敏样本和第二模型服务测试仍待补齐。

当前服务只用于本机开发：没有公网 TLS、配对登录流程、访问限流、部署服务管理和生产备份轮换。模型 API 与 Codex 登录已统一放服务器端，模型凭据不分发到客户端；真实账号生成及取消仍待外部条件验收。

## 账单补充运行规则

服务首次解析/批次确认需在线，账户与现金草稿仍可离线编辑。使用同一attachment_id和新request_id重新导入以处理旧pending，原始文件和旧修订永远保留。服务重启时未结束解析标记BILL_PARSE_INTERRUPTED，可重导；扫描PDF返回OCR_REQUIRED，不伪造识别结果。共享源链接在批次撤销后失效，不能通过普通单条恢复复活已撤销批次；重新导入并确认。

50000行事务期间当前Node服务同步执行SQLite，响应延迟可达数秒；不等于云端200元服务器性能已验收。解析错误、未知币种、超大原行和原始导出有手续费/退款汇总等歧义均需人工核对。0.6B已接受控Agent工具与用户确认，真实模型调用另行验收；QQ与公网部署继续属于后续阶段。

## 0.6D 新操作边界

Agent3共有16个可声明工具，单次运行仍最多12次工具调用。`GET /v1/agent/state`提供当前已认证设备ID供客户端隔离缓存和未决请求。完整精确字段与共享样例见`contracts/agent-protocol.md`和`contracts/agent-fixtures.json`。

`restore_record`草案保留原ID、墓碑版本及完整内容；确认复用原恢复接口，缺少父节点、附件、关系端点、账户或有效账单来源时拒绝。它不自动恢复依赖，恢复命令另有72小时撤销窗口。`bill_decision`草案展示批次/修订/hash、完整账户、原始行和前后决定；确认只追加一版导入预览，不直接记账。撤销仅允许批次仍为原命令生成的精确修订/hash且处于草稿状态，任何后续纠错、刷新、确认或取消都会阻止旧撤销；恢复决定也生成新修订。最终整批记账仍需独立完整审核确认。

记忆更正/删除后的历史截止规则同时约束URL和附件来源授权；旧聊天仍可看，必须重新发送链接或附件才可再次授权工具读取。暂停记忆、停用Skill或替换包会中止在途聊天和迟到来源结果。本批后端测试不代表真实模型语义、S23、QQ或公网部署通过。

## 0.7A 独立语音输入

共享协议见 `contracts/voice-protocol.md`。服务器只识别音频并保存完整转写结果，不能自动发送聊天、加入记忆或改业务数据。客户端编辑结果后明确填入聊天草稿，再由用户发送聊天。

配置位于数据库旁的 `voice-providers.local.json`，或环境变量 `JINGJING_VOICE_PROVIDERS_FILE` 指定的文件。该文件不进入代码、数据库或附件备份。示例仅引用服务器环境变量，无真实密钥：

```json
{"providers":[{"id":"asr","name":"语音转写","kind":"openai_transcription","base_url":"https://api.openai.com/v1","model":"whisper-1","api_key_env":"JINGJING_ASR_KEY"}]}
```

提供方遵循 OpenAI transcription multipart JSON 协议，使用独立 API 凭据；Codex 登录不能充当 ASR。未配置时明确不可用。HTTPS 用于远程地址，HTTP 仅限 localhost/127.0.0.1/::1 开发测试，禁止重定向，绝不自动重试付费调用。模型与服务可用性须在真实配置后另验。

创建元数据、上传音频均不调用识别服务；只有 `/start` 才调用一次。录音限 PCM16LE、单声道、16000Hz、规范44字节 WAV 头、100毫秒到60秒、2MiB以内；后台校验实际采样数和SHA。转写最多16384 UTF8字节，超限明确失败，空文本如实返回。每设备最多一活动任务，服务器最多32活动任务、4并行上传、2并行ASR，调用最多120秒，未运行音频10分钟过期。

原音频只在后台RAM临时保存，不成为附件，不写文件或备份；终态清零并释放自有Buffer。HTTP库内部副本会随请求结束/取消释放，此处不声称操作系统级取证擦除。转写文本、状态、音频摘要及固定请求回执保存在 `voice_tasks`/`voice_requests`；重启中断未完成任务且绝不重新付费。取消不覆盖已经完成的真实结果。恢复更换epoch、撤销凭据，旧任务保留审计且不可重新发送。

官方接口依据：https://developers.openai.com/api/reference/resources/audio/subresources/transcriptions/methods/create 。合成HTTP和自动化回归只验证传输及生命周期；真实麦克风、Galaxy S23、50段普通话CER、真实ASR费用仍未验收。

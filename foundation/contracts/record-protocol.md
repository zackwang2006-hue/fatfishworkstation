# 鲸鲸记录协议 2（0.3A）

适用版本 `0.3.0-alpha.1`。服务端 SQLite schema 3；Windows 本地 SQLite schema 2；Android 本地 SQLite schema 3。实现见 `record.mjs`，共享正反例见 `record-fixtures.json`；`write-fixtures.mjs` 可确定性重建样例。富文本编辑器、独立草稿和自动同步尚未在本批交付。

## 传输与兼容

`GET /health`、`GET /v1/capabilities` 可在配对前读取，Host/Origin 校验仍生效。其余 `/v1/` 请求先验证身份，再要求 `X-Jingjing-Protocol: 2`；缺失或错误返回 HTTP 426 `CLIENT_UPGRADE_REQUIRED`，不能绕过门禁上传、拉取、修改、确认或撤销。能力声明是 `{protocol_version:2,min_protocol_version:2,record_types:{basic:1,event:1,note:1,relation:1}}`。

旧记录保持 `{id,version,title,deleted,updated_at,event?}`，旧 payload 保持 `{title,event?}`，不补 `type`。标题与日程的逻辑类型分别为 basic、event。旧记录 ID、版本、epoch、命令 ID、命令原文、指纹、提案及历史回执不重写。历史删除命令允许 `{}` 或 title/event（title 可为空）；验证结果为 `{}`，持久队列必须保留原命令。服务端沿用旧 event 规范化步骤计算指纹，共享验证不重新排列输入数组。

新 payload 为 `{title,type,content_version:1,content}`；type 仅 note/relation。新记录为 `{id,version,title,deleted,updated_at,type,content_version:1,content}`，不得混入 event。未知字段不剔除，未知类型/版本分别返回 `RECORD_TYPE_UNSUPPORTED` / `CONTENT_VERSION_UNSUPPORTED`；新端拒绝整个不兼容拉取页或回执，不推进该页游标、不确认已提交成功。旧端由服务器门禁阻止继续同步。

一条记录不能在 legacy 与 typed 之间转换，note 与 relation 不能互转。旧 basic→event 转换保持原行为。typed 墓碑仍保留完整正文，以供冲突、历史与撤销使用。`payloadFromRecord` 返回完整副本，校验不会改写原对象。

同步 pull 保持 `{epoch,cursor,has_more,changes}`，按 UTF-8 编码后的整页（含 envelope）限制 1 MiB，并遵守请求 limit≤100；没达到条数上限也可能仍有下一页。不可截断一条记录或忽略 has_more。数据库中的异常超大单记录明确报错，不静默跳过。

`GET /v1/proposals?cursor=0&limit=100&epoch=...` 返回 `{epoch,cursor,has_more,proposals}`。cursor 是非负整数、按数据库行序递增；第一页可不带 epoch，后续必须带。通常每页最多 1 MiB；单条完整草案含执行结果可单独占页，但最多 3 MiB，超出返回 `PROPOSAL_RESPONSE_TOO_LARGE`。客户端须完整遍历并校验后再更新列表，后页失败保留旧列表。草案状态变化不新增游标，因此每次刷新都从 0 开始，不能把它当增量订阅。手机 HTTP JSON 响应最多 4 MiB，写入按单条命令发送，避免合法大正文批量请求或冲突回执超限。

## 随手记正文版本 1

content 为 `{blocks:[]}`，允许空笔记。所有字段显式；不能直接存入可执行 HTML 或任意 CSS。

| 块类型 | 字段 |
| --- | --- |
| paragraph、quote | id、type、runs |
| heading | id、type、level（1～3）、runs |
| list_item | id、type、style（bullet/ordered）、indent（0～6）、runs |
| image | id、type、attachment_id（小写 SHA-256）、alt |

run 为 `{text,marks:{bold,color,font_size,href}}`。bold 为布尔；color 为 null 或 `#RRGGBB`（大小写保留）；font_size 为 null 或 12/14/16/18/20/24/32；href 为 null 或绝对 HTTP(S) URL，禁止凭证、空白、控制字符、反斜杠。null 表示使用阅读主题默认值。text 始终是纯文本，出现尖括号不赋予 HTML 语义。

每篇最多 1,000 个块、合计 10,000 个 run、200,000 个 UTF-16 字符（含 image.alt），content 紧凑 JSON 的 UTF-8 编码最多 512 KiB。块 ID 满足 `[A-Za-z0-9_-]{1,100}` 且篇内唯一；alt 最多 1,000 字符。新写入标题非空、最多 500 字符。段落、引言和列表的空 runs 可表示空行。

服务器写入的图片引用必须对应已上传完成的附件。离线图片的本地临时引用属于后续草稿层，不能假装是已存在的服务器附件。本批不物理删除附件，避免破坏草稿、历史、提案、撤销和备份。

## 普通资料关系版本 1

content 为 `{source_id,target:{kind:'record'|'attachment',id},relation:'reference'}`。这是普通资料引用，不承载人生地图的父子树；A→B→A 合法，自引用非法。源和 record 目标需存在、未删除且不是 relation；attachment 目标需上传完成。重复的活动边不能创建。

事务中的全部修改先应用，再按最终状态检查新建/修改/恢复的活动关系及图片依赖，允许同一确认批次先声明关系、后创建目标。缺失引用导致整批回滚，不产生部分成功。

删除端点不级联删除关系、笔记或附件。原始关系仍在同步数据中，展示层按端点是否活动判断可见性；不能额外改变同版本记录。恢复端点不能复活之后独立删除的边。撤销若依赖的记录/附件已不再可用，应整批冲突回滚，保留后来操作。

## 迁移与开发壳边界

服务端用单事务增加完整 payload 列，失败回滚，历史表原样保留。升级实际数据前另做一致性快照和附件校验。Windows 完整保存 record_json 与原始 command_json/校验和，并保留迁移备份；Android 保留完整 JSON，在 schema 迁移事务内逐项验证。未知或损坏内容必须拒绝打开/迁移，不重置用户数据。

0.3A 的开发壳可同步、保留并显示 note/relation 摘要，但不给旧标题编辑器修改/删除/转日程这些记录的入口；主进程/本地服务也执行同一限制。含新类型且不能完整预览的提案不允许直接确认。后续编辑器完成后再开放对应操作。

数据库版本升级后不支持直接降级运行 0.2；旧包保留用于回归，不能用旧客户端编辑新库。恢复到备份应使用隔离路径，先核对内容与版本，不能直接覆盖运行中的数据库。正式发布的签名与长期回滚策略仍在后续交付范围内。

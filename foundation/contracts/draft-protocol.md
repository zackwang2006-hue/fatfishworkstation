# 本地草稿协议 1（0.3B）

适用 `0.3.0-alpha.2`。服务协议仍为 2，服务端 SQLite schema 仍为 3。草稿是客户端独立持久化状态，服务端继续使用原 `commands/proposals/undo/sync`；没有新的草稿写入接口。实现为纯 JavaScript `draft.mjs`，Android 使用等价 Java 状态机并逐步比较 `draft-fixtures.json`。

## API 与状态

所有时间是非负 UTC 毫秒。所有状态函数都返回完整、独立的 JSON 副本，不执行 I/O，不修改输入对象；抛错时输入保持原状。

```js
createDraft({entity_id, payload, now, epoch=null, server_scope=null, base_record=null})
editDraft(draft, {payload, deleted=draft.deleted, now})
prepareDraft(draft, {command_id, epoch, server_scope, now})
adoptInflightDraft(draft, {command, revision=draft.revision, now})
ackDraft(draft, {receipt, now})
reconcileDraft(draft, {epoch, server_scope, record, now})
resolveDraft(draft, {action:'keep_local'|'use_remote', now, archived_command_id=null})
copyDraft(draft, {entity_id, now})
validateDraft(draft)
isDirty(draft)
isPlainNote(payload)
plainNotePayload({title, text, block_id='body'})
plainNoteText(payload)
```

```js
{
  schema_version: 1, entity_id, revision, ack_revision,
  epoch: null|string, server_scope: null|string,
  base_version, base_record: null|Record,
  payload: completePayload, deleted: boolean,
  inflight: null|{command: originalCommand, revision},
  conflict: null|{kind, epoch, server_scope, record: null|Record, error: null|string},
  validation_error: null|{code, field}, updated_at
}
```

`server_scope` 由客户端对服务器地址生成稳定标识；协议不猜测两个地址是否属于同一服务器。`epoch` 和 `server_scope` 同时为空或同时非空。未配对草稿可以写入；首次配对后才能提交。改变任一绑定会暂停原稿，不能给旧命令换 epoch。

`revision` 是内容修订号，`ack_revision` 是已确认的内容修订号。它们不是数据库事务版本：prepare、ack、reconcile 也会更新状态但未必改变 revision。应用必须在短数据库事务中读取最新状态、执行转换并写回；不能仅凭旧 revision 覆盖别的状态转换。输入保存必须独立于网络互斥锁，不能被 HTTP 等待阻塞。应用正常自动保存应跳过完全相同的 payload/deleted；`editDraft` 的显式调用始终增加修订号，供迁移旧命令时强制创建待确认修订。

本地 payload 始终完整。仅标题暂空是允许的不完整输入：原空白原样保存，`validation_error={code:'INVALID_PAYLOAD',field:'title'}`，prepare 拒绝提交。UI 可在新建时明确使用“未命名笔记”，不可在用户清空标题后擅自改回。其他坏结构、未知类型/版本、超限正文均拒绝；不能截短或把未知字段裁掉。错误只暂停当前实体，不阻塞其他实体的同步。

## 保存、发送和崩溃恢复

1. 输入先 `editDraft` 并提交本地事务，成功后再显示“已保存”。后续网络失败不回滚本地内容。
2. 调度器从数据库重新读取最新状态，调用 `prepareDraft`。先持久化完整 inflight，再发送 `inflight.command`。同一实体最多一个结果不确定的命令，其他实体可以分别推进。
3. 已有 inflight 时，prepare 忽略新的 command_id，返回原命令；HTTP 超时、断网、应用重启均按同一 ID、epoch、base_version 和原始 payload 重放。不得因网络失败生成新 ID。
4. inflight 期间仍可 edit；命令快照不变。ack 仅将 `ack_revision` 推进到 inflight.revision。若用户已经继续输入，最新 payload、deleted、revision 均保留，下一次再生成一个命令。
5. 完成回执必须匹配原命令 ID、实体、预期下一版本、删除状态和完整正文；只有旧 event 的提醒/例外排序允许 `validateEvent` 规范化。删除回执正文必须匹配删除前 base。未知结构回执不可以确认。重复的旧回执不改变当前状态。
6. 已确认 queue/history 先持久化、draft ack 后落盘也是允许的：崩溃后按原命令 ID 重放仍安全。全局命令历史不得被草稿自动保存重写。

旧 outbox 迁移：先 drain 同实体旧链，再原样 adopt 一个尚未完成的命令。payload 从原命令取，base 从其对应缓存版本取；delete 先将 draft.deleted 置 true。若旧 update 恰与 base 一样，使创建的 draft 为 clean，先显式 edit 相同内容增加 revision。多条原命令不能合成一条或更换指纹。conflict/failed 旧回执用 ack 转成可审阅的冲突。无法确定对应 base 的旧链保留并暂停，不猜测重建。

## 远端、冲突和撤销

`reconcileDraft` 的 record 来自完整同步后的权威缓存；null 表示确定不存在，不能把“这一页没出现”当不存在。有已知 base 的同分支记录消失会报错。更低版本不回退；同版本不同正文报 `DRAFT_SERVER_VERSION_CONFLICT`。clean 草稿采用新远端版本；dirty 草稿保留本地全文并记录 `remote_changed`。inflight 看到的新版本可能是自身提交，因此先原 ID replay 查明结果，不能自动放弃。

冲突 kind：`remote_changed`、`branch_changed`、`command_failed`、`command_undone`。`keep_local`/`use_remote` 必须由用户在看到双方完整内容后明确选择；重新读取远端发现又变化时必须重新审阅，不得暗中换 base。keep_local 不提交，它只创建基于已审阅远端的下一本地修订。远端 tombstone 不可原 ID 复活，必须另存副本。普通未知结果的 inflight 不能 resolve。

跨服务器/epoch 时，如果用户明确解决冲突且旧 inflight 尚不确定，应用必须先在持久命令历史完整归档原命令，再传 `archived_command_id`。该参数不相等会报 `DRAFT_ARCHIVE_REQUIRED`。归档命令不得自动在新分支发出；保留原分支和原 ID 用于以后核查。纯函数只能检查显式归档声明，应用负责同一事务或可靠的先归档后转换顺序。

收到 `undone:true` 或 undone 回执时，原 record 是历史提交结果，绝不能作为当前 base。保留本地内容并进入 `command_undone`，必须 fresh pull/reconcile 得到撤销后的新版本，再让用户选择。`copyDraft` 使用新实体 ID 创建未配对副本，不删除原草稿或其未决命令。关闭/隐藏编辑器不代表丢弃；永久 dismiss 必须是明确用户动作，未决命令需先归档，自动同步不得自行删除草稿。

## 纯文本编辑的边界

最小笔记为一个 paragraph、一个 run，marks 显式 `{bold:false,color:null,font_size:null,href:null}`。新建 block id 默认 body；编辑已有简单笔记保留其 block id。`isPlainNote` 接 payload，不接完整 record；record 先调用 `payloadFromRecord`。颜色、链接、图片、多个块等富文本只能完整保留并展示只读提示，不能调用纯文本 helper 将其抹成一段文字。本模块允许未来完整富文本编辑器调用 editDraft，但不替 UI 判断编辑器能力。

## 证据边界

共享 fixtures 是跨语言行为样例；独立 `tests/drafts.test.mjs` 另外检查坏回执、修订损坏、event 规范化和真实临时 HTTP 服务中的 20 轮 prepare→服务端已提交→丢响应→重新载入本地 JSON→继续输入→原命令 replay。它证明公共状态机和既有幂等服务兼容，不代表原生 SQLite crash、UI 保存性能、Galaxy S23 或云端部署已验证；这些需要各端独立证据。

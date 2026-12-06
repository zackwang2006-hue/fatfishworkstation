# 离线命令队列与拉取缓存验证库

本目录为第一阶段的独立同步验证库，使用 Node 24 ESM，无外部依赖。`AtomicJsonStorage` 是文件测试适配器，不是 Windows／Android 原生客户端存储实现。一个文件仅允许一个进程和一个实例写入；队列与服务器缓存必须使用不同文件。没有跨进程锁，也没有设备登录实现。

## 调用

```js
import { OfflineQueue, AtomicJsonStorage } from './offline-queue.mjs';
const queue = await OfflineQueue.open({ storage: new AtomicJsonStorage('./data/outbox.json') });
await queue.enqueue({ command_id: 'cmd-1', entity_id: 'event-1', epoch: knownServerEpoch, base_version: 0,
  action: 'create', payload: { title: '课程复习' } });
await queue.flush(async body => {
  const response = await fetch('http://127.0.0.1:4180/v1/sync/push', {
    method: 'POST', headers: { 'X-Jingjing-Protocol': '4', 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body), signal: AbortSignal.timeout(15000)
  });
  if (!response.ok) throw new Error('SYNC_HTTP_ERROR');
  return response.json();
});
```

设备身份、token 和重试间隔由调用者管理。不要把凭据放进命令 payload。实际服务地址由调用者提供，示例端口不是产品协议。

每条命令的 epoch 必填非空字符串，创建时使用当时已同步的服务器 epoch（示例 knownServerEpoch）。命令落盘、重启、重试和 flush 都保留原 epoch；禁止发送时用最新缓存 epoch 替换。首次从未同步过的客户端应先获取服务器 epoch，再生成可同步命令。旧测试文件缺少 epoch 时会报错并保留原文件，不推测或自动补写 epoch。

## 状态与保证

- `pending`：已落盘，等待下一次同步。
- `syncing`：发送前落盘；进程重启后恢复 `pending`，使用原 command_id 重试。
- `acked`：收到 completed 结果且已落盘。重复相同 ack 无额外效果，不同回执返回 ACK_CONFLICT。
- `conflict`：保留原命令和服务端信息，不自动改 base_version 重发。用户解决后创建新的 command_id，原冲突记录保留。
- `failed`：服务端返回不可自动重试的失败；一般失败可显式调用 retry 后再发送。`SYNC_RESET_REQUIRED` 不允许原命令 retry，返回 `EPOCH_REQUIRES_NEW_COMMAND`；用户检查恢复后的数据并确认后，使用新 command_id、当前 epoch 和适用 base_version 重建命令。

同一实例的 flush 单飞；batchSize 默认 100，上限 100，与服务端一致。发送期间新加入的命令留给下一轮。网络异常、缺少回执、未知或重复回执使本批未确认命令重新 pending，原 command_id 不变。持久化失败不发布内存新状态，并向调用方抛错。发送成功但本地写盘失败时须重启队列或处理存储故障，重启恢复原命令后依赖服务端幂等返回旧结果。

临时文件写入并 sync 后 rename。Windows 短暂共享占用会有界重试原子 rename，总等待最多 150 毫秒，不删除原正式文件；持续失败仍向调用方报错。此流程可避免进程中断造成半份 JSON；不宣称能抵御所有文件系统或突然断电故障。损坏的正式文件会显式报错，不静默清空。历史条目不自动清理，清理策略留待业务层确认。

## 拉取缓存

```js
import { ServerCache } from './server-cache.mjs';
const cache = await ServerCache.open({ storage: new AtomicJsonStorage('./data/server-cache.json') });
await cache.pull(async ({ epoch, cursor, limit }) => {
  // 调用者负责 HTTP、身份认证、超时，并将 epoch/cursor/limit 传给服务器。
  return pullFromServer({ epoch, cursor, limit });
});
const visibleRecords = cache.list(); // 断网时直接读已保存的服务器数据
const allRecords = cache.list({ includeDeleted: true }); // 含删除墓碑
console.log(cache.cursor, cache.epoch, cache.get('event-1'));
```

transport 返回 `{ epoch, cursor, has_more, changes: [{ cursor, command_id, record }] }`。record 为 `{ id, version, title, deleted, updated_at }`，updated_at 对齐当前 Store 的毫秒时间戳。首次请求使用 `epoch: null, cursor: 0`；之后带上已保存 epoch。调用者将 transport 错误原样传播，不能将错误响应冒充空页。

每页实体、墓碑、epoch 和 cursor 一次保存成功后才发布；网络异常、协议异常、写盘失败不推进失败页面的游标。较早已完成页面仍保留，下一轮从最近已提交游标继续。同一实例 pull 单飞，limit 默认 100、上限 100；maxPages 默认 100，达到上限时返回 `has_more: true`，由调用者安排下一轮，避免无限拉取。

服务器还按实际 UTF-8 JSON（含 envelope）限制每页 1 MiB，完整记录不会拆分。少于 limit 的页面也可能 has_more=true，本库按此字段继续拉取。草案列表是另一套 `{epoch,cursor,has_more,proposals}` rowid 分页：每次刷新从0开始，成功拉全后再替换列表；普通页1MiB、单个完整草案至3MiB，HTTP读取器建议4MiB。草案状态更新不生成新rowid，不能把上次末页cursor当作下次增量起点。

`applyPage(page, { fromCursor })` 可直接提交已获取的页面；fromCursor 为获取页面时的请求游标，省略时取当前游标。重复或旧页无副作用，重叠页仅应用新变化；记录版本不会倒退，同版本内容矛盾会报错并拒绝整页。删除保留墓碑，普通 list 隐藏墓碑，get 仍可读取墓碑。

服务器 epoch 改变时抛 `SYNC_RESET_REQUIRED`，保留旧缓存，不自动覆盖。调用者处理服务器恢复后，可显式 `await cache.reset()`，再从零全量拉取；reset 不读取、不删除、不重写命令队列。reset 前已经发出的旧请求也不能重新填入缓存。原离线命令仍绑定原 epoch，服务器会逐条返回 failed / `SYNC_RESET_REQUIRED`，即使恢复后实体版本号碰巧相同也不能写入；须由用户确认并重建新命令。

缓存只保存服务器状态，绝不把它当作本地编辑结果覆盖队列。后续 UI 应在缓存上叠加 pending/syncing/conflict/failed 本地命令，展示未同步和冲突标记；本库不实现 UI overlay，也不因为 pull 里出现同 command_id 就擅自确认或删除队列项。

与 stage0 原草案的差异：服务器协议使用扁平命令和逐条 results。文件缓存测试不能代替 Windows／Android 的本地数据库、后台调度、原生通知与完整双端验收。

## 完整内容与协议保护（当前协议3）

`../contracts/record.mjs` 统一验证 legacy `{title,event?}` 与 typed `{title,type:'note'|'relation'|'life_node'|'achievement',content_version:1,content}`。打包共享库时必须同时包含 record.mjs 和 event.mjs。queue 验证后保存原 command JSON，不补默认字段、不调整原 event 数组顺序；服务器为兼容历史指纹仍保持 v2 的 event 规范化。历史删除允许携带 title/event，服务端归一为删除动作，但队列不会改写原命令。

缓存保留完整记录、图文格式及附件/关系引用；遇到未知 type/content_version 或非法正文拒绝整页，不修改实体和 cursor。已经落盘的不支持内容也会明确报错，不静默清空文件。回执中的 record/records/current/details.current 只要出现 typed 字段，必须完整验证后才能被 ack 或恢复；旧测试适配器的精简 legacy 回执仍兼容。

HTTP 调用者先读取 `/v1/capabilities`，并在每个 `/v1` 业务请求发送 `X-Jingjing-Protocol: 4`（包括附件）。426 是升级提示，不能当作空同步页或已确认写入。不可通过修改原未确认命令来模拟自动保存。

## 0.3B 草稿与队列接续

`../contracts/draft.mjs` 提供独立本地草稿状态机；输入修订和不可变命令分别持久化。同一实体最多一个不确定命令，发送期间的新输入保存在 draft.payload。先持久 prepare，再 enqueue/send 原命令；ack 只能推进对应修订，不能覆盖更新的输入。原队列不改变格式，也不重写命令指纹。旧链先 drain，再逐个 adopt 原命令；未知结果、恢复前 epoch、unsupported 内容均保留。详见 `../contracts/draft-protocol.md` 与共享 fixtures。该模块不提供原生编辑器或 SQLite 适配器。

## 日程字段兼容

命令 payload 支持 `{title,event?}`，缓存记录支持完整 `event`。两者通过 `../contracts/event.mjs` 验证并保留关键节点、重复规则和例外；打包复用 client 目录时须同时复制该 contracts 模块，保持相对路径。纯标题旧队列/缓存继续读取，event 不允许部分对象或 null。已有日程的更新必须携带完整 event，服务端拒绝仅标题更新，避免旧客户端擦掉详情。删除只发送命令，服务端墓碑与撤销回执仍保留原 event。

`expandEvents` 与 `planReminders` 是纯计算函数，跨平台样例位于 `../contracts/event-fixtures.json`。提醒计划与已投递 id 应独立持久保存；每次活动版本变化重新计算并替换待投递计划。id 不含版本，投递时仍须比较计划携带的版本与当前记录；旧 epoch 计划不能继续使用。

## 验证

`node --test foundation/client/offline-queue.test.mjs foundation/client/server-cache.test.mjs`

测试覆盖重启恢复、网络失败后重试、跨批次持久化、重复命令与 ack、冲突保留、单飞、发送中新增、畸形响应、写盘失败、损坏文件和 100 条离线命令重载；另覆盖分页恢复、缓存与 cursor 原子保存、墓碑保留、重复页、版本不倒退、epoch 改变后的显式 reset，以及缓存不影响未同步命令。

账单紧凑回执需先收齐固定结果页并核对record_count，再调用 `ServerCache.applyRecords(records,{epoch})` 一次原子保存。它不推进pull游标、拒绝同版本不同内容、忽略比缓存旧的记录、保留独立草稿/队列。保存失败不得将命令标为已完整物化；恢复后复用原请求与结果页。

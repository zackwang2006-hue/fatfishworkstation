# 人生地图与成就协议 3（0.4）

版本 `0.4.0-alpha.1`。所有业务HTTP要求 `X-Jingjing-Protocol: 3`，能力声明 `protocol_version=3,min_protocol_version=3`，类型为basic/event/note/relation/life_node/achievement，各版本1。旧端在读写、上传、确认及撤销前收到426。服务端schema4是类型兼容门禁；既有JSON列足够，不重写记录、历史命令、epoch、回执或提案。客户端亦须提高本地库门禁，保留旧库备份与原未决命令。

新类型沿用 `{title,type,content_version:1,content}` 和完整record元数据。字段必须全有、未知字段拒绝、验证不补默认值或改变数组顺序。普通增改和叶节点删除仍用既有不可变命令/提案/撤销；新草稿复用独立本地修订机制。

## 人生节点

`type='life_node'`，content严格为：

```json
{"parent_id":null,"description":"","order":0,"attention":null,"knowledge":[]}
```

`parent_id`为null或记录ID；全库最多一个活动根，父必须是活动人生节点，禁止自环/多节点环。根创建后不能移动到别人之下、删除或归档。其他节点移动通过完整update更换parent_id；单个delete仅在最终事务不留下活动后代孤立时成功。树边与普通relation分开，普通引用环仍合法。最多500节点不是存储硬上限，而是本批至少验证的规模。

description最多20000 UTF-16单位；order整数0～1000000，同序由ID确定展示次序；attention为null或整数0～100，null是未设定，0是用户明确填0。它表示手动关注程度，不表示能力或AI推断的投入。knowledge最多1000项，每项严格`{id,title,completed}`；ID篇内唯一、标题非空最多500字、completed布尔。content序列化最多512KiB。节点图片、笔记、日程、PDF通过独立relation关联。

## 成就

`type='achievement'`，content严格为：

```json
{"kind":"goal","description":"","date":null,"achieved":false,"photos":[]}
```

kind为record/goal。record须achieved=true；goal初始未达成，只有明确确认后设true。达成时date必须为有效公历`YYYY-MM-DD`；未达成时date必须为null。取消目标达成将其置false/date=null，不改其他关联记录。描述最多20000字；photos最多20项，严格`{attachment_id,alt}`，小写SHA256不重复，alt最多1000字。正文命令提交前照片必须已在相同服务器/epoch上传完成。日程打勾不会自动改变成就状态。

## 子树预览与原子归档/恢复

`GET /v1/life-nodes/{id}/branch?action=archive`返回`{epoch,root_id,action:'archive',archive_command_id:null,records:[完整当前活动子树]}`。records按ID排序，含选中根及所有当前活动后代。此请求不写入。

`GET /v1/life-nodes/{id}/branch?action=restore&archive_command_id=...`返回同结构，action为restore，archive_command_id是原归档命令。省略命令ID时选该根最近归档。成员只取该次归档实际写入集合，返回其当前完整墓碑，不夹带归档前已删除的节点；已有成员被恢复时明确拒绝整组恢复。

用户核对完整影响清单后，客户端保存原scope/path/body，发送：

- `POST /v1/life-nodes/{id}/archive`：`{epoch,command_id,expected:[{id,version}]}`。
- `POST /v1/life-nodes/{id}/restore-branch`：同上，加必填`archive_command_id`。

expected必须含预览集合的每个唯一ID与版本。提交时重新计算成员集合和版本，不一致返回持久化`status:'conflict',error:'VERSION_CONFLICT',details.reason:'LIFE_BRANCH_CHANGED'`，新加入/移入后代不能自动加入旧确认。成功回执`{command_id,status:'completed',records:[所有完整新版本],undo_until,archive_command_id}`。一次事务改全组，任何依赖或并发错误全回滚；重试原请求幂等，不重写原command_id。

归档使用record.deleted=true，不物理删除节点、relation、日程、笔记或附件。原组恢复不受原归档72小时限制；本次操作自身可72小时撤销，撤销也必须通过全部版本与最终树约束。原组信息从不可变commands.before/after读取，不按当前可见树猜测历史成员。单记录restore仍保留，可逐叶恢复，但父节点必须已活动或同事务恢复。

分支完整预览、归档/恢复回执及分支撤销回执限制为3MiB UTF-8 JSON。超限返回413 `LIFE_BRANCH_TOO_LARGE`并保持零写入；客户端提示选择更小分支，不能截断列表后确认。这个上限留出Android4MiB响应限制的安全余量。初次创建空根的72小时撤销可以回到无树状态；已有后代时撤销根创建会因缺少活动父节点拒绝，不能制造孤立分支。

树约束失败也持久化为VERSION_CONFLICT，details.reason分别为LIFE_PARENT_UNAVAILABLE/LIFE_CYCLE/LIFE_MULTIPLE_ROOTS/LIFE_ROOT_REQUIRED/LIFE_ROOT_PROTECTED；保留原请求与当前实体，不能自动改父级或丢弃本机稿。恢复或撤销不能使活动树失效。所有能力验证用最终事务状态，允许提案中先写子后写父，但禁止批次结束后孤立。

## 验收边界

共享fixtures覆盖有效/无效字段、日期、清单、照片；后台测试覆盖500节点8层、并发成环、预览后加入后代、回复丢失重放、超期原组恢复、普通引用不误删、备份及schema3→4失败回滚。原生图形、真实触控、帧耗时、双端100离线及20轮同步须由应用/根代理另行验证；本文件不是整体结项证明。

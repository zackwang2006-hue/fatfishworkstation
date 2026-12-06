# 账单协议4（0.5）

版本`0.5.0-alpha.1`，HTTP协议4/min4，服务端schema5。旧协议读写全部426，原records/changes/commands/proposals/epoch不改写；迁移仅增加账单导入、原始行、修订和批次结果表。账户及经济事件走现有typed record、草稿/同步/确认/72小时撤销。

## 记录（字段全部必填，未知字段拒绝）

`bill_account`的content：`{institution,kind,currency,owned,description}`。institution为wechat/alipay/boc/cmb/jxrcb/cash/other，kind为bank/wallet/cash/other，currency为CNY/USD/EUR/HKD/JPY，owned布尔，description最多20000字。title为账户名称。JPY使用整数日元，其余使用整数分；不自动换汇。被活动条目引用的账户不能删除或改币种/归属使条目失效。

`bill_entry`的content：

```json
{"kind":"expense","date":"2026-12-02","amount_minor":1234,"currency":"CNY","account_id":"account-1","counter_account_id":null,"related_entry_id":null,"category":"餐饮","description":"","sources":[]}
```

kind为expense/income/refund/transfer/fee；date为有效YYYY-MM-DD（年≥1）；amount_minor正安全整数且≤9e12；category最多100字，description最多20000字。counter_account_id只用于transfer，必须与account_id不同且两账户均owned/同币种；related_entry_id只用于refund，引用活动expense/fee，同币种、退款总额不得超过原额。普通条目两个引用均null。所有账户必须活动且currency相同。sources是初始导入依据，最多100个唯一`{import_id,row_id}`；手工现金sources=[]，导入时由草案生成初始来源，更新不能擦除或改写。后续关联的原始流水由独立bill_links保存，详见sources分页，不能把五万行内嵌一个record。

退款计实际发生月，不计income；月净支出=expense+fee-refund，可为负。原消费详情可查看累计退款及剩余净额。未知、超额、异币种退款留在草案待核对，不进入已确认报表。

## 解析器内部接口（服务端调用）

`parseBillFile({bytes,filename,mime,source,default_currency,signal,onProgress})`导出于`foundation/billing-parser.mjs`。source=wechat/alipay/boc/cmb/jxrcb；default_currency来自用户明确选择的账户，仅补原行缺失币种并披露warning，不能覆盖显式未知/不同币种。返回`{parser_version,template_id,template_verified:false,warnings,rows}`。

每个raw row：`{row_id,line,page,raw_text,occurred_on,amount_minor,currency,direction,transaction_id,kind_hint,counterparty,description,reference_id,payment_channel,issues}`。row_id稳定篇内ID，line正整数，page=null/正整数；raw_text≤20000字且不截断，occurred_on=null/有效日期，amount_minor=null/正安全整数，currency=null/受支持币种，direction=out/in/unknown，transaction_id/reference_id=null/≤200字，kind_hint=expense/income/refund/transfer/fee/unknown，counterparty≤500字，description≤2000字，payment_channel=null/wechat/alipay，issues为字符串数组。无效/不确定字段保留为null/unknown并写issues，原文件永久保留。扫描PDF以OCR_REQUIRED结束解析，原文件保留；不假装已识别。没有真实样本的模板必须template_verified=false。

## 导入API与状态

所有POST携带epoch；request_id/command_id使用既有ID格式，客户端在发送前固定请求原文、scope及epoch，不能在重试时改写。

1. 原文件先走既有`PUT /v1/attachments/{sha256}?filename=...&epoch=...`，CSV/TSV/XLS/XLSX/PDF按原始附件存储；仅账单解析入口按扩展名和内容校验格式，不执行上传内容。上传完成才创建导入。
2. `POST /v1/bills/imports`：`{epoch,request_id,attachment_id,source,account_id}`。返回`{epoch,import:meta}`，meta状态parsing/draft/confirmed/cancelled/failed；解析异步进行。相同request_id/同正文重放同import，不同正文冲突。每批最多50000行，失败保留原文件。meta包含id/source/account_id/attachment_id/status/progress/error/row_count/revision/hash/summary/parser/created_at/updated_at/confirm_command_id。
3. `GET /v1/bills/imports?cursor=0&limit=50&epoch=...`返回`{epoch,cursor,has_more,imports:[meta]}`；`GET /v1/bills/imports/{id}`返回`{epoch,import:meta}`。
4. `POST /v1/bills/imports/{id}/cancel`：`{epoch,request_id}`；停止parsing或取消draft，不删原文件，不允许取消已确认批次。
5. `GET /v1/bills/imports/{id}/rows?revision=N&cursor=0&limit=200&epoch=...`返回`{epoch,import_id,revision,hash,cursor,has_more,rows:[{row:raw,decision,issues,candidates}]}`。revision必须指定；cursor为行位置，最多200行/512KiB，每页带同一hash。修订不可变且旧页可查看，当前确认只能使用最新修订。

decision严格为`{action:'create'|'link'|'exclude'|'pending',payload:typed-bill-entry-or-null,entry_id:id-or-null,reason:string}`。create包含完整预期payload且entry_id=null；link引用现有经济事件、payload=null，添加原始行证据及账户流水关系，不重复计消费；exclude/pending两个字段均null。exclude必须有原因（失败交易/重复等），pending必须核对或显式保持不入账。

默认仅明确的普通expense/income/fee生成create；退款、转账、银行卡代付、缺日期/金额/币种或解析issues均pending。同source、同账户、同attachment_id和row_id（无交易号时也适用），或同source、同账户、同非空交易号的已确认原行可作精确重复依据，但同号不同金额/币种进入pending，不能覆盖。仅同金额/日期相近给候选，绝不自动合并。link/exclude是用户明确决定。

6. `POST /v1/bills/imports/{id}/rows/{row_id}`：`{epoch,request_id,revision,hash,decision}`。创建新不可变修订并返回`{epoch,import:meta}`；旧revision/hash拒绝。修改多行可顺序调用，每次采用已返回新修订；不后台改用户确认范围。`POST .../{id}/refresh`：`{epoch,request_id,revision,hash}`，重新绑定当前账户/账目版本并重新生成summary，保留人工决定；显示新修订后才允许确认。
7. `POST /v1/bills/imports/{id}/confirm`：`{epoch,command_id,revision,hash}`。summary包含`counts:{create,link,exclude,pending}`、`currencies:[{currency,income_minor,expense_minor,fee_minor,refund_minor,net_expense_minor,transfer_minor,pending_minor}]`、`ledger_revision`。用户确认的是全部原始行及其明确状态；pending行保留待核对，不计入报表。后续处理pending使用相同attachment_id和新的request_id重新导入；已处理强键匹配原行自动去重，撤销后允许重新入账，全部原始历史保留。所有影响受修订hash和全局bill ledger_revision约束；任何账户/账目变化使旧确认冲突，需refresh/重看。整个批次的create/link/exclude/pending结果同一事务提交，不半入账。
8. 完成/撤销回执有界：`{command_id,status:'completed'|'undone',bill_batch:{import_id,revision,hash,record_count,counts},undo_until?,target?}`，不内嵌五万records。`GET /v1/bills/commands/{command_id}/records?cursor=0&limit=200&epoch=...`返回`{epoch,command_id,cursor,has_more,records:[完整record]}`，记录为该命令固定结果。客户端取完所有页并校验/原子更新cache及干净draft后再标完整落地；后续普通pull失败也不复活旧数据。网络丢回执重放同command_id，不新建请求。
9. `POST /v1/bills/imports/{id}/undo`：`{epoch,command_id,target_command_id}`，72小时内撤销该确认批次，任一受影响记录或关联对象版本改变则整批冲突。也支持通用`POST /v1/commands/{target}/undo`路由，账单批次转到账单有界回执。撤销只移除该批经济事件/链接，不物理删除原文件或其他有效记录；重导后不会被旧撤销覆盖。
10. `GET /v1/bills/entries/{id}/sources?cursor=0&limit=200&epoch=...`返回其原始行证据分页；`GET /v1/bills/report?month=YYYY-MM&currency=CNY`返回已确认经济事件的收入/消费/手续费/退款/净支出/互转、分类汇总与待核对行/金额；每个分类含entry_count，不内嵌全部ID。分类每页最多200个，以category_cursor和has_more_categories继续读取；条目明细从本地缓存按币种/日期/分类筛选。客户端可从同步后的bill_entry按同公式离线展示并标记最后同步状态。

pending/failed保留原始证据、不伪造金额。报表不把原始账户流水简单求和当消费；币种分别汇总。批次摘要/结果分页和原始证据可以离线缓存查看，但首次解析和批次确认需要服务器；离线账户/现金/条目编辑继续复用普通draft。

批次record_count仅包含该命令新建或撤销的实体记录数，与固定结果页总数一致；link不改变实体版本，原始证据通过sources接口查看。账户流水与实际经济事件分别保存；没有期初余额，不声称计算钱包/银行卡余额或净资产。meta.progress为0..100整数，error为null或稳定错误码。服务重启遇到未完成解析标记BILL_PARSE_INTERRUPTED，原文件可重导。

撤销批次也绑定所选账户、条目实际账户、互转对手账户及退款原消费的版本。批次撤销后原始来源链接失效，普通单记录恢复不得复活该批次经济事件；重新导入原附件并确认可保留完整新批次历史。已明确exclude的强键原行在重导时仍保持exclude，用户可人工重新核对。

确认前再次按全部create/link的最终经济事件ID核对两种强键。已有强键绑定不同经济事件（含批内人为将link改create）时返回持久VERSION_CONFLICT，reason=BILL_DUPLICATE_STRONG_KEY，整个批次零写入；不能以人工改分类绕过重复保护。

确认回执重放可能额外包含 `undone:true`：原命令确实完成过，但随后已经撤销。该命令的固定结果页仍是原始历史结果，不代表当前账本；客户端不得把原v1重新当作有效消费。恢复已保存的紧凑回执时也须查询原命令的最新撤销状态。已知撤销、尚未取全当前历史时保持可恢复状态，保留本机新稿；旧缓存中受影响的记录标记“核对中”并排除已确认报表。完整同步并校验当前版本/墓碑后才结束恢复。结果页的hidden staging不能提前变成可见账目。

导入创建/行纠错/刷新使用独立request_id日志。400/409等确定业务失败保留原请求和错误并标为待重新核对，自动恢复跳过它们，不能让旧修订请求永久阻断其他批次刷新。重新核对采用新request_id和新revision/hash，不改写旧正文。鉴权、超时、限流和网络结果未明分别暂停或重试；不得当成确定失败而丢失原请求。

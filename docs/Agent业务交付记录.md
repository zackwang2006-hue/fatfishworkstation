# 0.6B Agent业务与确认执行交付记录

更新于2026-12-03（Asia/Shanghai），版本0.6.0-alpha.2。0.6B已完成技术交付：服务器、Windows、Android模拟器、实际双端交叉、安装升级及最终包核对通过。真实模型理解、S23和第一版最终结项分别记账，未测项没有自动通过。

## 可安装文件

| 文件 | 大小（字节） | SHA-256 |
| --- | ---: | --- |
| [WhaleWorkbench-0.6.0-alpha.2-setup.exe](../apps/windows/dist/WhaleWorkbench-0.6.0-alpha.2-setup.exe) | 115908342 | `f36bc12e466a87504dc7a09bdec1e8415481f8fdb3f63bb799ced2c6b3d10a6f` |
| [WhaleWorkbench-0.6.0-alpha.2-win-x64-portable.zip](../apps/windows/dist/WhaleWorkbench-0.6.0-alpha.2-win-x64-portable.zip) | 162324180 | `8e277cc91862ab9432ee6eeac46cff6b20be6c91d6c9e2ea76b67656707c9538` |
| [jingjing-0.6.0-alpha.2.apk](../apps/android/dist/jingjing-0.6.0-alpha.2.apk) | 1400072 | `c75ebcc2c2f397c78acc563dfdfc2665bfb5cdf16845208d8dc6ecc6abd649ae` |

安装器/便携版使用同一业务缓存契约。Android为开发签名，Galaxy S23待后续验收。安装桌面程序不等于部署公网服务器；本机后台已在4180运行，但真实模型尚未配置。

## 本批实现

- 服务器新增独立Agent实体、变更游标与确认请求日志；业务HTTP4保留，schema6→7只增加三张Agent表及序号，聊天扩展到chat2/agent1。
- 12个受控工具覆盖字段示例、业务查询、链接/附件来源、记录草案、人生分支、账单导入/报表和当前会话提案状态。模型只能读和提案；正式确认/撤销由用户入口执行。
- 每份草案绑定完整计划、来源、版本和review_hash；记录展示完整修改前后，分支展示完整成员，账单沿用不可变revision/hash与完整行预览。缺信息不能确认，过期或旧版本不会覆盖新内容。
- 两种提供方支持工具生成轮次。API完整聚合参数后才发布调用；Codex仅声明受控动态工具，原生shell/浏览器/MCP等仍关闭，动态请求由服务器接管。运行、工具、上下文及输出均有限额。
- 静态公开链接与文本/文字PDF附件实际提取原文、保留来源SHA；内部地址和重定向逐跳检查。账单仍使用原有解析器、去重、代付/互转/退款规则与人工核对。
- 确认/取消/撤销有稳定请求ID和真实结果；已写业务但审计回执丢失可从固定命令恢复，旧确认回执不能复活已撤销记录。旧确认接口与Agent关联尚未落盘的崩溃窗口均有保护。
- Windows/Android接入步骤、来源、完整确认卡、取消/撤销、业务跳转与独立Agent缓存；scope/epoch更换不自动改投旧请求。

详细使用与能力边界见[Agent业务运行说明](Agent业务运行说明.md)，共享接口见[agent-protocol](../foundation/contracts/agent-protocol.md)。

## 自动验证与证据

| 范围 | 本批结果 | 证据 |
| --- | --- | --- |
| 后端完整回归 | 558/558：既有业务392、聊天41、提供方56、Agent59、来源8、基准/评分器2；不是将独立重复运行再相加 | [verification](../foundation/evidence/0.6.0-alpha.2/verification.json)、[完整TAP](../foundation/evidence/0.6.0-alpha.2/tests.tap)、[后端审查](../foundation/evidence/0.6.0-alpha.2/backend-audit.json) |
| 实际HTTP Agent集成 | 14项通过；生产API适配器→受控工具→SQLite→确认/撤销，含来源/关键日期、CSV真实解析、丢审计回执、旧版本、取消、8轮限制、重启与恢复 | [agent-integration](../foundation/evidence/0.6.0-alpha.2/agent-integration.json)，最终run为c3901b3a-f883-41dd-b7c2-59e0407c721e |
| 纯文字聊天回归 | 10项通过；4次合成HTTP生成，流式/断流/取消/回执重放/重启和备份恢复仍正确 | [chat-integration](../foundation/evidence/0.6.0-alpha.2/chat-integration.json)，run为17558d93-9479-47b2-bea4-e445ff82f6a1 |
| 实际Codex协议探针 | 本机0.163.0全新无登录目录，两次握手及12动态工具thread/start声明通过；没有turn/start或模型生成 | [codex-agent-probe](../foundation/evidence/0.6.0-alpha.2/codex-agent-probe.json)，run为8dba845e-b841-42f7-bd6b-923ffed3b960 |
| 实际本机服务升级 | schema6→7，旧表结构/每行、epoch、设备凭据与附件逐项保持；3张新Agent表为空。后台4180运行当前版本 | [local-refresh](../foundation/evidence/0.6.0-alpha.2/local-refresh.json)、[启动器8项](../foundation/evidence/0.6.0-alpha.2/launcher.json) |
| Windows最终版本 | 129/129 Node、17个Agent原生检查、20聊天表单及强退、10个旧原生阶段通过；runtime43文件一致。首次凭据快速强杀问题已复测 | [Agent原生](../apps/windows/evidence/0.6.0-alpha.2/agent-verification.json)、[聊天原生](../apps/windows/evidence/0.6.0-alpha.2/chat-verification.json)、[测试来源与复用范围](../apps/windows/evidence/0.6.0-alpha.2/test-provenance.json) |
| Android最终版本 | 最终APK直跑329项，同轮复用0项；修正后Agent64项包含来源、完整预览、51行两页账单确认/撤销、离线强退恢复。真机未测 | [verification](../apps/android/evidence/0.6.0-alpha.2/verification.json)、[构建](../apps/android/evidence/0.6.0-alpha.2/build.json) |
| 最终实际双端交叉 | 20轮跨端完整草案/确认/结果通过，P95=6048.37ms、最大6131.91ms；包含生成、人工确认入口与双端观察成本，仅作诊断；日程/笔记/地图/成就/现金各4轮，10轮每方向，另跨端撤销与取消；42次合成模型轮次 | [native-cross](../foundation/evidence/0.6.0-alpha.2/native-cross.json)，run为5e0a0293-b6a1-478a-a9dc-c4ed7e1a2af9 |
| Windows安装与最终包核对 | 安装升级/保留profile/占用失败恢复84项通过；最终ZIP全部文件、安装器和APK/源码指纹核对 | [installation](../apps/windows/evidence/0.6.0-alpha.2/installation.json)、[release](../foundation/evidence/0.6.0-alpha.2/release.json) |

后端源码冻结SHA为`a49d7d89e45846579683811a66c46ba3e816cc139dd4da2198100521e1cae0fc`，清单包含mjs/json/py/sha256。实际升级前快照位于`foundation/data/upgrade-backups/676de331-feae-4852-8e18-9e1821794da7`，数据库SHA为`c1217f5ebc1aa87adeb7ca19b9e24a4e92b13c7469b3cbf6c86d4646e41891b2`。实际库业务记录为空、设备1个，不能用它替代已填充历史迁移测试。

## 已修问题与保留现场

- 后端首次全回归555/556，旧图文HTTP测试出现一次尚未归因的`fetch failed`；原TAP保留。测试增加传输诊断、保留现场并避Fetch禁用端口，定向与最终558项均通过；不把未知原因写成已定位的产品缺陷。
- root集成首轮在读取账单行的测试断言上用错嵌套字段（正确为`rows[].row.amount_minor`），此前10个检查已过；失败run `9beb0bc2-2132-4648-8c66-9b7a84539f89`保留，修正观察后重跑通过。
- Windows新增“首次保存凭据后立即强杀”检查发现Electron首次密钥状态尚未落盘；已改为等操作系统包装密钥实际落盘并刷盘后才确认凭据保存。原失败profile保留，原生立即强杀/新进程解密已复测，最终完整回归另见客户端证据。
- 独立审查发现Android已确认账单撤销未要求先取得全部流水；已在UI、服务与仓库三层补完整来源/页号/hash/唯一行/总数核对，按result.undo_until而非30分钟提案期限检查；修正版51行两页原生确认/撤销及负例已过。
- Android测试桥从预览切换会话时复用task造成等待；改为正常退出预览再打开会话，失败日志和库保留。实际确认后的记录核对使用结果分页，不能假定紧凑回执包含所有record_ids。

跨端首轮20次通过后，独立审查指出完整预览断言只检查标题。已补为从实际业务预览段逐项核对长正文、日期、时刻、关键节点、金额币种和账户，排除来源引用及折叠JSON，标题-only负例必须失败；再次完整重跑并保存逐轮预览正文SHA。首轮run `946923fb-f75f-401a-a958-5b9c060430fe`保留，不作最终证据。

历史目录和测试profile继续保留，不清除旧失败、不以重建空库替代恢复。

## 仍未完成

固定50条语料和独立答案已冻结，SHA为`ea8d8a5c10c47f9fc124cb935f44ea3621088a06c4130165a7350958ca32ac77`。**真实模型尚未评分**，当前没有“理解成功率≥90%”结论。合成提供方仅证明编排、权限和业务正确性；本机CLI无登录探针不证明专用账号调用、订阅额度或云端隔离。

S23、真实Base URL/专用Codex登录、五来源真实流水、扫描OCR、图片理解、需要登录或动态渲染的网页、完整50,000条客户端规模、439条富文本大历史缓存中止和旧同步慢轮继续登记。账单逐行纠错仍在既有账单页完成，Agent当前不提供导入行纠错工具；独立删除记录的原ID恢复仍走业务页面，Agent目前提供分支恢复与用户执行后的撤销。完整Agent能力矩阵后续补齐，不能宣称软件所有操作都已可用自然语言执行。

固定人格、长期记忆、Skills尚未进入产品；QQ/远程电脑、语音、Live2D、正式玻璃UI和30天稳定使用亦未完成。21个开发条目、7项外部条件及71项手测继续保留，没有手测条目改成通过。

## 清单同步状态

本地README、交付记录、缺口台账、71项手测和下一阶段方案已更新。本次读取项目Page时，当前连接返回`page_read_forbidden`，因此没有写入Page；侧栏Page仍可能显示0.6A，后续恢复同账号/工作区访问后再同步，以本地文档为本批最新记录。

## 下一步执行方案

进入0.6C固定人格、长期记忆与Skills：先冻结事实/来源/纠错/删除抑制契约及30+10+10条基准，再并行开发服务器记忆管线、人格与启用Skills、Windows记忆管理、Android记忆管理；最后验证跨端纠错、删除后重抽取不复活、备份恢复及旧业务回归。具体分块、依赖和门槛见[0.6C执行分块](Agent与模型执行方案.md)。真实模型召回评分和人格体验继续独立待测，不要求现在提供账号、购买服务器或连接S23。

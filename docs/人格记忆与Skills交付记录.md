# 0.6C 固定人格、长期记忆与 Skills 交付记录

更新于2026-12-03（Asia/Shanghai）。当前版本0.6.0-alpha.3，0.6C固定人格、长期记忆与Skills已完成技术交付；下一步0.6D整体联调与能力矩阵。第一阶段、第二阶段仍未整体放行，第一版未结项。21个开发条目、7项外部条件、71项手测继续保留，真实模型Agent与记忆各50题、S23、真实流水/OCR及旧规模/慢轮问题未自动通过。

## 可安装文件

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| [WhaleWorkbench-0.6.0-alpha.3-setup.exe](../apps/windows/dist/WhaleWorkbench-0.6.0-alpha.3-setup.exe) | 116002411 | `9ea80d459468003a416106f3d172c6ab7464ffba6768e772886145655b2f2143` |
| [WhaleWorkbench-0.6.0-alpha.3-win-x64-portable.zip](../apps/windows/dist/WhaleWorkbench-0.6.0-alpha.3-win-x64-portable.zip) | 162349179 | `093ce57c8d1c9ec925e12e6e2206b1a1158f8a72168c6e641016b94414a9e894` |
| [jingjing-0.6.0-alpha.3.apk](../apps/android/dist/jingjing-0.6.0-alpha.3.apk) | 1430835 | `acc4336cdb70df920ed69371c1f737915449798ef89752fc96477c3a462df857` |

Android为开发签名包，S23按用户决定后验；Windows安装包和便携版均已核对最终源码。本机4180已升级schema8，未配置真实提供方时仍明确显示未配置。

## 本批实现

- 固定原创鲸鲸人格：狗修金称呼、女仆秘书关系、适度吐槽催促，事实和确认规则优先；完成社区来源/许可复核。
- 用户原话自动提取、SHA与Unicode码点来源、冲突和有效记忆检索；任务暂停、历史分批回填、失败显式重试及真实用量/未知状态。
- 更正/删除锁定及独立抑制记录、全局历史截止、在途回复/提取作废；旧聊天和审计仍可看，其他有效记忆保留。
- 双端记忆管理页、完整来源与确认、离线缓存、独立scope/device/epoch、旧回执与新状态隔离。
- 两个声明式本地Skills默认禁用；启用、版本/SHA和工具白名单受控，复用原业务确认，不运行第三方代码。

详细操作和边界见[运行说明](人格记忆与Skills运行说明.md)，研究见[社区来源](人格与记忆社区研究.md)，固定协议见[memory1](../foundation/contracts/memory-protocol.md)。

## 实际验证

| 验证 | 结果与范围 | 证据 |
| --- | --- | --- |
| 后台最终全量 | 621/621通过；保留旧业务/聊天/Agent，新增记忆51项和包/提供方/基准检查 | [verification](../foundation/evidence/0.6.0-alpha.3/verification.json)、[TAP](../foundation/evidence/0.6.0-alpha.3/tests.tap) |
| 独立HTTP链路 | 记忆17项、Agent14项、聊天10项；实际本机HTTP/SSE与生产适配器、SQLite和备份恢复，模型回复为合成 | [记忆](../foundation/evidence/0.6.0-alpha.3/memory-integration.json)、[Agent](../foundation/evidence/0.6.0-alpha.3/agent-integration.json)、[聊天](../foundation/evidence/0.6.0-alpha.3/chat-integration.json) |
| Codex本机探针 | 固定0.163.0、两次无登录握手与13工具thread/start通过；零模型turn | [probe](../foundation/evidence/0.6.0-alpha.3/codex-agent-probe.json) |
| Windows最终包 | 140项Node；记忆原生24个显式检查，旧聊天/Agent/业务回归；强退恢复范围以原始报告为准 | [记忆原生](../apps/windows/evidence/0.6.0-alpha.3/memory-verification.json)、[TAP](../apps/windows/evidence/0.6.0-alpha.3/tests.tap)、[测试来源](../apps/windows/evidence/0.6.0-alpha.3/test-provenance.json) |
| Android最终包 | 最终APK直跑403项；同轮复用0项，真机未测 | [verification](../apps/android/evidence/0.6.0-alpha.3/verification.json)、[构建](../apps/android/evidence/0.6.0-alpha.3/build.json) |
| 最终双端交叉 | 20轮记忆跨端更正/删除通过，10轮每方向；P95=12059.69ms、最大13548.17ms；实际完整来源与更正/删除确认、同步抑制记录，另取消/暂停/Skills。Agent旧流程20轮回归通过 | [记忆cross](../foundation/evidence/0.6.0-alpha.3/memory-cross.json)、[Agentcross](../foundation/evidence/0.6.0-alpha.3/agent-cross.json) |
| 升级与交付 | 本机schema7→8旧行保留9项；启动8项；Windows安装91项；完整ZIP/APK/源码指纹一致 | [refresh](../foundation/evidence/0.6.0-alpha.3/local-refresh.json)、[launcher](../foundation/evidence/0.6.0-alpha.3/launcher.json)、[installation](../apps/windows/evidence/0.6.0-alpha.3/installation.json)、[release](../foundation/evidence/0.6.0-alpha.3/release.json) |

后台冻结SHA：`bc0b66c86de904f0438800716ea03e5187ec4b9bb798dd8eebdd8c6b30c3cca5`。记忆cross run：`f156339a-1141-446f-b16d-82fd64dbc019`，Agent回归run：`86f20ce3-f64d-4de2-9fe3-612b275e4ca0`。跨端耗时包含合成模型生成/抽取、页面导航和确认，不能代替真实模型延迟或纯业务同步≤5秒目标。

真实模型记忆基准30召回/10更正/10删除已先行冻结，SHA `fa77996155bb5b78e41c956a1c13f09167ea177b764b3505b30fa6c5684fb90c`，仍未评分。评分器测试与合成输出不是模型召回成绩。

## 修复与保留限制

实现中补齐普通聊天的人格/记忆指令转发、完整事实按剩余上下文预算加入、超时与暂停的明确终态、包ID冲突拒绝和严格字段校验。原生确认置于完整预览后，实体ID与测试桥请求ID分离。独立复核还发现textContent会包含折叠来源/JSON的验收盲点，已改实际innerText与点击展开全文，加入不在引用片段中的原文前缀负例后重新冻结并回归；旧候选保留，不作最终证据。初轮旧测试schema/协议期望与启动脚本编码问题已修复后复验；失败及历史测试目录保留。最后一轮Windows旧测试曾随机取得Fetch禁止的5060/5061端口；只为测试环境补明确bad-port重选后，定向14项与最终140项重新通过，应用源码与安装包未改变。

记忆采用关键词检索；模型是否准确提取、未来新输入同义键合并、人格体验和成本仍待真实服务。每次更正/删除使全部此前聊天停止自动进入模型，用户需重新说明未记住的旧背景。已删除记忆保留审计，不等于物理清除聊天/备份，也没有套用业务72小时撤销。

Skills按工具名称控制；普通Agent原有12项业务工具仍可用。导入行纠错和独立记录原ID恢复继续在业务页，0.6D补矩阵与明确缺口。动态/登录网页、OCR/图片理解、QQ、语音、Live2D、正式玻璃UI、公网部署和30天使用仍未完成。

S23、真实流水与旧大历史中止/慢轮问题继续保留D20等原条目；21个开发ID、7个外部条件、71项手测没有删除或自动通过。实际本机升级源库业务数据为空，丰富历史迁移由独立合成库测试，不混淆证据。

## 清单与下一步

本地README、交付记录、缺口、手测和下一阶段方案已同步。项目Page此前返回`page_read_forbidden`，本批未写入，后续恢复授权连接后再同步；以本地文档为最新状态。

下一步按[0.6D具体执行方案](0.6D整体联调执行方案.md)：先冻结操作与提供方能力矩阵，再并行后台/Windows/Android补可复用接口的缺口，随后跨模块故障、升级/恢复和最终包核对。通过标准为未确认零写入、重复请求零重复、完整影响与真实结果一致、旧业务回归通过；真实模型/S23条件可后补，不阻塞独立开发。完成后再进入0.7语音、数字人与QQ远程运行。

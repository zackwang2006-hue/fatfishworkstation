"""Publish local 0.6C delivery notes only after independently verified final artifacts."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = '0.6.0-alpha.3'
FINAL = ROOT / 'foundation/evidence' / VERSION
def read_json(path): return json.loads(path.read_text('utf-8-sig'))
release = read_json(FINAL / 'release.json')
assert release['passed'] and release['version'] == VERSION
backend = read_json(FINAL / 'verification.json')
cross = read_json(FINAL / 'memory-cross.json')
agent_cross = read_json(FINAL / 'agent-cross.json')
windows = ROOT / 'apps/windows/evidence' / VERSION
android = read_json(ROOT / 'apps/android/evidence' / VERSION / 'verification.json')
installation = read_json(windows / 'installation.json')
native = read_json(windows / 'memory-verification.json')
assert cross['passed'] and len(cross['rounds']) == 20 and agent_cross['passed']
assert backend['tests']['total'] == backend['tests']['passed']
assert android['status'] == 'passed' and native['ok']
bt = backend['tests']['passed']
wt = int(re.search(r'^# pass (\d+)$', (windows / 'tests.tap').read_text('utf-8'), re.M)[1])
at = android['direct_assertions']
metrics = f"20轮记忆跨端更正/删除通过，10轮每方向；P95={cross['p95_ms']:.2f}ms、最大{max(r['elapsed_ms'] for r in cross['rounds']):.2f}ms"
proof = f'后台{bt}/{bt}、Windows {wt}项Node及原生流程通过，Android最终包直跑{at}项；真实模型与S23未验'
files = {}
def get(name): return files.get(name, (ROOT / name).read_text('utf-8'))
def put(name, text): files[name] = text
def first(name, text):
    parts = get(name).split('\n\n', 2)
    assert len(parts) == 3
    put(name, parts[0]+'\n\n'+text+'\n\n'+parts[2])
def row(name, key, text):
    lines = get(name).splitlines(); found = [i for i,l in enumerate(lines) if l.startswith('| '+key+' |')]
    assert len(found) == 1, (name,key)
    lines[found[0]] = text; put(name, '\n'.join(lines)+'\n')
def replace(name, old, new):
    text = get(name); assert old in text, (name, old)
    put(name, text.replace(old,new,1))

status = '更新于2026-12-03（Asia/Shanghai）。当前版本0.6.0-alpha.3，0.6C固定人格、长期记忆与Skills已完成技术交付；下一步0.6D整体联调与能力矩阵。第一阶段、第二阶段仍未整体放行，第一版未结项。21个开发条目、7项外部条件、71项手测继续保留，真实模型Agent与记忆各50题、S23、真实流水/OCR及旧规模/慢轮问题未自动通过。'
first('docs/未完成事项.md', status)
replace('docs/未完成事项.md','本批见[Agent业务交付记录](Agent业务交付记录.md)，下一步见[0.6C执行方案](Agent与模型执行方案.md)','本批见[人格记忆与Skills交付记录](人格记忆与Skills交付记录.md)，下一步见[0.6D执行方案](0.6D整体联调执行方案.md)')
row('docs/未完成事项.md','Windows 与 S23 交叉同步',f'| Windows 与 S23 交叉同步 | S23待测；0.6C本机/模拟器{metrics}；含聊天/抽取/确认与观察成本，仅作诊断 | 原0.6B最大6131.91ms、0.5最大7023.52ms、0.4最大11225.08ms及旧大历史缓存问题保留；不能用本次结果替代纯业务同步SLA或真机证据 |')
row('docs/未完成事项.md','安装升级与密钥策略',f'| 安装升级与密钥策略 | 本机schema7→8快照和旧行保留通过；Windows schema8/Android schema9，安装{len(installation["checks"])}项及最终包指纹核对通过 | 稳定签名、长期恢复和S23升级待验；实际空业务库不冒充丰富历史迁移，模型密钥仍仅服务器持有 |')
row('docs/未完成事项.md','Codex 服务器接入','| Codex 服务器接入 | 本机0.163.0无登录两次握手及13工具thread/start通过；包括Skill包装工具，未启动模型turn | 专用真实登录后验生成/工具/记忆/取消/额度和云端隔离；不复制个人认证，手机不登录CLI，握手不当语义评分 |')
row('docs/未完成事项.md','阶段三 Agent 与 Skills','| 阶段三 Agent 与 Skills | 受控Agent与本地声明Skills已技术交付；两包默认禁用，显式启用、版本/SHA变更撤权，工具白名单仍复用逐次业务确认 | Agent真实50题未评分；导入行纠错/独立原ID恢复仍走业务页，0.6D补矩阵和缺口；动态登录网页/OCR/图片理解未接，不声称所有操作可自然语言完成 |')
row('docs/未完成事项.md','阶段三 人格与记忆','| 阶段三 人格与记忆 | 0.6C固定人格、自动提取、来源、关键词检索、纠错/删除锁定、全局旧聊天截止、任务管理及双端缓存已技术交付 | 真实模型30条召回≥90%，更正/删除各10条通过；未来新原话同义事实键合并、人格体验与成本待验。纠错后旧聊天可看但不再自动入模型，其他有效记忆保留 |')
replace('docs/未完成事项.md','真实模型评分、人格/记忆/Skills、QQ、语音、数字人、正式玻璃UI和公网部署尚未完成。','人格/记忆/Skills技术交付见[0.6C记录](人格记忆与Skills交付记录.md)；真实模型评分、QQ、语音、数字人、正式玻璃UI和公网部署尚未完成。')

first('docs/开发缺口台账.md',status+' 最终证据见[0.6C交付记录](人格记忆与Skills交付记录.md)，下一步见[0.6D方案](0.6D整体联调执行方案.md)。')
row('docs/开发缺口台账.md','D11',f'| D11 | 两种提供方已接受控工具与普通聊天人格/记忆指令；Codex零环境13工具声明本机无登录验证通过；密钥留服务器 | 0.6C技术交付；真实服务E02/E03 | {proof}；真实生成/额度/速度未验；会话删除/归档/重命名/全文搜索未接，上下文40条/256KiB超限需新会话 |')
row('docs/开发缺口台账.md','D12','| D12 | 受控Agent、完整来源确认、双端回执和声明Skills技术交付；Skill版本/SHA/启用/工具白名单验证，仍无执行代码或自行确认权限。Agent2兼容门禁 | 0.6B/0.6C；0.6D补整体能力矩阵 | 真实50题理解仍待测；导入行纠错/独立记录原ID恢复继续业务页，动态网页/OCR/图片理解未接；禁用Skill不撤销普通Agent原有业务工具权限 |')
row('docs/开发缺口台账.md','D13','| D13 | 0.6C技术完成：固定女仆人格/狗修金、单用户原话自动提取、完整来源SHA/码点、关键词检索、冲突、更正/删除锁定、历史截止与在途隔离、双端管理和恢复 | 真实模型与体验待MAN-AI-04/05，0.6D联调 | 真实30召回≥90%，更正/删除各10全部通过；本批合成不填分。每次更正/删除全局旧聊天停止入模，其他有效记忆保留；未来新输入语义别名/关键词召回有限、成本待验；记忆无72小时一键撤销，需再次明确更正恢复，纳入0.6D操作矩阵。任务失败显式重试，不自动付费重跑 |')

old_d20=next(line for line in get('docs/开发缺口台账.md').splitlines() if line.startswith('| D20 |'))
row('docs/开发缺口台账.md','D20',old_d20.replace('全链路、能耗、长期稳定性未完成；',f'全链路、能耗、长期稳定性未完成；0.6C记忆整段跨端流程P95={cross["p95_ms"]:.2f}ms、最大{max(r["elapsed_ms"] for r in cross["rounds"]):.2f}ms，20轮全部保留；含生成/抽取/确认/导航，并发打包期间测得但未证明慢因，不能当纯同步SLA；'))

first('docs/人工验收清单.md',status+' 本批自动验证见[0.6C记录](人格记忆与Skills交付记录.md)；下面的真实设备/服务/体验验收仍逐项保留。')
row('docs/人工验收清单.md','MAN-AI-04','| MAN-AI-04 | 0.6C记忆功能完成；真实提供方已配置时执行；固定30召回/10更正/10删除语料与SHA已冻结 | 按独立种子跨会话测试；核对完整来源/码点，纠错删除后重开、旧聊天回填、关闭检索、备份恢复再问；检验冲突与新原话同义键 | 召回至少27/30，更正/删除各10全部不返回旧事实；旧聊天不重建；界面清楚告知全局历史截止，其他有效记忆保留；费用/未知用量准确 | 语料与种子SHA、50条原始问答/人工理由、来源/任务/抑制/回执、实际模型和包指纹 | 待实测 |')
row('docs/人工验收清单.md','MAN-AI-05','| MAN-AI-05 | 0.6C固定人格与本地声明Skills已实现；真实模型和用户体验条件具备 | 日常聊天、催促、失败解释、跨会话切模型；核对狗修金称呼和女仆语气；实际启停Skill、改包版本/SHA、断网与重开 | 人格稳定且用户可接受，不用语气掩盖失败；Skill须明确启用、变更撤权，业务仍确认；禁用不冒充撤销普通Agent全部权限 | 脱敏对话、用户意见、Skill版本/工具审计、启停和恢复录屏 | 待实测 |')

first('docs/下一批执行方案.md','更新于2026-12-03（Asia/Shanghai）。当前0.6C技术交付见[人格记忆与Skills交付记录](人格记忆与Skills交付记录.md)，下一步进入[0.6D整体联调与能力矩阵](0.6D整体联调执行方案.md)。先盘点操作矩阵，再并行后台/双端补缺口，最后跨模块故障、升级恢复和最终包交付。本文保留历史方案及N01～N09，原门槛、71项手测、21开发条目和7外部条件不变。')
replace('docs/Agent与模型执行方案.md','## 下一步0.6C可执行分块：固定人格、长期记忆与Skills','## 0.6C已执行分块：固定人格、长期记忆与Skills')
put('docs/Agent与模型执行方案.md',get('docs/Agent与模型执行方案.md')+'\n## 下一步0.6D\n\n本批技术交付见[人格记忆与Skills交付记录](人格记忆与Skills交付记录.md)，操作和保守历史截止规则见[运行说明](人格记忆与Skills运行说明.md)。下一批按[0.6D具体执行方案](0.6D整体联调执行方案.md)推进能力矩阵、既有接口缺口、三线并行修复、跨模块故障与最终交付；真实模型、S23等条件后补，不能因此给基准填通过。\n')

replace('README.md','本次因连接无读取权限尚未同步，以本地文档为准。','此前读取返回权限错误，本批未写入，以本地文档为准。')
replace('README.md','每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前批次 **0.6B业务Agent与确认执行** 已技术交付，版本0.6.0-alpha.2；最终包和测试见[Agent业务交付记录](docs/Agent业务交付记录.md)，使用见[Agent业务运行说明](docs/Agent业务运行说明.md)。下一步 **0.6C固定人格、长期记忆与Skills**，分块/并行分工及验收见[执行方案](docs/Agent与模型执行方案.md)。','每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.6C固定人格、长期记忆与Skills** 已技术交付，版本0.6.0-alpha.3；安装包和测试见[交付记录](docs/人格记忆与Skills交付记录.md)，使用见[运行说明](docs/人格记忆与Skills运行说明.md)。下一步 **0.6D整体联调与能力矩阵**，分块、并行分工与验收见[具体方案](docs/0.6D整体联调执行方案.md)。')
paras=get('README.md').split('\n\n')
idx=next(i for i,p in enumerate(paras) if p.startswith('本批后台558/558'))
paras[idx]=proof+'。'+metrics+'，仅作包含抽取与确认的诊断。已实现固定人格、自动记忆来源/纠错/删除、显式启停Skills；仍需真实模型评分、S23与人格体验，不能据合成服务宣布首版结项。'
put('README.md','\n\n'.join(paras))
first('docs/开发版使用说明.md','版本0.6.0-alpha.3。本批新增固定鲸鲸人格、自动长期记忆、来源/纠错/删除与本地Skills设置；原聊天和业务Agent保留，模型密钥和Codex登录仅在服务器。见[交付记录](人格记忆与Skills交付记录.md)和[运行说明](人格记忆与Skills运行说明.md)。QQ/语音/Live2D和正式玻璃UI仍在后续。')
text=get('docs/开发版使用说明.md').replace('0.6B 开发版','0.6C 开发版').replace('0.6.0-alpha.2','0.6.0-alpha.3').replace('chat2/agent1','chat2/agent2/memory1').replace('Windows本地schema升为7','Windows本地schema升为8').replace('本地SQLite升为schema8','本地SQLite升为schema9')
put('docs/开发版使用说明.md',text+'\n## 鲸鲸与记忆\n\nWindows打开设置中的“鲸鲸与记忆”；Android打开“更多→记忆、固定人格与 Skills”，查看人格、搜索记忆、完整原话、纠错删除与任务状态。两个Skills默认禁用，核对后可启用。更正/删除须确认，之后所有此前聊天仍可查看，但不再自动送入模型，其他有效记忆保留；暂停、历史回填和失败显式重试的费用语义见运行说明。\n')

record=['# 0.6C 固定人格、长期记忆与 Skills 交付记录','',status,'','## 可安装文件','','| 文件 | 字节数 | SHA-256 |','| --- | ---: | --- |']
for a in release['artifacts']: record.append(f"| [{Path(a['file']).name}](../{a['file']}) | {a['bytes']} | `{a['sha256']}` |")
record += ['', 'Android为开发签名包，S23按用户决定后验；Windows安装包和便携版均已核对最终源码。本机4180已升级schema8，未配置真实提供方时仍明确显示未配置。', '', '## 本批实现', '',
'- 固定原创鲸鲸人格：狗修金称呼、女仆秘书关系、适度吐槽催促，事实和确认规则优先；完成社区来源/许可复核。',
'- 用户原话自动提取、SHA与Unicode码点来源、冲突和有效记忆检索；任务暂停、历史分批回填、失败显式重试及真实用量/未知状态。',
'- 更正/删除锁定及独立抑制记录、全局历史截止、在途回复/提取作废；旧聊天和审计仍可看，其他有效记忆保留。',
'- 双端记忆管理页、完整来源与确认、离线缓存、独立scope/device/epoch、旧回执与新状态隔离。',
'- 两个声明式本地Skills默认禁用；启用、版本/SHA和工具白名单受控，复用原业务确认，不运行第三方代码。',
'', '详细操作和边界见[运行说明](人格记忆与Skills运行说明.md)，研究见[社区来源](人格与记忆社区研究.md)，固定协议见[memory1](../foundation/contracts/memory-protocol.md)。', '', '## 实际验证', '', '| 验证 | 结果与范围 | 证据 |', '| --- | --- | --- |',
f'| 后台最终全量 | {bt}/{bt}通过；保留旧业务/聊天/Agent，新增记忆51项和包/提供方/基准检查 | [verification](../foundation/evidence/{VERSION}/verification.json)、[TAP](../foundation/evidence/{VERSION}/tests.tap) |',
f'| 独立HTTP链路 | 记忆17项、Agent14项、聊天10项；实际本机HTTP/SSE与生产适配器、SQLite和备份恢复，模型回复为合成 | [记忆](../foundation/evidence/{VERSION}/memory-integration.json)、[Agent](../foundation/evidence/{VERSION}/agent-integration.json)、[聊天](../foundation/evidence/{VERSION}/chat-integration.json) |',
f'| Codex本机探针 | 固定0.163.0、两次无登录握手与13工具thread/start通过；零模型turn | [probe](../foundation/evidence/{VERSION}/codex-agent-probe.json) |',
f'| Windows最终包 | {wt}项Node；记忆原生{len(native["checks"])}个显式检查，旧聊天/Agent/业务回归；强退恢复范围以原始报告为准 | [记忆原生](../apps/windows/evidence/{VERSION}/memory-verification.json)、[TAP](../apps/windows/evidence/{VERSION}/tests.tap) |',
f'| Android最终包 | 最终APK直跑{at}项；同轮复用{android["same_session_reused_assertions"]}项，真机未测 | [verification](../apps/android/evidence/{VERSION}/verification.json)、[构建](../apps/android/evidence/{VERSION}/build.json) |',
f'| 最终双端交叉 | {metrics}；实际完整来源与更正/删除确认、同步抑制记录，另取消/暂停/Skills。Agent旧流程20轮回归通过 | [记忆cross](../foundation/evidence/{VERSION}/memory-cross.json)、[Agentcross](../foundation/evidence/{VERSION}/agent-cross.json) |',
f'| 升级与交付 | 本机schema7→8旧行保留9项；启动8项；Windows安装{len(installation["checks"])}项；完整ZIP/APK/源码指纹一致 | [refresh](../foundation/evidence/{VERSION}/local-refresh.json)、[launcher](../foundation/evidence/{VERSION}/launcher.json)、[installation](../apps/windows/evidence/{VERSION}/installation.json)、[release](../foundation/evidence/{VERSION}/release.json) |',
'', f"后台冻结SHA：`{backend['build_sha256']}`。记忆cross run：`{cross['run_id']}`，Agent回归run：`{agent_cross['run_id']}`。跨端耗时包含合成模型生成/抽取、页面导航和确认，不能代替真实模型延迟或纯业务同步≤5秒目标。", '',
'真实模型记忆基准30召回/10更正/10删除已先行冻结，SHA `fa77996155bb5b78e41c956a1c13f09167ea177b764b3505b30fa6c5684fb90c`，仍未评分。评分器测试与合成输出不是模型召回成绩。', '', '## 修复与保留限制', '',
'实现中补齐普通聊天的人格/记忆指令转发、完整事实按剩余上下文预算加入、超时与暂停的明确终态、包ID冲突拒绝和严格字段校验。原生确认置于完整预览后，实体ID与测试桥请求ID分离。独立复核还发现textContent会包含折叠来源/JSON的验收盲点，已改实际innerText与点击展开全文，加入不在引用片段中的原文前缀负例后重新冻结并回归；旧候选保留，不作最终证据。初轮旧测试schema/协议期望与启动脚本编码问题已修复后复验；失败及历史测试目录保留。',
'', '记忆采用关键词检索；模型是否准确提取、未来新输入同义键合并、人格体验和成本仍待真实服务。每次更正/删除使全部此前聊天停止自动进入模型，用户需重新说明未记住的旧背景。已删除记忆保留审计，不等于物理清除聊天/备份，也没有套用业务72小时撤销。',
'', 'Skills按工具名称控制；普通Agent原有12项业务工具仍可用。导入行纠错和独立记录原ID恢复继续在业务页，0.6D补矩阵与明确缺口。动态/登录网页、OCR/图片理解、QQ、语音、Live2D、正式玻璃UI、公网部署和30天使用仍未完成。',
'', 'S23、真实流水与旧大历史中止/慢轮问题继续保留D20等原条目；21个开发ID、7个外部条件、71项手测没有删除或自动通过。实际本机升级源库业务数据为空，丰富历史迁移由独立合成库测试，不混淆证据。',
'', '## 清单与下一步', '',
'本地README、交付记录、缺口、手测和下一阶段方案已同步。项目Page此前返回`page_read_forbidden`，本批未写入，后续恢复授权连接后再同步；以本地文档为最新状态。',
'', '下一步按[0.6D具体执行方案](0.6D整体联调执行方案.md)：先冻结操作与提供方能力矩阵，再并行后台/Windows/Android补可复用接口的缺口，随后跨模块故障、升级/恢复和最终包核对。通过标准为未确认零写入、重复请求零重复、完整影响与真实结果一致、旧业务回归通过；真实模型/S23条件可后补，不阻塞独立开发。完成后再进入0.7语音、数字人与QQ远程运行。', '']
put('docs/人格记忆与Skills交付记录.md','\n'.join(record))

ids={}
for name in ['docs/开发缺口台账.md','docs/人工验收清单.md']:
    pattern=r'^\| ((?:D\d\d|E\d\d|MAN-[A-Z]+-\d\d)) \|'
    ids[name]=set(re.findall(pattern,(ROOT/name).read_text('utf-8'),re.M))
    assert ids[name] == set(re.findall(pattern,files[name],re.M))
for name,text in files.items(): (ROOT/name).write_text(text,'utf-8')
print(json.dumps({'updated':list(files),'manual_ids':len(ids['docs/人工验收清单.md']),'gap_ids':len(ids['docs/开发缺口台账.md'])},ensure_ascii=False))

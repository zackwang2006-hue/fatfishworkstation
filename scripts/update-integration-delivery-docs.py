"""One-shot alpha.4 delivery text, only after strict release verification passes."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
V='0.6.0-alpha.4'
E=ROOT/'foundation/evidence'/V
load=lambda p:json.loads(p.read_text('utf-8'))
r=load(E/'release.json')
assert r['passed'] and r['version']==V
cross={name:load(E/(name+'-cross.json')) for name in ['agent','memory','integration']}
assert all(v['passed'] and len(v['rounds'])==20 for v in cross.values())
backend=r['backend_evidence']; win=r['windows_evidence']; android=r['android_evidence']
status=f'更新于2026-12-03（Asia/Shanghai）。当前版本{V}，0.6D整体联调与能力矩阵已完成技术交付；下一步0.7A语音输入与确认。第一阶段、第二阶段仍未整体放行，第一版未结项。21个开发条目、7项外部条件、71项手测继续保留，真实模型Agent与记忆各50题、S23、真实流水/OCR、完整50,000行客户端及长期运行仍待验。'
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md']:
    p=ROOT/'docs'/name;s=p.read_text('utf-8');lines=s.splitlines();lines[2]=status+' 证据见[整体联调交付记录](整体联调交付记录.md)，下一步见[0.7A方案](0.7A语音输入执行方案.md)。';s='\n'.join(lines)+'\n'
    s=s.replace('本批见[人格记忆与Skills交付记录](人格记忆与Skills交付记录.md)，下一步见[0.6D执行方案](0.6D整体联调执行方案.md)','本批见[整体联调交付记录](整体联调交付记录.md)，下一步见[0.7A执行方案](0.7A语音输入执行方案.md)')
    s=s.replace('导入行纠错/独立记录原ID恢复继续业务页','0.6D已补受控导入行纠错/独立记录原ID恢复').replace('导入行纠错/独立原ID恢复仍走业务页，0.6D补矩阵和缺口','0.6D已补受控导入行纠错/独立原ID恢复及操作矩阵').replace('Agent2兼容门禁','Agent3兼容门禁').replace('0.6B/0.6C；0.6D补整体能力矩阵','0.6B/0.6C/0.6D技术交付')
    p.write_text(s,'utf-8')
p=ROOT/'docs/服务器模型与聊天运行说明.md';s=p.read_text('utf-8').replace('当前版本为0.6.0-alpha.3；','当前版本为0.6.0-alpha.4；新操作与恢复边界见[0.6D运行说明](整体联调运行说明.md)，');p.write_text(s,'utf-8')
p=ROOT/'docs/Agent与模型执行方案.md';s=p.read_text('utf-8');a=s.index('## 下一步0.6D');s=s[:a]+'## 0.6D交付与下一步\n\n本批技术交付见[整体联调交付记录](整体联调交付记录.md)，完整操作与保留限制见[能力矩阵](0.6D能力矩阵.md)。下一批按[0.7A语音输入方案](0.7A语音输入执行方案.md)推进显式录音、可编辑转写与原受控确认链路；真实模型、S23等条件后补，不能因此给基准填通过。\n';p.write_text(s,'utf-8')
p=ROOT/'README.md';s=p.read_text('utf-8');a=s.index('每次任务完成后汇报');b=s.index('\n0.4历史',a)
s=s[:a]+f'''每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.6D整体联调与能力矩阵** 已技术交付，版本{V}；安装包与测试见[交付记录](docs/整体联调交付记录.md)，使用见[运行说明](docs/整体联调运行说明.md)。下一步 **0.7A语音输入与确认**，实施步骤和验收见[具体方案](docs/0.7A语音输入执行方案.md)。

后台{backend['tests']}/{backend['tests']}、Windows {win['node_tests']}项Node及原生流程通过，Android最终包直跑{android['final_app_code_assertions']}项。新增原ID恢复和单行流水纠错，两端完整预览后确认；修复设备身份与来源截止保护。三套跨端各20轮，均保留分段耗时；真实模型与S23未验，不能据合成流程宣布首版结项。
''' + s[b:];p.write_text(s,'utf-8')
p=ROOT/'docs/下一批执行方案.md';s=p.read_text('utf-8');lines=s.splitlines();lines[2]='更新于2026-12-03（Asia/Shanghai）。当前0.6D技术交付见[整体联调交付记录](整体联调交付记录.md)，下一步进入[0.7A语音输入与确认](0.7A语音输入执行方案.md)。先固定独立转写接口，再双端录音与文字核对，最后接入现有受控Agent确认链路。本文保留历史方案与原验收ID，真机与外部条件不自动放行。';p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'docs/开发版使用说明.md';s=p.read_text('utf-8').replace('0.6C 开发版','0.6D 开发版').replace('0.6.0-alpha.3',V).replace('chat2/agent2/memory1','chat2/agent3/memory1').replace('本批Windows本地schema升为8','本批Windows本地schema升为9');lines=s.splitlines();lines[2]=f'版本{V}。本批新增AI受控原ID恢复、单行流水纠错、设备身份保护及恢复后最新预览同步；固定人格、长期记忆和Skills继续保留。见[交付记录](整体联调交付记录.md)、[运行说明](整体联调运行说明.md)和[能力矩阵](0.6D能力矩阵.md)。QQ/语音/Live2D和正式玻璃UI仍在后续。';p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'docs/整体联调运行说明.md';s=p.read_text('utf-8').replace('候选行为','行为').replace('是否已交付以','最终证据见');p.write_text(s,'utf-8')
p=ROOT/'docs/0.6D能力矩阵.md';s=p.read_text('utf-8').replace('（实施中）','（0.6.0-alpha.4）').replace('基线为0.6.0-alpha.3。此表区分已有能力与本批待实现，不代表0.6D已验收。原始证据见[0.6C交付记录](人格记忆与Skills交付记录.md)。','本批技术交付及最终验证见[整体联调交付记录](整体联调交付记录.md)。基线历史见[0.6C交付记录](人格记忆与Skills交付记录.md)，真实模型与真机仍待验。').replace('本批缺口','本批变化/保留限制').replace('原ID恢复走业务页','双端/受控原ID恢复').replace('新增提案须先冻结契约，再更新双端','新增提案已按Agent3冻结契约并更新双端').replace('以下为候选实现范围，最终证据待交付记录绑定。','以下范围已绑定最终交付证据；真实理解和使用体验仍需人工验收。').replace('联调新增发现（未验收）','联调发现与修复范围');p.write_text(s,'utf-8')
artifacts='\n'.join(f"| [{Path(a['file']).name}](../{a['file']}) | {a['bytes']} | `{a['sha256']}` |" for a in r['artifacts'])
timings='\n'.join(f"| {name} | {v['run_id']} | {v['p95_ms']} | {max(x['elapsed_ms'] for x in v['rounds'])} |" for name,v in cross.items())
record=f'''# 0.6D 整体联调交付记录

2026-12-03，版本{V}技术交付完成。该结论限于本地后台、Windows最终包、Android模拟器及明确合成提供方；第一版尚未结项，真实模型、S23和长期稳定使用不在自动通过范围。

## 本批结果

- AI可提出原ID恢复、读取完整导入原行并提出单行纠错。双端展示完整来源、版本及修改前后内容，确认才执行；纠错只生成核对修订，整批入账仍单独确认。新修订撤销不覆盖之后修改。
- Agent缓存与未决请求绑定权威设备身份和原凭据；换凭据后旧预览不可借新身份执行。旧历史保留只读。记忆历史截止同时限制旧URL/附件授权，明确新输入可重新提供来源。
- 修复故障恢复后账单批次缓存可能过期的问题：恢复后GET当前批次与行，不重复POST原决定。跨模块覆盖活动链接→完成→独立成就确认、笔记→地图引用、原行纠错与撤销、记忆更正/删除及Skills授权边界。
- 完整操作范围和仍未开放能力见[能力矩阵](0.6D能力矩阵.md)，使用与恢复边界见[运行说明](整体联调运行说明.md)。

## 最终验证

后台{backend['tests']}/{backend['tests']}，零失败/跳过，冻结101输入SHA `{backend['build_sha256']}`。HTTP Agent18、记忆17、聊天10通过；实际Codex CLI 0.163.0接受16个动态工具，未登录、未发起真实模型生成，不能作为真实理解能力证明。

Windows {win['node_tests']}项Node、30项Agent原生、24项记忆原生、20份聊天草稿及10项旧原生流程通过。48文件冻结SHA `{win['frozen_aggregate']}`。聊天保存517.80～552.87ms，强制关闭后完整原文和请求ID恢复。安装/升级/锁定卸载失败恢复与保留数据共93项全部通过。

Android最终包直接运行{android['final_app_code_assertions']}项；复用断言计数为{android['same_turn_reused_assertions']}同轮、{android['historical_reused_assertions']}历史。其中包含D20旧大历史副本4项，另见下文展开，不重复相加。S23未实测；模拟器不替代收音、锁屏通知、省电、系统回收和真实输入法体验。

三套实际双端跨端各20轮，每方向10轮；新增两类提案各方向各5轮，全部完整预览、确认前零业务写入、当前缓存对账及另一端撤销通过。下表毫秒数包含合成生成/提取、导航、完整审阅、确认和同步；无慢样本剔除，不是纯同步SLA。

| 流程 | run_id | 整段P95 ms | 最大 ms |
| --- | --- | --- | --- |
{timings}

请求分段和服务端时间保留于原始JSON。新增Dcross约440秒10196次HTTP全部200，服务端最长57.99ms；已定位Windows四域独立自然轮询重复能力探测/目录/feed，不能把高请求率外推为空闲基准。状态观察桥没有调用HTTP强制刷新，打开审阅/确认仍执行正常最新版本请求。D20性能仍开放，需合并能力缓存和调度后单独复测。

## 安装包

| 文件 | 字节 | SHA-256 |
| --- | --- | --- |
{artifacts}

安装器为开发版，后台单独运行。APK为开发签名；手机不需要CLI登录。Windows本地schema9、Android本地schema9；HTTP4/chat2/agent3/memory1。旧包保留历史，不支持新库的旧程序不得直接写新库。

## 升级、恢复与失败记录

本机4180已先停自有后台、创建一致性快照后从schema8升级到9；所有旧表、行、序列、epoch和原设备凭据保留，后台健康。原库业务记录0、设备1，此证据不能代替有数据历史迁移测试；丰富历史由独立自动场景验证。

快照位于`foundation/data/upgrade-backups/46cc4dd2-1ac1-4889-b68a-976a0ea7a394`，原库SHA `73d5205918655f4fb42e869065b95e2383f8d1500e9d7d45fdf664077722cccd`。恢复应停服务，使用完整备份/附件清单和对应版本，按恢复流程重新配对；不得只修改schema号降级。Windows原schema8 Agent表原样保留为legacy表，新身份表不认领未知来源旧请求。

保留早期旧版本断言失败、受负载影响的定时fixture、截图后台帧等待、HTTP重启观察竞态和账单恢复缓存故障证据；最终通过均绑定当前源与安装包，未覆盖历史失败。候选D20中止与最终复现单列，不把人工停止误报为自主崩溃或OOM。

## 缺口与下一步

真实Agent50题和记忆50题仍未评分；S23、五来源真实流水模板、OCR、完整50,000行客户端、8小时/30天稳定性及真实费用仍待验。QQ、远程电脑、语音、Live2D和正式玻璃UI继续后续批次。21项开发条目、7项外部条件、71项手测均保留。

下一步按[0.7A语音输入方案](0.7A语音输入执行方案.md)：独立转写接口与能力配置→双端显式录音和可编辑文字核对→复用聊天与逐次业务确认→故障/取消/离线草稿与最终包验收。真实识别质量单列，不假定Codex订阅包含转写；语音唤醒、语音回复及数字人不混称本批已完成。

此前Page读取返回`page_read_forbidden`，本批未写Page、未绕过权限；本地文档为准。

## 证据索引

- [严格交付校验](../foundation/evidence/{V}/release.json)、[后台验收](../foundation/evidence/{V}/verification.json)、[HTTP跨模块](../foundation/evidence/{V}/agent-integration.json)、[记忆HTTP](../foundation/evidence/{V}/memory-integration.json)、[聊天HTTP](../foundation/evidence/{V}/chat-integration.json)。
- [新提案双端20轮](../foundation/evidence/{V}/integration-cross.json)、[Agent双端20轮](../foundation/evidence/{V}/agent-cross.json)、[记忆双端20轮](../foundation/evidence/{V}/memory-cross.json)。
- [Windows最终验证](../apps/windows/evidence/{V}/release-verification.json)、[安装升级93项](../apps/windows/evidence/{V}/installation.json)、[Android最终验证](../apps/android/evidence/{V}/verification.json)、[D20完整旧历史复现](../apps/android/evidence/{V}/large-history-reproduction.json)。
'''
d20=load(ROOT/'apps/android/evidence'/V/'large-history-reproduction.json')
assert d20['status']=='passed' and d20['original_before']==d20['original_after'] and d20['final_direct_checks']==4
d20text=f"0.6D用原439记录/702变更/708命令/10提案、34.25MiB库及完整附件的独立副本复现。定位到单ID读取反复materialize全库，改为按ID读取并保留原回执/撤销语义。最终同源APK直跑4项全部通过，耗时{d20['final_candidate']['elapsed_ms']/1000:.2f}秒；原DB/WAL/SHM三个SHA前后不变。较早候选133.35秒单列，基线只完成2项后限时人工停止，不能称为OOM；运行负载不同，不把两次时间比当严格性能提升倍率。100条完整富文本CRUD/四次SQLite重开、原ID恢复/回执丢失/旧版本拒绝、图片坏缓存修复及资料引用独立性均通过。该复现缺口已补，50,000账目客户端、四域重复轮询、交互SLA和8小时/30天仍开放。"
record=record.replace('## 安装包','## D20旧历史复现\n\n'+d20text+'\n\n## 安装包')
(ROOT/'docs/整体联调交付记录.md').write_text(record,'utf-8')
for name in ['开发缺口台账.md','未完成事项.md','人工验收清单.md']:
    p=ROOT/'docs'/name;s=p.read_text('utf-8');s+='\n## 0.6D规模复现更新\n\n'+d20text+' 证据见[整体联调交付记录](整体联调交付记录.md)及[D20最终原始报告](../apps/android/evidence/'+V+'/large-history-reproduction.json)。历史中止记录仍保留，不覆盖原证据。\n';s=s.replace('根因待定位；独立小fixture通过不替代它','0.6D已完成同一旧库副本复现与修复（见文末更新）；独立小fixture通过不替代它').replace('库/WAL及日志保留，原因待定位；','库/WAL及日志保留，0.6D同库副本复现结果见文末更新；');p.write_text(s,'utf-8')
p=ROOT/'docs/0.6D能力矩阵.md';s=p.read_text('utf-8').replace('需补身份绑定','已补身份绑定').replace('记忆历史截止点还需覆盖Agent来源授权','记忆历史截止点已覆盖Agent来源授权');p.write_text(s,'utf-8')
print('Updated current status, final delivery record and measured D20 evidence. Run documentation verifier next.')

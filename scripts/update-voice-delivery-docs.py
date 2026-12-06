"""Publish the voice delivery index only after final release gates pass."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
V='0.7.0-alpha.1'
E=ROOT/'foundation/evidence'/V
load=lambda p:json.loads(p.read_text('utf-8-sig'))
r=load(E/'release.json')
assert r['passed'] and r['version']==V
negative=load(E/'release-negative.json')
assert negative['passed'] and negative['unmodified_read_only_baseline_passed'] and negative['real_evidence_unchanged'] and len(negative['checks'])==18
cross={name:load(E/(name+'-cross.json')) for name in ['voice','agent','memory','integration']}
assert all(x['passed'] and len(x['rounds'])==20 for x in cross.values())
assert cross['voice']['real_asr_tested'] is False and cross['voice']['asr_calls']==20
b,w,a=r['backend_evidence'],r['windows_evidence'],r['android_evidence']
status=f'更新于2026-12-04（Asia/Shanghai）。当前版本{V}，0.7A语音输入与确认已完成技术交付；下一步0.7B语音唤醒可行性与Windows接入。第一版未结项；21个开发条目、7项外部条件、71项手测继续保留。真实ASR50段、Agent与记忆真实模型评分、S23、真实流水/OCR、完整50,000行客户端及长期运行仍待验。'
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md']:
 p=ROOT/'docs'/name;s=p.read_text('utf-8');lines=s.splitlines();lines[2]=status+' 证据见[语音输入交付记录](0.7A实施与验收记录.md)，下一步见[0.7B方案](0.7B语音唤醒执行方案.md)。';s='\n'.join(lines)+'\n'
 s=s.replace('本批见[整体联调交付记录](整体联调交付记录.md)，下一步见[0.7A执行方案](0.7A语音输入执行方案.md)','本批见[语音输入交付记录](0.7A实施与验收记录.md)，下一步见[0.7B执行方案](0.7B语音唤醒执行方案.md)')
 lines=s.splitlines()
 for i,line in enumerate(lines):
  if line.startswith('| D15 |'):lines[i]='| D15 | 0.7A显式语音输入技术交付：独立服务器ASR、双端录音/取消、完整编辑、确认只填原草稿，再发送及业务确认；语音唤醒未实现 | 0.7A技术交付；真实50段待MAN-AI-06，唤醒按0.7B | 合成音频不代表识别质量；真实普通话、S23、麦克风/蓝牙/锁屏仍待验；语音回复暂缓 |'
  elif line.startswith('| E02 |'):lines[i]='| E02 | 可用的真实Base URL聊天服务与独立ASR服务 | 文字/工具/人格/记忆及0.7A multipart转写适配已实现，实际本机HTTP故障链路通过；真实服务未验 | 安全配置后跑Agent与记忆各50题、ASR50段及真实流式/取消/限流/用量；Codex聊天订阅不视为ASR额度，密钥不发聊天 |'
  elif line.startswith('| E03 |'):lines[i]=line.replace('13工具','16工具')
  elif line.startswith('| D21 |') and '0.7A已记录旧测试误写' not in line:lines[i]=line.replace('发布候选与完整恢复交付未完成','发布候选与完整恢复交付未完成；0.7A已记录旧测试误写0.6D人生地图顶层耗时报告，原最终副本不可独立复验，禁止以候选替代；当前报告目录及指纹绑定已修')
  elif line.startswith('| D20 |') and '0.7A四套各20轮' not in line:lines[i]=line.replace('全链路、能耗、长期稳定性未完成','全链路、能耗、长期稳定性未完成；0.7A四套各20轮完整耗时见新交付记录，全部慢轮保留，未声明满足纯同步SLA')
  elif line.startswith('| MAN-AI-02 |'):lines[i]=line.replace('语音入口待0.7','0.7A语音入口已接通，真实语音理解待验').replace('语音完成后补同语义入口','用真实语音补同语义入口').replace('待实测（语音子项待功能）','待实测')
  elif line.startswith('| MAN-AI-06 |'):lines[i]=line.replace('有人工参考转写','已冻结50条提示及评分器；实际人声参考转写待采集').replace('待功能后实测','待实测')
 p.write_text('\n'.join(lines)+'\n','utf-8')

p=ROOT/'README.md';s=p.read_text('utf-8');start=s.index('每次任务完成后汇报');end=s.index('\n0.4历史',start)
s=s[:start]+f'''每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.7A语音输入与确认** 已技术交付，版本{V}；安装包及证据见[交付记录](docs/0.7A实施与验收记录.md)，配置与操作见[运行说明](docs/语音输入运行说明.md)。下一步按[0.7B方案](docs/0.7B语音唤醒执行方案.md)验证本地唤醒并接入Windows。

后台{b['tests']}/{b['tests']}、Windows {w['node_tests']}项Node及原生流程、Android最终包{a['final_app_code_assertions']}项通过。四套跨端各20轮；语音经编辑、填入、发送后才进入受控Agent确认。真实ASR未评分，S23和真实模型仍待验，不能据合成流程宣布首版结项。
''' +s[end:];p.write_text(s,'utf-8')
p=ROOT/'docs/下一批执行方案.md';lines=p.read_text('utf-8').splitlines();lines[2]='更新于2026-12-04（Asia/Shanghai）。当前0.7A技术交付见[语音输入交付记录](0.7A实施与验收记录.md)，下一步按[0.7B方案](0.7B语音唤醒执行方案.md)调研本地中文唤醒、固定状态机和资源门槛，再接入Windows显式开关与原录音确认流程。本文保留历史方案和原验收ID。';p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'docs/开发版使用说明.md';s=p.read_text('utf-8').replace('0.6D 开发版','0.7A 开发版').replace('0.6.0-alpha.4',V).replace('chat2/agent3/memory1','chat2/agent3/memory1，语音使用voice1').replace('本批Windows本地schema升为9','本批Windows本地schema仍为9').replace('本地SQLite升为schema9','本地SQLite仍为schema9');lines=s.splitlines();lines[2]=f'版本{V}。新增独立服务器语音转写与双端显式录音；完整编辑后确认填入草稿，再手动发送及确认业务。见[交付记录](0.7A实施与验收记录.md)和[语音运行说明](语音输入运行说明.md)。唤醒、QQ、Live2D与正式玻璃UI继续后续批次。';p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'docs/语音输入运行说明.md';s=p.read_text('utf-8').replace('0.7A 候选功能','0.7A 功能');p.write_text(s,'utf-8')
artifacts='\n'.join(f"| [{Path(x['file']).name}](../{x['file']}) | {x['bytes']} | `{x['sha256']}` |" for x in r['artifacts'])
timings='\n'.join(f"| {name} | {x['run_id']} | {x['p95_ms']} | {max(y['elapsed_ms'] for y in x['rounds'])} |" for name,x in cross.items())
record=f'''# 0.7A 语音输入实施与验收记录

2026-12-04，版本{V}技术交付完成。结论限于本地后台、Windows最终包、Android模拟器和明确合成音源/服务。第一版未结项，真实普通话、服务费用、S23与长期稳定运行仍待验。

## 已交付

独立服务器ASR配置，100毫秒～60秒、16kHz单声道PCM WAV。创建、上传、开始转写分离，固定请求与设备/epoch绑定；开始才调用识别服务，丢回执查询原任务，取消或重启不自动重新付费。原音频后台仅RAM暂存，终态清理，不进入附件和备份；不声称安全物理擦除。

双端显式开始/停止/取消、权限引导、完整转写和编辑、原草稿与填入后全文核对。确认绑定已审阅内容并原子填入原聊天草稿，保留附件与聊天模型，已变化草稿拒绝覆盖；再由用户发送，日程/账单仍另行确认。未发送识别文本不生成聊天、记忆或业务记录。语音回复、常驻唤醒、Live2D、QQ继续后续批次。

## 最终证据

后台{b['tests']}/{b['tests']}通过，源指纹 `{b['build_sha256']}`。独立真实HTTP multipart语音13项、原Agent18项、记忆17项、聊天10项回归通过；实际Codex CLI握手接受16工具，无登录、无真实生成。Windows {w['node_tests']}项Node及本批原生录音/恢复流程，Android最终包{a['final_app_code_assertions']}项；详见[严格发布报告](../foundation/evidence/{V}/release.json)，不重复相加原生子项。完整正常门禁、18项只读负例、最终正常门禁依次通过；负例先验证未修改证据的完整基线，所有真实证据保持不变，见[负例报告](../foundation/evidence/{V}/release-negative.json)。

新语音20轮（每端发起10轮）：实际录音管线→合成ASR完整文字→编辑→确认仅填原草稿→原聊天发送→另一端完整审阅并确认→源端同步完整日程。20次识别、40次合成Agent调用；校验真实PCM非空、音频摘要、原文与编辑文摘要及最终完整业务缓存。旧Agent、记忆、恢复/流水纠错各20轮在最终包重跑。

| 流程 | 运行ID | P95毫秒 | 最大毫秒 |
| --- | --- | ---: | ---: |
{timings}

Android最终20份语音保存504–600ms，记忆512–722ms，聊天503–527ms，均另有强退重开核对。保留旧大历史库的独立副本再次通过4项验证，63907.1902ms，原DB/WAL/SHM哈希不变；负载和测量环境有差异，不据此宣称固定提速比例。

耗时包含录音、编辑、生成、原生导航、确认与观察开销，仅作诊断，不等于纯同步SLA。D20重复探测、客户端规模和长期性能继续保留，不因新功能测试关闭。

实际后台完成schema9→10快照升级，原表结构/行、metadata、序列、设备、epoch和附件逐项保留，只新增两张空语音表；原凭据有效。该本机开发库为0条业务、1台设备，不冒充丰富历史迁移；有内容迁移由隔离回归另验。双端本地仍schema9。安装/升级、启动器和最终源/包指纹由严格发布门禁核对。旧安装包、候选、失败现场及人工待办继续保留；历史报告误写限制见下文。

## 修复与失败记录

本批补上确认快照绑定，防止核对后另一页面修改转写或原草稿，旧确认却写入新内容；完成后录音辅助文案不再残留“正在提交”。Android保留20草稿测试中第12份1045ms失败，随后减少无变化整页重绘；最终落盘计时包含输入排队，取SQLite返回后的真实完成时间，另记录观察延迟，仍核对挂载全文和新连接读取的完整数据，不降低1秒门槛。Android超长编辑完整保留本机，填入聊天仍校验16KiB上限并拒绝截断。早期测试驱动的页面/权限/生命周期时序失败也保留，不当作产品成功。

Windows两项旧Node测试的输出目录曾写死为0.6.0-alpha.4，本轮误写历史报告。账单报告内容与旧provenance一致；上一版顶层 `life-500-sync.json` 的原最终耗时没有独立SHA或可找回副本，不能独立复验，旧候选不能冒充原final。目录已改为当前包版本并重跑本批测试；事件、误写副本和可用旧候选见[事件记录](../apps/windows/evidence/{V}/historical-report-output-incident.json)。其他旧包、源码及原生报告仍保留。本批发布门禁另绑定当前人生地图报告，防止相同漏项。

语音跨端首次运行前9轮通过，第10轮Android发送前界面一致性检查失败。设备库与服务器核对确认完整草稿及原编号保留、没有第10轮发送或业务写入；生命周期日志支持返回动画/结果回调尚未完成的驱动时序。首轮原失败response未落盘，不能声称还原瞬间UI。主线测试改为先保存失败response，仅对明确发生在发送按钮之前的该错误等待真实页面、完整草稿和6表写计数一致，再点击原发送按钮，不重试模型或业务；其他错误仍失败。第二次运行又因根测试脚本误要求Android草稿包含conversation_id而超时；完整失败response已显示真实输入与草稿一致。等待条件已按实际契约绑定页面和语音会话标识，原草稿六字段保持完整比较，超时也保留最后观察。双端APK未改，最终另跑完整20轮，逐轮记录等待情况，本次全部为null，未触发该分支。另以当前harness原函数完成7项显式fake RPC/clock/counter正负验证，报告明确native_tested=false，不冒充原生覆盖；未来触发时须保存完整证明和SHA。见[只读诊断](../apps/android/evidence/{V}/voice-cross-return-diagnosis.json)。

记忆跨端首轮2轮后发生测试控制HTTP超时，原报告c6a3f9e6及日志保留；已完成的1241条业务HTTP全为200，最长358.5ms，但这些统计不覆盖控制端口及未完成请求，根因未定。同一冻结源和原超时门槛下完整重跑20轮，未删掉原失败。此限制与长耗时样本继续归入D20，不声称长期稳定性已经验收。

恢复/流水纠错跨端首次在第13轮Android预览超时，前12轮已完成，未执行第13轮确认。日志显示页面出现，但不能证明完整预览就绪；原脚本与现场保留。诊断发现外层15秒等待短于内部预览允许的20秒及导航开销，测试改为记录原15秒界限，并只等待同一请求至35秒，绝不重发操作。最终20轮共保留{len(cross['integration']['review_observations'])}份原始Android预览响应，其中{sum(x['original_deadline_exceeded'] for x in cross['integration']['review_observations'])}份超过原15秒界限；通过不代表15秒性能达标，也不能据此确认原超时根因。另保留启动前ADB失败记录，模拟器系统查询无响应后对同一AVD冷启动，未清除数据；安装包保持不变。

## 安装包

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
{artifacts}

## 保留缺口与下一步

当前本机后台配置的真实ASR为0个，实际转写需先按运行说明配置服务器服务；真实ASR50段仍未评分，固定语料与方法见[质量验收](0.7A语音识别质量验收.md)；真实Agent与记忆模型评分、S23收音/蓝牙/锁屏/通知、真实流水/OCR、公网服务器、QQ、Live2D、唤醒、玻璃UI/壁纸和长期运行继续原台账。21个开发ID、7个外部条件、71个手测ID完整保留。此前Page返回 `page_read_forbidden`，本批未绕过权限或写入旧Page，以本地文档为准。

下一步按[0.7B语音唤醒方案](0.7B语音唤醒执行方案.md)：先调研可运行的本地中文检测及许可，再验证资源、开关、停止和故障边界，最后复用0.7A录音与确认链路。30次真人唤醒及2小时背景误触发单独验收；模型条件不足则记录证据，继续不依赖它的数字人工作。
'''
(ROOT/'docs/0.7A实施与验收记录.md').write_text(record,'utf-8')
print('Updated voice delivery documents after strict release passed.')

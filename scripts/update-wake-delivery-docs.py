import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
E=ROOT/'apps/windows/evidence/0.7.0-alpha.2'
load=lambda p:json.loads(p.read_text('utf-8-sig'))
r=load(E/'release.json');negative=load(E/'release-negative.json');assert r['passed'] and negative['passed'] and len(negative['checks'])==5
n=load(E/'wake-native.json');model=load(E/'wake-model.json');voice=load(E/'voice-verification.json')
status='更新于2026-12-04。0.7B Windows本地语音唤醒技术交付，Windows 0.7.0-alpha.2；后台/Android保持0.7.0-alpha.1。下一步0.7C数字人与桌面悬浮。首版未结项；21个开发条目、7项外部条件、71项手测保留，真人唤醒、真实ASR、S23和长时性能仍待验。'
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md']:
 p=ROOT/'docs'/name;lines=p.read_text('utf-8').splitlines();lines[2]=status+' 见[本批交付](0.7B实施与验收记录.md)及[下一步方案](0.7C数字人与桌面悬浮执行方案.md)。'
 for i,line in enumerate(lines):
  if line.startswith('| D15 |'):lines[i]='| D15 | 0.7A双端语音输入及0.7B Windows本地唤醒技术交付；唤醒一次停止，打开原语音页，录音/发送/业务仍明确确认 | 真实ASR待MAN-AI-06；真人唤醒待MAN-AI-07 | 30次真人、2小时背景、蓝牙/权限/休眠/8小时资源待验；每分钟检测特征重置附近漏检风险记录；Android不做后台唤醒，语音回复暂缓 |'
  if line.startswith('| D14 |'):lines[i]=line.replace('| 0.7 |','| 下一步0.7C |')
  if line.startswith('| MAN-AI-07 |'):lines[i]=line.replace('待功能后实测','待实测').replace('Windows 30 次唤醒','Windows每次手动重新开启后做30次唤醒').replace('另连续 2 小时播放','另累计监听满2小时（误触发后重新开启并记录停顿）播放')
 p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'README.md';s=p.read_text('utf-8');a=s.index('每次任务完成后汇报');b=s.index('0.4历史',a);s=s[:a]+'''每次任务完成后汇报结果、证据、缺口与下一步执行方案。当前 **0.7B Windows本地语音唤醒** 已技术交付，Windows版本0.7.0-alpha.2；后台和Android保持0.7.0-alpha.1。见[交付记录](docs/0.7B实施与验收记录.md)及[使用说明](docs/语音唤醒运行说明.md)。下一步按[0.7C方案](docs/0.7C数字人与桌面悬浮执行方案.md)推进数字人与桌面悬浮。

本批Windows 171项测试、实际Electron合成语音唤醒、原语音编辑/确认/强退恢复和安装升级通过。默认关闭，明确开启后说“你好鲸鲸”，结束监听并打开语音输入页；不自动录音上传或发送。真人准确率、两小时背景和长期功耗未验收。上一批双端语音证据见[0.7A交付](docs/0.7A实施与验收记录.md)，不把旧端测试冒充本批重跑。

'''+s[b:];p.write_text(s,'utf-8')
p=ROOT/'apps/windows/README.md';s=p.read_text('utf-8');s='''# Windows 0.7B 本地语音唤醒

当前版本0.7.0-alpha.2，schema9、后台协议保持0.7A不变。固定“你好鲸鲸”，默认关闭，用户明确开启后只在本机推理；唤醒一次结束监听并打开原语音输入页。无自动录音、上传或发送。托盘可停止，身份变化/设备故障/退出会释放资源。真人和长期性能未验收。

见[交付记录](../../docs/0.7B实施与验收记录.md)、[运行说明](../../docs/语音唤醒运行说明.md)、[依赖与许可](../../docs/0.7B模型与许可调研.md)。下面保留0.7A历史说明，当前唤醒能力以前述内容为准。

'''+s;p.write_text(s,'utf-8')
p=ROOT/'docs/开发版使用说明.md';s=p.read_text('utf-8').replace('# 鲸鲸工作台 0.7A','# 鲸鲸工作台 0.7B').replace('apps/windows/dist/WhaleWorkbench-0.7.0-alpha.1-setup.exe','apps/windows/dist/WhaleWorkbench-0.7.0-alpha.2-setup.exe');lines=s.splitlines();lines[2]='Windows 0.7.0-alpha.2，后台与Android 0.7.0-alpha.1。新增本地“你好鲸鲸”唤醒；见[唤醒运行说明](语音唤醒运行说明.md)和[交付记录](0.7B实施与验收记录.md)。首次必须明确开启，唤醒后仍手动开始录音与确认。';p.write_text('\n'.join(lines)+'\n','utf-8')
p=ROOT/'docs/语音输入运行说明.md';s=p.read_text('utf-8').replace('语音唤醒按[0.7B方案](0.7B语音唤醒执行方案.md)单独实施','Windows本地唤醒已在0.7B接入，见[运行说明](语音唤醒运行说明.md)，真人准确率另验');p.write_text(s,'utf-8')
artifacts='\n'.join(f"| [{Path(a['file']).name}](../{a['file']}) | {a['bytes']} | `{a['sha256']}` |" for a in r['artifacts'])
record=f'''# 0.7B 语音唤醒实施与验收记录

2026-12-04。Windows 0.7.0-alpha.2技术交付完成；后台与Android保持0.7.0-alpha.1。本批只改Windows，无数据库迁移。首版未结项，真人唤醒成功率、2小时背景、8小时资源及真实ASR待验。

## 实现

固定“你好鲸鲸”，Sherpa-ONNX中文模型随包提供。默认关闭，明确开启后本地独立线程推理，环境音不上传、不保存。检测成功结束本次监听，释放采集与推理线程，打开原聊天语音页；录音、ASR、填入、发送和业务确认仍保留原显式步骤。每次唤醒后需重新开启，重开不恢复监听。托盘可停止或唤醒主窗口；最小窗口下停止按钮可见。身份、任务与会话绑定，冷却3秒，拒绝并发与旧回调；处理过慢、无采集、模型失败均停止。

模型卡、许可、准确文件及DLL来源见[调研](0.7B模型与许可调研.md)，用法见[运行说明](语音唤醒运行说明.md)。不是用通用云端转写轮询，也没有新增语音回复。

## 验证

- Windows Node 171/171，通过旧165项及6项唤醒会话/取消/身份/输入/背压测试。
- 最终Electron包：9项唤醒检查、5次实际模型与Chromium录音管线触发；托盘、断网、权限拒绝、停止、身份切换、最小尺寸及重开默认关闭；ASR调用0。来源是SAPI合成语音，不是真人收音。
- 原语音22项检查和10项重开字段通过，20份编辑草稿完整保存，最大落盘{voice['maxPersistedMs']:.2f}毫秒，24次合成识别；未发送不改聊天，未确认不改业务。
- 模型探针：1份合成固定唤醒词识别成功、7份上游非唤醒语音无触发、60秒按实时速度输入静音无触发。冷加载{model['load_ms']:.2f}毫秒；该Node探针单核平均{model['paced_silence']['one_core_cpu_percent']:.2f}%，峰值RSS {model['paced_silence']['peak_process_rss_bytes']/1024/1024:.2f} MiB。不是Electron全应用功耗或真人质量结果。
- 安装/升级/卸载{r['installation_checks']}项通过，最终{r['runtime_files']}个应用运行文件与源码和便携包逐项同SHA，安装器匹配安装测试。5个内存证据变异负例被拒绝；先通过正常基线，真实证据未改。

见[发布报告](../apps/windows/evidence/0.7.0-alpha.2/release.json)、[负例](../apps/windows/evidence/0.7.0-alpha.2/release-negative.json)、[原生唤醒](../apps/windows/evidence/0.7.0-alpha.2/wake-native.json)、[模型资源](../apps/windows/evidence/0.7.0-alpha.2/wake-model.json)。后台/Android沿用0.7A包和历史证据，不声称本批重跑729/519项或80跨端轮次。

## 失败与限制

早期合成脚本中文编码错误导致固定词未识别；修正UTF-8 BOM后默认参数通过，原错误音频未保留，不作为证据。初版原生fixture缺少附件路由、首版唤醒页面切换过早分别失败，隔离现场保留；已补fixture并等待聊天页实际挂载后再开语音页，重新跑最终包。布局检查发现侧栏底部可能挤出小窗口，已改导航可滚动并固定保留唤醒区，最小尺寸断言通过。

为限制本机特征历史，每分钟重置检测流，边界附近可能漏检。当前采用一次开启一次唤醒，连续后台陪伴策略可后续体验调整；不得把关闭时间算进两小时监听验收。真实麦克风、蓝牙、权限撤销、锁屏/休眠和8小时资源仍待手测。0.7A历史报告误写、长时性能和各批失败限制继续保留，不由本批关闭。

## 安装包

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
{artifacts}

Android继续使用[0.7A APK](../apps/android/dist/jingjing-0.7.0-alpha.1.apk)。21个开发ID、7个外部条件、71个人工ID保留；MAN-AI-07改为待实测。Page此前权限失败，本批未写入，以本地台账为准。

下一步按[0.7C数字人与桌面悬浮方案](0.7C数字人与桌面悬浮执行方案.md)调研可运行Live2D素材及许可，接入可关闭的悬浮窗口和现有状态；没有合法可用模型时明确记录，不把静态图片当作Live2D完成。
'''
(ROOT/'docs/0.7B实施与验收记录.md').write_text(record,'utf-8')
print('Updated 0.7B delivery and retained existing backlog IDs.')

from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[1];docs=root/'docs';we=root/'apps/windows/evidence/0.8C2A5';ae=root/'apps/android/evidence/0.8C2A5'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
r=read(we/'performance.json');b=read(ae/'build.json');f=read(root/'apps/windows/evidence/0.8.1-alpha.6/source-freeze.json')
text='\n\n## 最终性能采样\n\n| 操作 | 轮数 | P50(ms) | P95(ms) | 最大(ms) |\n| --- | ---: | ---: | ---: | ---: |\n'
items=[('Windows账单打开',r['windows']['ledger_repeat_open']),('Windows账单翻页',r['windows']['ledger_next_page']),('Windows账单搜索',r['windows']['ledger_repeat_search']),('Windows冷进程首页',r['windows_cold']['cold_home']),('Android图标启动至动画回调',r['android_launcher']['launcher_to_animation_callback']),('Android冷进程至完整账单可用（含Instrumentation）',r['android_cold_exclusive']['cold_process_to_ledger_ready'])]+[('Android '+label,r['android'][key]) for key,label in [('bill_open','账单打开'),('bill_next','下一页'),('bill_previous','上一页'),('large_rich_save','完整富文本保存')]]
for label,v in items:text+=f"| {label} | {v['n']} | {v['p50_ms']:.2f} | {v['p95_ms']:.2f} | {v['max_ms']:.2f} |\n"
text+='\nWindow帧指标（账单冷启动采样，非屏幕实际呈现时延）：\n\n'
for key,v in r['android_window_frames'].items():text+=f"- {key}: n={v['n']}，P95={v['p95_ms']:.2f}ms，最大={v['max_ms']:.2f}ms。\n"
text+=f"\n丢弃的帧回调数：{r['android_window_frame_dropped_callbacks']}。列表交互门槛通过：{r['list_interactions_passed']}；整体性能门槛通过：{r['performance_fully_passed']}。仍未满足的项继续保留D20，不开展8小时持续运行。\n"
text+='\n核心与共享210项、Windows原生Agent31项、资料引用3项、后台Agent集成18项通过。Android通过项含38项诊断模式的内容/恢复检查，严格富文本首次操作1秒断言失败（1104ms），未标通过。Android功能/恢复与Windows安装保护数量见[交付核对](../apps/windows/evidence/0.8C2A5/delivery.json)。20轮冷进程、20轮图标启动单列；Windows富文本保留真实进程强杀/重开验证。\n'
text+=f"\nWindows运行时聚合SHA-256：`{f['aggregateSha256']}`；Android APK：`{b['sha256']}`。最终包、回归和性能基线核对同源。\n"
text+='\n证据：[性能汇总](../apps/windows/evidence/0.8C2A5/performance.json)、[Android采样](../apps/android/evidence/0.8C2A5/metrics-final.jsonl)、[Window帧采样](../apps/android/evidence/0.8C2A5/frames-final.jsonl)、[组合及生命周期](../apps/android/evidence/0.8C2A5/advanced-metrics.jsonl)、[图标启动](../apps/android/evidence/0.8C2A5/launcher-cold.json)、[安装保留](../apps/windows/evidence/0.8C2A5/installation.json)。\n'
text+='\n下一步按[0.8C2A6 Android首屏与帧时间](0.8C2A6Android首屏与帧时间执行方案.md)推进。\n'
p=docs/'0.8C2A5实施与验收记录.md';p.write_text(p.read_text(encoding='utf-8').split('\n\n## 最终性能采样')[0]+text,encoding='utf-8')
status='更新于2026-12-05。0.8C2A5实现与自动回归已交付，候选0.8.1-alpha.6。Android覆盖查询、按类型草稿投影、独立查询队列与迟到结果隔离完成；性能实测及剩余门槛见[本批记录](0.8C2A5实施与验收记录.md)。下一步[0.8C2A6 Android首屏与帧时间](0.8C2A6Android首屏与帧时间执行方案.md)。保留21个D、7个E、71个MAN编号，S23、真实外部服务和长期运行未测不标通过。'
extra='''\n\n## 0.8C2A5追加跟进

- D20：账单冷启动/普通打开优化及最终20轮分布见[本批记录](0.8C2A5实施与验收记录.md)。新增Window帧证据；真实屏幕呈现、首屏剩余耗时、首次升级建索引时延仍需跟进，不能用动画回调替代。
- 已补自动范围：快速连续筛选、空结果、编辑返回滚动、来源弹窗关闭/旧后台结果拒绝；51,001条记录叠加历史回执、长笔记草稿、旧后台草稿及撤销回执，与旧投影/原命令/存储重开比较一致。不等同所有长期离线组合通过。
- D21：候选0.8.1-alpha.6，同源包与安装保留有自动证据；正式签名、S23升级和公网恢复继续待验。
- 既有MAN补充：S23首次升级及后续冷启分别计时；账单正常打开/快速筛选/翻页/返回滚动实际触感；弹窗关闭、切换后台和系统回收后无旧结果；通知、省电、锁屏与长期运行仍待测。
- 保留模拟器启动过早安装失败、组合夹具后台地址不一致保护失败、富文本首次端到端操作1104ms失败及所有诊断慢样本。诊断模式内容完整性通过不能替代1秒严格断言。人生地图旋转P95=35.6766ms超过33.3ms门槛，整套场景未通过，记录继续开放。下一步按[0.8C2A6](0.8C2A6Android首屏与帧时间执行方案.md)推进，整体门槛满足后再安排实际8小时持续运行。
'''
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md','0.8C2性能规模与持续运行执行方案.md']:
 p=docs/name;s=p.read_text(encoding='utf-8');before=set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s));lines=s.splitlines();idx=next((i for i,v in enumerate(lines[:12]) if v.startswith('更新于2026-12-05。')),None)
 if idx is not None:lines[idx]=status
 else:lines.insert(2,status)
 s='\n'.join(lines).split('\n\n## 0.8C2A5追加跟进')[0]+extra
 assert before.issubset(set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s)))
 p.write_text(s,encoding='utf-8')
p=root/'README.md';lines=p.read_text(encoding='utf-8').splitlines();lines[2]='当前候选：**0.8.1-alpha.6 / 0.8C2A5**。Android账单响应优化、组合回归及性能分布见[实施与验收](docs/0.8C2A5实施与验收记录.md)。下一步按[首屏与帧时间方案](docs/0.8C2A6Android首屏与帧时间执行方案.md)推进；S23及真实服务继续待验。';p.write_text('\n'.join(lines)+'\n',encoding='utf-8')

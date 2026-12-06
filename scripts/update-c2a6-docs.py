from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[1];docs=root/'docs';we=root/'apps/windows/evidence/0.8C2A6';ae=root/'apps/android/evidence/0.8C2A6'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
r=read(we/'performance.json');b=read(ae/'build.json');f=read(root/'apps/windows/evidence/0.8.1-alpha.7/source-freeze.json')
text='\n\n## 最终性能采样\n\n| 操作 | 轮数 | P50(ms) | P95(ms) | 最大(ms) |\n| --- | ---: | ---: | ---: | ---: |\n'
items=[('Windows账单打开',r['windows']['ledger_repeat_open']),('Windows账单翻页',r['windows']['ledger_next_page']),('Windows账单搜索',r['windows']['ledger_repeat_search']),('Windows冷进程首页',r['windows_cold']['cold_home']),('Android图标启动至动画回调',r['android_launcher']['launcher_to_animation_callback']),('Android冷进程至完整账单可用（含Instrumentation）',r['android_cold_exclusive']['cold_process_to_ledger_ready'])]+[('Android '+label,r['android'][key]) for key,label in [('bill_open','账单打开'),('bill_next','下一页'),('bill_previous','上一页'),('large_rich_save','完整富文本保存')]]
for label,v in items:text+=f"| {label} | {v['n']} | {v['p50_ms']:.2f} | {v['p95_ms']:.2f} | {v['max_ms']:.2f} |\n"
text+='\nWindow帧指标（账单冷启动采样，非屏幕实际呈现时延）：\n\n'
for key,v in r['android_window_frames'].items():text+=f"- {key}: n={v['n']}，P95={v['p95_ms']:.2f}ms，最大={v['max_ms']:.2f}ms。\n"
v=r['android_rich_strict']['full_input_to_saved'];life=r['android_life_scene']
text+=f"\n富文本原严格用例20轮，首次={v['first_ms']:.0f}ms、最大={v['max_ms']:.0f}ms，1秒断言通过。地图连续旋转{life['duration_ms']/1000:.2f}秒，帧间隔P95={life['frame_p95_ms']:.3f}ms，≤33.3ms比例={life['within_33_3_ratio']:.2%}，通过状态={life['passed']}。\n"
text+=f"\n丢弃的帧回调数：{r['android_window_frame_dropped_callbacks']}。列表交互门槛通过：{r['list_interactions_passed']}；整体性能门槛通过：{r['performance_fully_passed']}。仍未满足的项继续保留D20，不开展8小时持续运行。\n"
text+='\n核心与共享226项（203+15+6+2）、Windows原生Agent31项、资料引用3项、后台Agent集成18项通过。Android富文本使用原严格1秒断言；地图以原帧门槛验收，不采用诊断模式替代。Android功能/恢复与Windows安装保护数量见[交付核对](../apps/windows/evidence/0.8C2A6/delivery.json)。20轮冷进程、20轮图标启动单列；Windows富文本保留真实进程强杀/重开验证。\n'
text+=f"\nWindows运行时聚合SHA-256：`{f['aggregateSha256']}`；Android APK：`{b['sha256']}`。最终包、回归和性能基线核对同源。\n"
text+='\n证据：[性能汇总](../apps/windows/evidence/0.8C2A6/performance.json)、[Android采样](../apps/android/evidence/0.8C2A6/metrics-final.jsonl)、[Window帧采样](../apps/android/evidence/0.8C2A6/frames-final.jsonl)、[组合及生命周期](../apps/android/evidence/0.8C2A6/advanced-metrics.jsonl)、[图标启动](../apps/android/evidence/0.8C2A6/launcher-cold.json)、[安装保留](../apps/windows/evidence/0.8C2A6/installation.json)。\n'
text+='\n下一步按[0.8C2A7 Android冷启动收敛](0.8C2A7Android冷启动收敛执行方案.md)推进。\n'
p=docs/'0.8C2A6实施与验收记录.md';p.write_text(p.read_text(encoding='utf-8').split('\n\n## 最终性能采样')[0]+text,encoding='utf-8')
status='更新于2026-12-05。0.8C2A6实现与自动回归已交付，候选0.8.1-alpha.7。Android直接构造玻璃按钮、复用账单容器、分源有界排序和地图绘制缓存优化完成；性能实测及剩余门槛见[本批记录](0.8C2A6实施与验收记录.md)。下一步[0.8C2A7 Android冷启动收敛](0.8C2A7Android冷启动收敛执行方案.md)。保留21个D、7个E、71个MAN编号，S23、真实外部服务和长期运行未测不标通过。'
extra='''

## 0.8C2A6追加跟进

- D20：账单冷启动P95=2241ms，较A5改善但仍超过2秒。普通操作、富文本严格用例和地图帧间隔以[本批最终记录](0.8C2A6实施与验收记录.md)为准；没有删除慢轮次或放宽阈值。
- 本批新增：帧输入/动画/布局/绘制/提交/GPU分段与首次内容绘制观测；玻璃按钮直接初始化、账单容器复用、缓存与草稿分源有界排序、地图取消整层缓存。保持全部字段、100条/页、统计及原命令。
- D21：候选0.8.1-alpha.7，双端来源/包指纹与升级保留另有自动证据；S23、正式签名、公网部署和真实服务仍待验。
- 既有MAN追加：实际S23的玻璃按钮点击/文字换行/触控尺寸，编辑首次打开与保存、滚动返回，地图旋转与缩放；首次升级和后续冷启动分开观察；锁屏通知、省电和真实服务不以本轮代替。
- 保留A5富文本与地图失败、本批构建输入变更被拒日志及所有诊断样本；诊断与最终独占采样分开。下一步按[0.8C2A7](0.8C2A7Android冷启动收敛执行方案.md)优化可回收列表与首次统计；门槛全通过后再进入实际8小时持续运行。
'''
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md','0.8C2性能规模与持续运行执行方案.md']:
 p=docs/name;s=p.read_text(encoding='utf-8');before=set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s));lines=s.splitlines();idx=next((i for i,v in enumerate(lines[:12]) if v.startswith('更新于2026-12-05。')),None)
 if idx is not None:lines[idx]=status
 else:lines.insert(2,status)
 s='\n'.join(lines).split('\n\n## 0.8C2A6追加跟进')[0]+extra
 assert before.issubset(set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s)))
 p.write_text(s,encoding='utf-8')
p=root/'README.md';lines=p.read_text(encoding='utf-8').splitlines();lines[2]='当前候选：**0.8.1-alpha.7 / 0.8C2A6**。Android首屏、分页与地图帧优化及性能分布见[实施与验收](docs/0.8C2A6实施与验收记录.md)。下一步按[冷启动收敛方案](docs/0.8C2A7Android冷启动收敛执行方案.md)推进；S23及真实服务继续待验。';p.write_text('\n'.join(lines)+'\n',encoding='utf-8')

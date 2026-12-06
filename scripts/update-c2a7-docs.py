from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[1];docs=root/'docs';we=root/'apps/windows/evidence/0.8C2A7';ae=root/'apps/android/evidence/0.8C2A7'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
r=read(we/'performance.json');b=read(ae/'build.json');f=read(root/'apps/windows/evidence/0.8.1-alpha.8/source-freeze.json')
text='\n\n## 最终性能采样\n\n| 操作 | 轮数 | P50(ms) | P95(ms) | 最大(ms) |\n| --- | ---: | ---: | ---: | ---: |\n'
items=[('Android图标启动至动画回调',r['android_launcher']['launcher_to_animation_callback']),('Android冷进程至完整账单可用（含Instrumentation）',r['android_cold_exclusive']['cold_process_to_ledger_ready'])]+[('Android '+label,r['android'][key]) for key,label in [('bill_open','账单打开'),('bill_next','下一页'),('bill_previous','上一页'),('large_rich_save','完整富文本保存')]]
for label,v in items:text+=f"| {label} | {v['n']} | {v['p50_ms']:.2f} | {v['p95_ms']:.2f} | {v['max_ms']:.2f} |\n"
text+='\nWindow帧指标（账单冷启动采样，非屏幕实际呈现时延）：\n\n'
for key,v in r['android_window_frames'].items():text+=f"- {key}: n={v['n']}，P95={v['p95_ms']:.2f}ms，最大={v['max_ms']:.2f}ms。\n"
v=r['android_rich_strict']['full_input_to_saved'];life=r['android_life_scene']
text+=f"\n富文本原严格用例20轮，首次={v['first_ms']:.0f}ms、最大={v['max_ms']:.0f}ms，1秒断言通过。地图连续旋转{life['duration_ms']/1000:.2f}秒，帧间隔P95={life['frame_p95_ms']:.3f}ms，≤33.3ms比例={life['within_33_3_ratio']:.2%}，通过状态={life['passed']}。\n"
text+=f"\n丢弃的帧回调数：{r['android_window_frame_dropped_callbacks']}。Android列表交互门槛通过：{r['list_interactions_passed']}；整体性能门槛通过：{r['performance_fully_passed']}。Android门槛通过：{r['android_performance_passed']}。Windows本轮原生性能/安装验证因用户不弹窗要求暂缓，因此不宣称整体放行。\n"
text+='\n核心与共享226项（203+15+6+2）、Windows原生Agent31项、资料引用3项、后台Agent集成18项通过。Android富文本使用原严格1秒断言；地图以原帧门槛验收，不采用诊断模式替代。Android功能/恢复与交付文件校验见[交付核对](../apps/windows/evidence/0.8C2A7/delivery.json)。20轮冷进程、20轮图标启动单列；Windows本轮未重跑富文本原生强杀/重开、冷启动和安装升级；A6历史结果仅供参考。\n'
text+=f"\nWindows运行时聚合SHA-256：`{f['aggregateSha256']}`；Android APK：`{b['sha256']}`。Android最终包与性能基线同源；Windows包与本轮功能验证运行时同源，相比A6仅版本标签变化。\n"
text+='\n证据：[性能汇总](../apps/windows/evidence/0.8C2A7/performance.json)、[Android采样](../apps/android/evidence/0.8C2A7/metrics-final.jsonl)、[Window帧采样](../apps/android/evidence/0.8C2A7/frames-final.jsonl)、[组合及生命周期](../apps/android/evidence/0.8C2A7/advanced-metrics.jsonl)、[图标启动](../apps/android/evidence/0.8C2A7/launcher-cold.json)。\n'
text+='\n下一步按[0.8C2B1 无干扰验收与持续运行准备](0.8C2B1无干扰验收与持续运行准备.md)推进。\n'
p=docs/'0.8C2A7实施与验收记录.md';p.write_text(p.read_text(encoding='utf-8').split('\n\n## 最终性能采样')[0]+text,encoding='utf-8')
status='更新于2026-12-05。0.8C2A7实现与自动回归已交付，候选0.8.1-alpha.8。Android可回收列表、紧凑摘要与空覆盖聚合查询优化完成；性能实测及剩余门槛见[本批记录](0.8C2A7实施与验收记录.md)。下一步[0.8C2B1 无干扰验收与持续运行准备](0.8C2B1无干扰验收与持续运行准备.md)。保留21个D、7个E、71个MAN编号，S23、真实外部服务和长期运行未测不标通过。'
extra='''

## 0.8C2A7追加跟进

- D20：Android可回收账单列表与空覆盖聚合优化已完成，最终20轮及完整载荷证据见[本批记录](0.8C2A7实施与验收记录.md)。初始摘要、展开全部功能、真实滚动末行和旧绑定拒绝均有自动验证；不把屏幕外控件未创建当作数据缺失。
- D21：候选0.8.1-alpha.8，交付文件同源校验完成；用户明确要求不弹窗、不抢焦点，本轮Windows原生性能、安装/升级/卸载保留没有重跑，必须保留待测。A6旧结果不当作新包实测。
- 运行约束已写入根AGENTS.md：仅后台构建、无界面测试及隐藏模拟器；无法保证应用窗口隐藏的测试暂缓，不能仅依赖windowsHide或Start-Process Hidden。
- 既有MAN追加：S23展开/收起汇总、账户/导入/筛选入口、列表末行和快速翻页、编辑返回锚点、不同字体尺寸下的触控；真机升级、锁屏通知、后台耗电、真实服务和8小时持续运行仍待验。
- 下一步按[0.8C2B1](0.8C2B1无干扰验收与持续运行准备.md)先建立无干扰验收方式，核实门槛后安排实际8小时连续运行；未补测项不提前关闭。
'''
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md','0.8C2性能规模与持续运行执行方案.md']:
 p=docs/name;s=p.read_text(encoding='utf-8');before=set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s));lines=s.splitlines();idx=next((i for i,v in enumerate(lines[:12]) if v.startswith('更新于2026-12-05。')),None)
 if idx is not None:lines[idx]=status
 else:lines.insert(2,status)
 s='\n'.join(lines).split('\n\n## 0.8C2A7追加跟进')[0]+extra
 assert before.issubset(set(re.findall(r'MAN-[A-Z]+-\d+|(?<![A-Za-z])(?:D\d+|E\d+)',s)))
 p.write_text(s,encoding='utf-8')
p=root/'README.md';lines=p.read_text(encoding='utf-8').splitlines();lines[2]='当前候选：**0.8.1-alpha.8 / 0.8C2A7**。Android可回收账单列表与统计查询优化及性能分布见[实施与验收](docs/0.8C2A7实施与验收记录.md)。下一步按[无干扰验收方案](docs/0.8C2B1无干扰验收与持续运行准备.md)推进；S23及真实服务继续待验。';p.write_text('\n'.join(lines)+'\n',encoding='utf-8')

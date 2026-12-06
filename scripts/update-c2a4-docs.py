from pathlib import Path
import json
root=Path(__file__).resolve().parents[1];docs=root/'docs';we=root/'apps/windows/evidence/0.8C2A4';ae=root/'apps/android/evidence/0.8C2A4'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
r=read(we/'performance.json');b=read(ae/'build.json');f=read(root/'apps/windows/evidence/0.8.1-alpha.5/source-freeze.json')
text='\n\n### 最终性能采样\n\n| 操作 | n | P50(ms) | P95(ms) | 最大(ms) |\n| --- | ---: | ---: | ---: | ---: |\n'
items=[('Windows账单打开',r['windows']['ledger_repeat_open']),('Windows账单翻页',r['windows']['ledger_next_page']),('Windows账单搜索',r['windows']['ledger_repeat_search']),('Windows冷进程至首页可用',r['windows_cold']['cold_home']),('Android图标启动至动画帧回调',r['android_launcher']['launcher_to_animation_callback']),('Android冷进程至账单可用（含Instrumentation）',r['android_cold_exclusive']['cold_process_to_ledger_ready'])]+[('Android '+label,r['android'][key]) for key,label in [('bill_open','账单打开'),('bill_next','下一页'),('bill_previous','上一页'),('large_rich_save','完整富文本保存')]]
for label,v in items:text+=f"| {label} | {v['n']} | {v['p50_ms']:.2f} | {v['p95_ms']:.2f} | {v['max_ms']:.2f} |\n"
text+='\n原始分布见[性能报告](../apps/windows/evidence/0.8C2A4/performance.json)，启动各段见[Android冷启动记录](../apps/android/evidence/0.8C2A4/metrics-final.jsonl)、[图标启动记录](../apps/android/evidence/0.8C2A4/launcher-cold.json)和[Windows启动记录](../apps/windows/evidence/0.8C2A4/cold-start.json)。\n'
text+=f"\n最终Windows运行时聚合SHA-256：`{f['aggregateSha256']}`。最终Android APK SHA-256：`{b['sha256']}`。性能样本、回归和交付包逐文件绑定最终候选；早期候选不替代最终证据。\n"
text+='\n核心与共享回归210项（208+2）、Windows原生Agent31项、资料引用3项、后台Agent集成18项通过。Android功能/恢复与安装保护数量以交付核对JSON为准；冷启动各20轮及图标启动20轮单列。富文本保存保留真实强制终止/重开验证。\n'
text+='\nWindows分页瓶颈与Android首页过量控件已有明确改善；Android账单冷启动仍未满足整体性能门槛，因此D20不关闭，不进入8小时持续运行。\n'
p=docs/'0.8C2A4实施与验收记录.md';s=p.read_text(encoding='utf-8');marker='\n\n### 最终性能采样';p.write_text(s.split(marker)[0]+text,encoding='utf-8')
status='更新于2026-12-05。0.8C2A4实现与自动回归已交付，候选0.8.1-alpha.5。Windows账单有界分页、关联搜索、Android行复用及首页启动缩减已完成；Android账单冷启动仍有缺口，性能未整体放行。见[本批记录](0.8C2A4实施与验收记录.md)。下一步[0.8C2A5 Android启动与页面响应](0.8C2A5Android启动与页面响应执行方案.md)。保留21个D、7个E、71个MAN编号，S23、真实外部服务和长期运行未测不标通过。'
extra='''\n\n## 0.8C2A4追加跟进

- D20：Windows账单改为最多200条/页的有界查询与跨页关联搜索，月度统计不受当前页影响；Android翻页复用控件、首页保留最近20条入口。最终性能分布见[本批记录](0.8C2A4实施与验收记录.md)，账单冷启动等未达标项继续开放。
- D21：候选0.8.1-alpha.5，安装/升级/卸载保留和同源校验另有自动证据；真实S23安装、正式签名、公网升级恢复继续待验。
- 既有MAN追加观察点：首页“最近20条”与全部笔记入口；连续搜索/翻页/返回滚动位置；跨页账户及退款原消费编辑不丢关联；导入弹窗关闭、切换后台/身份和断网恢复不显示旧结果；S23图标启动、冷进程、通知、后台耗电与长时稳定性。
- 未完成的自动范围：大量旧身份/长期草稿/批量撤销组合负载、全生命周期快速操作、首帧实际呈现及主线程/帧时间追踪。5,000条历史回执等价检查不代表全部组合。诊断慢样本、主动中止的旧首页启动轮次和构建错误均保留。
- 下一步按[0.8C2A5](0.8C2A5Android启动与页面响应执行方案.md)收敛Android瓶颈；达到门槛后再做0.8C2B实际8小时持续运行。
'''
for name in ['未完成事项.md','开发缺口台账.md','人工验收清单.md','下一批执行方案.md']:
 p=docs/name;s=p.read_text(encoding='utf-8');lines=s.splitlines();idx=next((i for i,v in enumerate(lines[:12]) if v.startswith('更新于2026-12-05。')),None)
 if idx is not None:lines[idx]=status
 s='\n'.join(lines);s=s.split('\n\n## 0.8C2A4追加跟进')[0]+extra;p.write_text(s,encoding='utf-8')
p=root/'README.md';s=p.read_text(encoding='utf-8');lines=s.splitlines();lines[2]='当前候选：**0.8.1-alpha.5 / 0.8C2A4**。账单分页、启动分段与最终回归见[实施与验收](docs/0.8C2A4实施与验收记录.md)。下一步按[Android启动与页面响应方案](docs/0.8C2A5Android启动与页面响应执行方案.md)推进；性能尚未整体放行，S23及真实服务继续待验。';p.write_text('\n'.join(lines)+'\n',encoding='utf-8')

from pathlib import Path
import json,statistics,math,collections
root=Path(__file__).resolve().parents[1];ae=root/'apps/android/evidence/0.8C2A7';we=root/'apps/windows/evidence/0.8C2A7'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def summary(rows):
 groups=collections.defaultdict(list)
 for r in rows:
  if 'elapsed_ms' in r:groups[r['stage']].append(r['elapsed_ms'])
 return {k:{'n':len(v),'first_ms':v[0],'p50_ms':statistics.median(v),'p95_ms':sorted(v)[math.ceil(len(v)*.95)-1],'max_ms':max(v)} for k,v in groups.items()}
rows=[json.loads(s) for s in (ae/'metrics-final.jsonl').read_text(encoding='utf-8-sig').splitlines() if s.strip()];cold=[r for r in rows if r['stage']=='cold_process_to_ledger_ready'];scale=[r for r in rows if not r['stage'].startswith('cold_')];assert len(cold)==20 and len({r['pid'] for r in cold})==20;assert any(r['stage']=='complete' and r.get('passed') for r in scale)
launcher=read(ae/'launcher-cold.json');assert launcher['passed'] and len(launcher['samples'])==20
prior=root/'apps/windows/evidence/0.8C2A6';native=read(prior/'native-scale.json');wc=read(prior/'cold-start.json');assert native['passed'] and wc['passed'] and len(wc['samples'])==20
saved=[r['elapsed_ms'] for r in scale if r['stage']=='large_rich_save' and 'elapsed_ms' in r];assert len(saved)==20
report={'phase':'0.8C2A7','candidate':'0.8.1-alpha.8','windows_benchmark_source_aggregate':native['sourceAggregateSha256'],'android':summary(scale),'android_cold_exclusive':summary(cold),'android_launcher':summary([{'stage':'launcher_to_animation_callback','elapsed_ms':r['phases']['home_animation_frame']} for r in launcher['samples']]),'windows':summary(native['samples']),'windows_cold':summary([dict(r,stage='cold_home') for r in wc['samples']]),'android_scale_ui_passed':True,'android_large_rich_save_rounds':20,'android_large_rich_over_1000ms':sum(v>1000 for v in saved),'android_exclusive_cold_rounds':20,'physical_s23_tested':False,'scope':'Fresh process, OS file cache retained. Separate Android instrumentation ledger and actual launcher samples. Animation callback precedes drawing, not display presentation. No concurrent build, package compression, or other test cohort launched by this task during Android final performance sampling. Host user workload is not controlled. Real external services disabled. Not an endurance test.'}
checks=[report['windows'][k] for k in ['ledger_repeat_open','ledger_next_page','ledger_repeat_search']]+[report['android'][k] for k in ['bill_open','bill_next','bill_previous']];report['list_interactions_passed']=all(r['p95_ms']<=2000 and r['max_ms']<=5000 for r in checks);report['performance_fully_passed']=report['list_interactions_passed'] and not report['android_large_rich_over_1000ms'] and all(r['p95_ms']<=2000 and r['max_ms']<=5000 for r in list(report['android_cold_exclusive'].values())+list(report['android_launcher'].values()))
frames=[json.loads(s) for s in (ae/'frames-final.jsonl').read_text(encoding='utf-8-sig').splitlines() if s.strip()]
assert {r['pid'] for r in cold}.issubset({r['pid'] for r in frames})
import re
rich_logs=list(ae.glob('regression-*-draft_rich.log'));assert len(rich_logs)==1
rich_text=rich_logs[0].read_text(encoding='utf-8-sig');assert 'INSTRUMENTATION_RESULT: stream=PASS 38' in rich_text and 'FAIL' not in rich_text
strict_ms=[int(v) for v in re.findall(r'full controls and SQLite after (\d+)ms',rich_text)];assert len(strict_ms)==20
report['android_rich_strict_timing_passed']=max(strict_ms)<=1000
report['android_rich_strict']=summary([{'stage':'full_input_to_saved','elapsed_ms':v} for v in strict_ms])
phase_pairs={'query':('ledger_query_start','ledger_query_end'),'report':('ledger_report_start','ledger_report_end'),'page_rows':('ledger_count_end','ledger_rows_end'),'construct':('ledger_render_start','ledger_render_end'),'process_to_content_draw':(None,'ledger_content_draw')}
report['android_cold_phases']=summary([{'stage':k,'elapsed_ms':r['phases'][end]-(r['phases'][start] if start else 0)} for r in cold for k,(start,end) in phase_pairs.items()])
life=read(ae/'life-performance.json')
report['android_life_scene']={k:life[k] for k in ['duration_ms','frame_count','frame_p95_ms','draw_p95_ms','within_33_3_ratio','database_nodes','same_screen_nodes','max_depth']}
report['android_life_scene']['passed']=life['within_33_3_ratio']>=.95
report['performance_fully_passed']=report['performance_fully_passed'] and report['android_rich_strict_timing_passed'] and report['android_life_scene']['passed']
report['android_performance_passed']=not report['android_large_rich_over_1000ms'] and report['android_rich_strict_timing_passed'] and report['android_life_scene']['passed'] and all(r['p95_ms']<=2000 and r['max_ms']<=5000 for r in [report['android'][k] for k in ['bill_open','bill_next','bill_previous']]+list(report['android_cold_exclusive'].values())+list(report['android_launcher'].values()))
report['list_interactions_passed']=all(report['android'][k]['p95_ms']<=2000 and report['android'][k]['max_ms']<=5000 for k in ['bill_open','bill_next','bill_previous'])
report['windows_current_native_performance_tested']=False
report['windows_performance_scope']='Reused A6 historical evidence only; A7 native performance/installation deferred at user request to avoid foreground windows.'
report['performance_fully_passed']=False
report['android_window_frames']=summary([{'stage':key,'elapsed_ms':f[key]/1e6} for f in frames for key in ['total_ns','unknown_ns','input_ns','animation_ns','layout_measure_ns','draw_ns','sync_ns','command_ns','swap_ns','gpu_ns'] if f[key]>=0])
report['android_window_frame_dropped_callbacks']=sum(f['dropped_callbacks'] for f in frames)
report['android_window_frame_scope']='BillingActivity Window FrameMetrics during 20 cold instrumentation runs; callback sampling may drop frames; not display-present latency.'
advanced=[json.loads(s) for s in (ae/'advanced-metrics.jsonl').read_text(encoding='utf-8-sig').splitlines() if s.strip()]
report['android_advanced_checks']=[r for r in advanced if r['stage'] in ['lifecycle_complete','mixed_complete']]
assert len(report['android_advanced_checks'])==2
(we/'performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))

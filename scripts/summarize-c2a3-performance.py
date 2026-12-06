from pathlib import Path
import json,statistics,math,collections
root=Path(__file__).resolve().parents[1];ae=root/'apps/android/evidence/0.8C2A3';we=root/'apps/windows/evidence/0.8C2A3'
rows=[json.loads(s) for s in (ae/'metrics-final.jsonl').read_text(encoding='utf-8-sig').splitlines() if s.strip()]
def summarize(rows):
 groups=collections.defaultdict(list)
 for r in rows:
  if 'elapsed_ms' in r:groups[r['stage']].append(r['elapsed_ms'])
 return {k:{'n':len(v),'p50_ms':statistics.median(v),'p95_ms':sorted(v)[math.ceil(len(v)*.95)-1],'max_ms':max(v)} for k,v in groups.items()}
scale=[r for r in rows if not r['stage'].startswith('cold_')];cold=[r for r in rows if r['stage']=='cold_process_to_ledger_ready'];assert len(cold)==20;assert len({r['pid'] for r in cold})==20
mixed=[json.loads(s) for s in (ae/'metrics-intermediate.jsonl').read_text().splitlines() if s.strip()];mixed=[r for r in mixed if r['stage']=='cold_process_to_ledger_ready']
saved=[r['elapsed_ms'] for r in scale if r['stage']=='large_rich_save' and 'elapsed_ms' in r];assert len(saved)==20;assert any(r['stage']=='complete' and r.get('passed') for r in scale)
native=json.loads((we/'native-scale.json').read_text());wc=json.loads((we/'cold-start.json').read_text());assert native['passed'] and wc['passed'];assert len(wc['samples'])==20
report={'phase':'0.8C2A3','candidate':'0.8.1-alpha.4','windows_benchmark_source_aggregate':native['sourceAggregateSha256'],'android':summarize(scale),'android_cold_mixed':summarize(mixed),'android_cold_exclusive':summarize(cold[-20:]),'windows':summarize(native['samples']),'windows_cold':summarize([dict(r,stage='cold_home') for r in wc['samples']]),'android_scale_ui_passed':True,'android_large_rich_save_rounds':20,'android_large_rich_over_1000ms':sum(v>1000 for v in saved),'android_exclusive_cold_rounds':20,'performance_fully_passed':False,'physical_s23_tested':False,'scope':'Cold process, not cold OS filesystem cache. Android instrumentation overhead included. Exclusive means no other workload launched by this task. Real external services disabled; no endurance claim.'}
(we/'performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))

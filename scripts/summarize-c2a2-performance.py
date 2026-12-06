from pathlib import Path
import json,math,statistics
r=Path(__file__).resolve().parents[1];out=r/'apps/windows/evidence/0.8C2A2'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def stats(rows):
 result={}
 for stage in sorted({x['stage'] for x in rows if 'elapsed_ms'in x}):
  v=sorted(x['elapsed_ms'] for x in rows if x['stage']==stage and 'elapsed_ms'in x)
  result[stage]={'n':len(v),'p50_ms':statistics.median(v),'p95_ms':v[math.ceil(len(v)*.95)-1],'max_ms':max(v)}
 return result
android=read(r/'apps/android/evidence/0.8C2A2/scale-final-samples.json');windows=read(out/'native-scale.json')
assert any(x['stage']=='complete' and x.get('passed') for x in android)
saves=[x for x in android if x['stage']=='large_rich_save'];assert len(saves)==20
report={'phase':'0.8C2A2','candidate':'0.8.1-alpha.3','android':stats(android),'windows':stats(windows['samples']),'android_scale_ui_passed':True,'android_large_rich_save_rounds':20,'android_large_rich_over_1000ms':sum(not x['within_1000ms'] for x in saves),'windows_all_pages_unique_records':windows['all_bill_pages_verified'],'windows_source_aggregate':windows['sourceAggregateSha256'],'performance_fully_passed':False,'remaining_large_ui_latency':True,'cold_process_startup_measured':False,'physical_s23_tested':False,'notes':['Actual native UI plus observation/IPC costs; small n is not a stable tail estimate.','Performance runs overlapped emulator/desktop and some builds/tests; no controlled speedup ratio.','20 activity/page opens occur after full integrity checks; they are not process cold-start measurements.','Initial slow attempts and historical ANR are retained.','Server scale recovery reuses C2A evidence; new Android query reopened the same full restored dataset.']}
(out/'performance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'android':report['android'],'windows':report['windows']},indent=2))

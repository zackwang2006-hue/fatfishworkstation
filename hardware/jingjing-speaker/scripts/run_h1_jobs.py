"""Sequential native operations with evidence checks; never opens a visible editor."""
from pathlib import Path
import argparse,subprocess,json,hashlib,datetime,sys
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--board',required=True);ap.add_argument('--phase',choices=['place','wire'],required=True);ap.add_argument('--session',required=True);ap.add_argument('--skip',action='append',default=[])
args=ap.parse_args();jobs=ROOT/'verification/h1/jobs'/args.board
manifest=json.loads((jobs/'job-manifest.json').read_text(encoding='utf-8'))
assert hashlib.sha256(Path(manifest['source']).read_bytes()).hexdigest()==manifest['source_sha256'],'Electrical input changed after job generation'
report={'board':args.board,'phase':args.phase,'input_sha256':manifest['source_sha256'],'results':[]}
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
reportpath=ROOT/'verification/h1'/f'{stamp}-{args.board}-{args.phase}.json'
for page in manifest['pages']:
 if page['page'] in args.skip:continue
 job=jobs/(page['page']+'-'+args.phase+'.js')
 cmd=[sys.executable,str(ROOT/'scripts/eda_cli.py'),'--label','h1-'+page['page']+'-'+args.phase,'--brief','--code-file',str(job),'--timeout','170','--','invoke','--session',args.session,'--ext-uuid','eda','--timeout','160000']
 proc=subprocess.run(cmd,capture_output=True,encoding='utf-8')
 if proc.returncode:
  report['failure']={'page':page['page'],'returncode':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr}
  reportpath.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps(report['failure'],ensure_ascii=False),flush=True);raise SystemExit(1)
 summary=json.loads(proc.stdout.strip());evidence=json.loads(Path(summary['evidence']).read_text(encoding='utf-8'))
 assert evidence['result']['ok']
 result=evidence['result']['value'];mismatches=result.get('pinMismatches',[])
 report['results'].append({'page':page['page'],'evidence':summary['evidence'],'pinMismatches':mismatches,'componentCount':len(result.get('components',[])),'connectionCount':len(result.get('connections',[])),'ncCount':len(result.get('nc',[]))})
 reportpath.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(report['results'][-1],ensure_ascii=False),flush=True)
report['status']='pin_mismatches' if any(r['pinMismatches'] for r in report['results']) else 'completed'
reportpath.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'batch_report':str(reportpath),'status':report['status']},ensure_ascii=False),flush=True)
if report['status']!='completed':raise SystemExit(1)

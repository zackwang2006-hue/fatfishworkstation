"""Read-only checks bind the Windows-only 0.7B artifacts to tested runtime and current sources."""
import json,hashlib,zipfile,re
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent.parent
W=ROOT/'apps/windows';E=W/'evidence/0.7.0-alpha.2';STAGE=W/'dist/WhaleWorkbench-win32-x64';APP=STAGE/'resources/app'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text('utf-8-sig'))
def verify():
 freeze=load(E/'source-freeze.json');native=load(E/'wake-native.json');voice=load(E/'voice-verification.json');model=load(E/'wake-model.json')
 expected={x['path']:x['sha256'] for x in freeze['files']}
 assert {p.relative_to(APP).as_posix():sha(p) for p in APP.rglob('*') if p.is_file()}==expected
 for name,digest in expected.items():
  source=ROOT/name.removeprefix('vendor/') if name.startswith('vendor/foundation/') else W/name
  assert source.is_file() and sha(source)==digest,('stale runtime',name)
 assert native['passed'] and native['asr_calls']==0 and native['runtime_hashes']==expected
 assert native['real_microphone_tested'] is False and native['native']['real_microphone_tested'] is False
 assert len(native['native']['timings_ms'])==5 and len(native['native']['checks'])==9 and all(native['native']['checks'].values())
 assert native['reopen']['checks']['reopenDoesNotListen'] and native['reopen']['passed']
 assert voice['ok'] and voice['inputs_unchanged'] and voice['sourceAggregateSha256']==freeze['aggregateSha256']
 assert len(voice['checks'])==22 and all(voice['checks'].values()) and all(voice['forcedReopen'].values()) and voice['saved']==20 and voice['maxPersistedMs']<=1000
 assert voice['capture']['realASR'] is False and len(voice['capture']['calls'])==24
 assert model['passed'] and model['real_microphone_tested'] is False and model['two_hour_background_tested'] is False
 assert model['positive']['hits']==1 and len(model['negative_upstream_speech'])==7 and all(x['hits']==0 for x in model['negative_upstream_speech'])
 assert model['paced_silence']['seconds']==60 and model['paced_silence']['hits']==0
 for name,digest in model['model_hashes'].items():assert sha(W/'assets/wake'/name)==digest
 node=(E/'node-tests-final.log').read_text('utf-8');assert re.search(r'tests 171\b',node) and re.search(r'pass 171\b',node) and re.search(r'fail 0\b',node)
 install=load(E/'installation.json');assert install['new_version']=='0.7.0-alpha.2' and all(install['checks'].values())
 artifacts=[]
 for suffix in ['setup.exe','win-x64-portable.zip']:
  p=W/'dist'/('WhaleWorkbench-0.7.0-alpha.2-'+suffix);artifacts.append({'file':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
 assert artifacts[0]['sha256']==install['new_installer_sha256']
 with zipfile.ZipFile(ROOT/artifacts[1]['file']) as z:
  contents={x.filename:hashlib.sha256(z.read(x)).hexdigest() for x in z.infolist() if not x.is_dir()}
 assert contents=={p.relative_to(STAGE).as_posix():sha(p) for p in STAGE.rglob('*') if p.is_file()}
 old=load(ROOT/'foundation/evidence/0.7.0-alpha.1/release.json')
 android=next(x for x in old['artifacts'] if x['file'].endswith('.apk'));assert sha(ROOT/android['file'])==android['sha256']
 assert load(ROOT/'foundation/package.json')['version']=='0.7.0-alpha.1'
 return {'passed':True,'version':'0.7.0-alpha.2','at':datetime.now(timezone.utc).isoformat(),'scope':'Windows-only release; unchanged Android/backend retain 0.7A evidence, not rerun counts','node_tests':171,'wake_native_checks':9,'wake_events':5,'voice_checks':22,'runtime_files':len(expected),'artifacts':artifacts,'unchanged_android':android,'real_wake_tested':False,'installation_checks':len(install['checks']),'runtime_aggregate':freeze['aggregateSha256'],'verifier_sha256':sha(Path(__file__)),'evidence_sha256':{p.name:sha(p) for p in [E/'source-freeze.json',E/'wake-native.json',E/'voice-verification.json',E/'wake-model.json',E/'node-tests-final.log',E/'installation.json']}}
if __name__=='__main__':
 report=verify();(E/'release.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps(report,ensure_ascii=True))

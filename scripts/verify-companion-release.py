"""Read-only release validation for 0.7C. Mutations in negative checks are in memory only."""
import json,hashlib,zipfile,re
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent.parent
W=ROOT/'apps/windows';E=W/'evidence/0.7.0-alpha.3';A=ROOT/'apps/android';AE=A/'evidence/0.7.0-alpha.2'
STAGE=W/'dist/WhaleWorkbench-win32-x64';APP=STAGE/'resources/app'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text('utf-8-sig'))

def verify():
 freeze=load(E/'source-freeze.json');expected={x['path']:x['sha256'] for x in freeze['files']}
 assert {p.relative_to(APP).as_posix():sha(p) for p in APP.rglob('*') if p.is_file()}==expected
 for name,digest in expected.items():
  source=ROOT/name.removeprefix('vendor/') if name.startswith('vendor/foundation/') else W/name
  assert source.is_file() and sha(source)==digest,('stale runtime',name)
 for name in ['companion-native.json','voice-verification.json','agent-verification.json','chat-verification.json']:
  d=load(E/name);assert d.get('passed',d.get('ok')) and d['sourceAggregateSha256']==freeze['aggregateSha256'],name
  if 'checks' in d:assert all(d['checks'].values()),name
 companion=load(E/'companion-native.json');assert len(companion['checks'])==10
 before=companion['animation']['before'];after=companion['animation']['after'];assert after['webgl'] and after['frames']>before['frames']+10 and after['parameters']!=before['parameters'] and not after['errors']
 assert load(E/'agent-verification.json')['checks']['companionOpensExactOriginalReviewWithoutWrite']
 voice=load(E/'voice-verification.json');assert voice['saved']==20 and len(voice['capture']['calls'])==24 and not voice['capture']['realASR'] and all(voice['forcedReopen'].values())
 wake=load(E/'wake-native.json');assert wake['passed'] and wake['runtime_hashes']==expected and wake['asr_calls']==0 and all(wake['native']['checks'].values()) and len(wake['native']['timings_ms'])==5 and not wake['real_microphone_tested']
 node=(E/'node-tests-final.log').read_text('utf-8');assert re.search(r'tests 173\b',node) and re.search(r'pass 173\b',node) and re.search(r'fail 0\b',node)
 install=load(E/'installation.json');assert install['new_version']=='0.7.0-alpha.3' and all(install['checks'].values())
 artifacts=[]
 for p in [W/'dist/WhaleWorkbench-0.7.0-alpha.3-setup.exe',W/'dist/WhaleWorkbench-0.7.0-alpha.3-win-x64-portable.zip',A/'dist/jingjing-0.7.0-alpha.2.apk']:
  artifacts.append({'file':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
 assert artifacts[0]['sha256']==install['new_installer_sha256']
 with zipfile.ZipFile(ROOT/artifacts[1]['file']) as z:
  assert {x.filename:hashlib.sha256(z.read(x)).hexdigest() for x in z.infolist() if not x.is_dir()}=={p.relative_to(STAGE).as_posix():sha(p) for p in STAGE.rglob('*') if p.is_file()}
 android=load(AE/'verification.json');build=load(AE/'build.json');assert android['passed'] and not android['physical_s23_tested'] and build['inputs_unchanged']
 assert android['installed_main_sha256']==build['sha256']==artifacts[2]['sha256']==sha(AE/'installed-main.apk')
 assert sha(A/'dist/jingjing-0.7.0-alpha.2.androidTest.apk')==build['test_apk']['sha256']
 for group in ['source_sha256','test_source_sha256','build_input_sha256']:
  for name,digest in build[group].items():assert sha(A/name)==digest,('Android source mismatch',name)
 assert len(android['suites'])==6 and all(x['passed'] and x['main_sha256']==build['sha256'] and x['test_sha256']==build['test_apk']['sha256'] for x in android['suites'])
 model_check=load(E/'model-verification.json');assert model_check['passed'] and model_check['count']==63
 for item in model_check['blobs']:
  data=(W/'assets/avatar'/item['path'].removeprefix('live2d_viewer/model/')).read_bytes();assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==item['sha']
 model=load(W/'assets/avatar-provenance.json')
 for name,digest in model['model']['files'].items():assert sha(W/'assets/avatar'/name)==digest
 for name,digest in model['runtime']['files'].items():assert sha(W/'assets/avatar-runtime'/name)==digest
 with zipfile.ZipFile(ROOT/artifacts[2]['file']) as z:
  for folder in ['avatar','avatar-runtime']:
   for p in (W/'assets'/folder).rglob('*'):
    if p.is_file():assert hashlib.sha256(z.read('assets/avatar/'+folder+'/'+p.relative_to(W/'assets'/folder).as_posix())).hexdigest()==sha(p)
  assert b'SYSTEM_ALERT_WINDOW' not in z.read('AndroidManifest.xml') # manifest is binary; source assertion below is authoritative
 assert 'SYSTEM_ALERT_WINDOW' not in (A/'app/src/main/AndroidManifest.xml').read_text('utf-8')
 actual=load(AE/'companion.json');assert actual['passed'] and actual['checks']==12 and not actual['physical_s23_tested'] and actual['after']['frames']>actual['before']['frames'] and actual['after']['parameters']!=actual['before']['parameters'] and not actual['after']['errors']
 assert load(ROOT/'foundation/package.json')['version']=='0.7.0-alpha.1'
 evidence=[E/n for n in ['source-freeze.json','model-verification.json','companion-native.json','agent-verification.json','chat-verification.json','voice-verification.json','wake-native.json','node-tests-final.log','installation.json']]+[AE/n for n in ['build.json','verification.json','companion.json']]
 return {'passed':True,'at':datetime.now(timezone.utc).isoformat(),'windows_version':'0.7.0-alpha.3','android_version':'0.7.0-alpha.2','backend_version':'0.7.0-alpha.1','node_tests':173,'companion_windows_checks':10,'agent_checks':len(load(E/'agent-verification.json')['checks']),'android_suites':android['suites'],'runtime_files':len(expected),'runtime_aggregate':freeze['aggregateSha256'],'installation_checks':len(install['checks']),'artifacts':artifacts,'physical_s23_tested':False,'long_run_tested':False,'verifier_sha256':sha(Path(__file__)),'evidence_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in evidence}}

if __name__=='__main__':
 report=verify();(E/'release.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps(report,ensure_ascii=True))

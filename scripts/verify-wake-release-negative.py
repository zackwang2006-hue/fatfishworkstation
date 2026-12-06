import importlib.util,copy,json,hashlib
from pathlib import Path
from datetime import datetime,timezone
spec=importlib.util.spec_from_file_location('wake_release',Path(__file__).with_name('verify-wake-release.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
load=m.load
baseline=m.verify();assert baseline['passed']
before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in m.E.iterdir() if p.is_file()}
def omit_round(r):r['native']['timings_ms'].pop()
def false_real(r):r['real_microphone_tested']=True
def stale_voice(r):r['sourceAggregateSha256']='0'*64
def wrong_model(r):r['model_hashes']['keywords.txt']='0'*64
def wrong_installer(r):r['new_installer_sha256']='0'*64
checks=[]
for file,mutation in [('wake-native.json',omit_round),('wake-native.json',false_real),('voice-verification.json',stale_voice),('wake-model.json',wrong_model),('installation.json',wrong_installer)]:
 seen=[]
 def altered(p):
  r=load(p)
  if p.name==file:r=copy.deepcopy(r);mutation(r);seen.append(True)
  return r
 m.load=altered
 try:m.verify()
 except AssertionError:assert seen;checks.append({'mutation':mutation.__name__,'rejected':True})
 else:raise AssertionError('bad evidence accepted: '+file)
 finally:m.load=load
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in before.items())
report={'passed':True,'at':datetime.now(timezone.utc).isoformat(),'baseline_passed':True,'real_evidence_unchanged':True,'checks':checks,'verifier_sha256':m.sha(Path(__file__).with_name('verify-wake-release.py'))}
(m.E/'release-negative.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))

import importlib.util,copy,json
from pathlib import Path
p=Path(__file__).with_name('verify-companion-release.py');spec=importlib.util.spec_from_file_location('companion_release',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
baseline=m.verify();original=m.load;checks=[]
cases=[
 ('wrong runtime binding','companion-native.json',lambda d:d.update(sourceAggregateSha256='0'*64)),
 ('non-animated renderer','companion-native.json',lambda d:d['animation']['after'].update(frames=d['animation']['before']['frames'])),
 ('permission check failed','companion-native.json',lambda d:d['checks'].update(isolatedNoBusinessWritesOrMic=False)),
 ('false physical device claim','verification.json',lambda d:d.update(physical_s23_tested=True)),
 ('wrong installed APK','verification.json',lambda d:d.update(installed_main_sha256='0'*64)),
]
for label,name,mutate in cases:
 def altered(path):
  data=copy.deepcopy(original(path))
  if path.name==name:mutate(data)
  return data
 m.load=altered
 try:m.verify()
 except AssertionError:checks.append({'case':label,'rejected':True})
 else:raise AssertionError('Verifier accepted mutation '+label)
 finally:m.load=original
report={'passed':True,'checks':checks,'real_evidence_mutated':False,'verifier_sha256':baseline['verifier_sha256']}
(m.E/'release-negative.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))

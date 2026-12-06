import json,hashlib,zipfile,tempfile,shutil,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent; out=root/'ops/evidence/0.8C2B3'; private=root/'ops/evidence/private'
sha=lambda b:hashlib.sha256(b).hexdigest()
old=json.loads((root/'ops/evidence/0.8A/release.json').read_text()); archive=root/old['artifact']
assert sha(archive.read_bytes())==old['sha256']
# Rebuild from existing reviewed allowlist using current source, preserving old archive.
with zipfile.ZipFile(archive) as z:
 names=json.loads(z.read('SHA256SUMS.json')); entries={}
 for name in names:
  if name=='RUNBOOK.md':entries[name]=(root/'docs/服务器部署与运维运行说明.md').read_bytes()
  elif name=='package.json':
   package=json.loads(z.read(name));package['version']='0.8.0-alpha.2';entries[name]=(json.dumps(package,indent=2)+'\n').encode()
  else:entries[name]=(root/name).read_bytes()
manifest={n:sha(b) for n,b in entries.items()};entries['SHA256SUMS.json']=json.dumps(manifest,indent=2).encode()
archive=root/'ops/dist/jingjing-server-0.8.0-alpha.2.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for n,b in entries.items():z.writestr(n,b)
old['sha256']=sha(archive.read_bytes())
stage=Path(tempfile.mkdtemp(prefix='b3-package-',dir=private))
with zipfile.ZipFile(archive) as z:
 manifest=json.loads(z.read('SHA256SUMS.json')); assert set(z.namelist())==set(manifest)|{'SHA256SUMS.json'}
 for name,digest in manifest.items():
  assert not any(x in name for x in ['..','.local.','.credentials.','/secrets/','/evidence/'])
  assert sha(z.read(name))==digest
  if (root/name).is_file() and name not in ['package.json','RUNBOOK.md']:assert sha((root/name).read_bytes())==digest,name
 z.extractall(stage)
# Test code is injected only into isolated extracted test directory, never release archive.
shutil.copytree(root/'ops/tests',stage/'ops/tests');(stage/'ops/evidence/private').mkdir(parents=True)
for name in ['test.crt','test.key']:shutil.copyfile(private/name,stage/'ops/evidence/private'/name)
tests=[str(p) for p in (stage/'ops/tests').glob('*.test.mjs')]
r=subprocess.run(['node','--test','--test-concurrency=1','--test-reporter=tap',*tests],cwd=stage,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=180)
(out/'packaged-ops.tap').write_bytes(r.stdout+r.stderr);assert r.returncode==0
report={'passed':True,'archive':str(archive),'sha256':old['sha256'],'entriesVerified':len(manifest),'extractedStage':str(stage),'realServices':False,'nativeUiLaunched':False,'testsInjectedOnlyIntoTemporaryCopy':True}
(out/'packaged-restore.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

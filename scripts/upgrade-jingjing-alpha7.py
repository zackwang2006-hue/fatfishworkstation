"""Run with sudo on the existing host. Only Jingjing's release/unit is changed."""
import hashlib,json,os,subprocess,time,urllib.request,zipfile
from pathlib import Path
BASE=Path('/opt/jingjing-demo');RELEASE=BASE/'releases/0.8.0-alpha.7';ARCHIVE=Path('/tmp/jingjing-server-0.8.0-alpha.7.zip')
SHA='5880fc089ef7289ae7ac55e7631cd5d50398db30cbf7957f4ee427870bc76740'
def run(*args):return subprocess.check_output(args,text=True).strip()
def audit():
 return {'pids':{n:run('systemctl','show',n,'--property=MainPID','--value') for n in ['scheduleline','scheduleline-https']},'containers':run('docker','ps','--format','{{.ID}} {{.Names}}'),'hashes':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ['/opt/scheduleline/https/Caddyfile','/etc/systemd/system/scheduleline.service','/etc/systemd/system/scheduleline-https.service']}}
before=audit();assert not RELEASE.exists();assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()==SHA
unit=Path('/etc/systemd/system/jingjing-demo.service');prior=unit.read_text();old=(BASE/'current').resolve();assert str(old)=='/opt/jingjing-demo/releases/0.8.0-alpha.6';assert str(old)+'/apps/web-demo/server.mjs' in prior
evidence=BASE/'upgrade-evidence/alpha7';evidence.mkdir(parents=True,exist_ok=False);(evidence/'before.json').write_text(json.dumps(before,indent=2));(evidence/'previous.service').write_text(prior)
with zipfile.ZipFile(ARCHIVE) as z:
 manifest=json.loads(z.read('SHA256SUMS.json'))
 for name,sha in manifest.items():
  assert not name.startswith('/') and '..' not in Path(name).parts
  assert hashlib.sha256(z.read(name)).hexdigest()==sha
 RELEASE.mkdir()
 for name in [*manifest,'SHA256SUMS.json']:
  path=RELEASE/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(name));path.chmod(0o644)
node=str(BASE/'runtime/node-v24.23.0-linux-x64/bin/node')
run(node,'--check',str(RELEASE/'apps/web-demo/server.mjs'))
run(node,'--input-type=module','-e',"await import('file://"+str(RELEASE/'apps/web-demo/desktop-adapter.mjs')+"');console.log('adapter-import-ok')")
def link(target):
 temp=BASE/'next-alpha7';assert not temp.exists();temp.symlink_to(target);os.replace(temp,BASE/'current')
env=Path('/etc/jingjing-demo/demo.env');previous_env=env.read_text();backup=evidence/'previous.env';backup.write_text(previous_env);backup.chmod(0o600)
try:
 updated='\n'.join(line for line in previous_env.splitlines() if not line.startswith('JINGJING_DEMO_PUBLIC='))+'\nJINGJING_DEMO_PUBLIC=1\n';env.write_text(updated);env.chmod(0o600)
 link(RELEASE);unit.write_text(prior.replace(str(old)+'/apps/web-demo/server.mjs',str(RELEASE)+'/apps/web-demo/server.mjs'))
 run('systemctl','daemon-reload');run('systemctl','restart','jingjing-demo.service')
 for attempt in range(30):
  try:
   request=urllib.request.Request('http://127.0.0.1:4280/health/ready',headers={'Host':'106.52.92.29:8443'})
   with urllib.request.urlopen(request,timeout=3) as r:health=json.load(r)
   assert health['status']=='ready';break
  except Exception:
   if attempt==29:raise
   time.sleep(1)
 after=audit();assert after==before,'Other project state changed; inspect evidence'
 result={'passed':True,'release':str(RELEASE),'sha256':SHA,'health':health,'other_projects_unchanged':after==before,'before':before,'after':after}
 (evidence/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
except Exception:
 env.write_text(previous_env);env.chmod(0o600)
 link(old);unit.write_text(prior);run('systemctl','daemon-reload');run('systemctl','restart','jingjing-demo.service');raise

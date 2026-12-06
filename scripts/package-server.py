"""Explicit runtime allowlist + independent extracted-package HTTPS smoke."""
import hashlib,json,os,socket,ssl,subprocess,tempfile,time,urllib.request,zipfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;OPS=ROOT/'ops';E=OPS/'evidence/0.8A';DIST=OPS/'dist';DIST.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
for platform in ['win32','linux']:
    report=json.loads((E/f'{platform}.json').read_text('utf-8'));assert report['passed']
    for name,digest in report['sources'].items():assert sha((ROOT/name).read_bytes())==digest,('stale',platform,name)
runtime_files=[]
for name in ['cli.mjs','common.mjs','doctor.mjs','edge.mjs','lifecycle.mjs','runtime.mjs','snapshot.mjs','package.json','README.md']:runtime_files.append(OPS/name)
runtime_files+=sorted((OPS/'deploy').iterdir())
runtime_files+=[p for p in (ROOT/'foundation').iterdir() if p.is_file() and (p.suffix in {'.mjs','.py'} or p.name in {'package.json','billing-parser-requirements.txt'})]
for folder in ['contracts','providers','companion','skills']:
    runtime_files += [p for p in (ROOT/'foundation'/folder).rglob('*') if p.is_file() and p.suffix in {'.mjs','.json'}]
runtime_files += [ROOT/'channels/qq'/name for name in ['cli.mjs','gateway.mjs','http.mjs','package.json','README.md']]
entries={p.relative_to(ROOT).as_posix():p.read_bytes() for p in runtime_files}
assert all(not any(part in name for part in ['/data/','/secrets/','/evidence/','.credentials.','.local.']) for name in entries)
entries['RUNBOOK.md']=(ROOT/'docs/服务器部署与运维运行说明.md').read_bytes()
entries['package.json']=(json.dumps({'name':'jingjing-server-distribution','version':'0.8.0-alpha.1','private':True,'scripts':{'start':'node ops/cli.mjs serve','doctor':'node ops/cli.mjs doctor'},'engines':{'node':'>=24.0.0'}},indent=2)+'\n').encode()
manifest={name:sha(data) for name,data in entries.items()};entries['SHA256SUMS.json']=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
artifact=DIST/'jingjing-server-0.8.0-alpha.1.zip'
with zipfile.ZipFile(artifact,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for name,data in sorted(entries.items()):
        info=zipfile.ZipInfo(name,date_time=(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,data)
private=OPS/'evidence/private';stage=Path(tempfile.mkdtemp(prefix='release-',dir=private));program=stage/'program';program.mkdir()
with zipfile.ZipFile(artifact) as z:
    assert set(z.namelist())==set(entries)
    for name,digest in manifest.items():assert sha(z.read(name))==digest
    z.extractall(program)
data=stage/'data';env={**os.environ,'JINGJING_SERVER_DATA':str(data),'JINGJING_TLS_CA':str(private/'test.crt')}
def run(args):
    result=subprocess.run(['node','ops/cli.mjs',*args],cwd=program,env=env,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    assert result.returncode==0,result.stderr.decode('utf-8','replace');return result.stdout.decode('utf-8')
run(['init'])
def free_port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
c=json.loads((data/'server.config.json').read_text());c['port']=free_port();c['backendPort']=free_port();c['publicOrigin']=f'https://127.0.0.1:{c["port"]}';(data/'server.config.json').write_text(json.dumps(c))
for a,b in [('test.crt','server.crt'),('test.key','server.key')]:shutil.copyfile(private/a,data/'secrets/tls'/b)
readiness=json.loads(run(['doctor']));assert readiness['ready_for_core']
server=subprocess.Popen(['node','ops/cli.mjs','serve'],cwd=program,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
ctx=ssl.create_default_context(cafile=str(private/'test.crt'))
def request(path,token=None,body=None):
    headers={'X-Jingjing-Protocol':'4','Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(c['publicOrigin']+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
    with urllib.request.urlopen(req,context=ctx,timeout=3) as response:return json.load(response)
try:
    for attempt in range(60):
        try:
            if request('/ops/health')['version']=='0.8.0-alpha.1':break
        except Exception:
            if server.poll() is not None:raise AssertionError('packaged server exited')
            time.sleep(.2)
    else:raise AssertionError('packaged readiness timeout')
    invite=stage/'invite.credentials.local.json';device=stage/'device.credentials.local.json';run(['invite','packaged test',str(invite)]);run(['pair-client',str(invite),str(device)]);d=json.loads(device.read_text())
    assert request('/health')['schema']==10
    request('/v1/records',d['token'],{'epoch':d['epoch'],'command_id':'packaged-write','entity_id':'packaged','base_version':0,'action':'create','payload':{'title':'packaged fixture'}})
    assert request('/v1/records',d['token'])['records'][0]['title']=='packaged fixture'
finally:server.terminate();server.wait(timeout=15)
run(['recover-dead-locks']);backup=stage/'backup';run(['backup',str(backup)]);restored=stage/'restored';env['JINGJING_SERVER_DATA']=str(restored);run(['restore',str(backup)]);assert (restored/'recovery-review.required').exists()
report={'passed':True,'artifact':artifact.relative_to(ROOT).as_posix(),'bytes':artifact.stat().st_size,'sha256':sha(artifact.read_bytes()),'entries':manifest,'windows_report_sha256':sha((E/'win32.json').read_bytes()),'linux_report_sha256':sha((E/'linux.json').read_bytes()),'packager_sha256':sha(Path(__file__).read_bytes()),'packaged_checks':['SHA allowlist','fresh init','doctor','trusted test-CA HTTPS','pair','business write/read','original health compatibility','process stop','dead-lock recovery','unified backup','new-directory restore quarantine'],'contains_real_credentials':False,'contains_private_keys':False,'contains_node_python_qq_engine':False}
(E/'release.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in report.items() if k!='entries'},ensure_ascii=False))

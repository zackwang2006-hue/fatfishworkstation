"""Package only the QQ runtime allowlist; never scan/copy user data."""
import hashlib,json,subprocess,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
QQ=ROOT/'channels/qq'; E=QQ/'evidence/0.7D'; DIST=QQ/'dist'; DIST.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
verification=json.loads((E/'verification.json').read_text('utf-8'))
assert verification['passed']
for name,digest in verification['sources'].items():
    assert sha((ROOT/name).read_bytes())==digest,('verification stale',name)
entries={name:(QQ/name).read_bytes() for name in ['cli.mjs','gateway.mjs','http.mjs','README.md']}
package=json.loads((QQ/'package.json').read_text('utf-8'));package['scripts']={'start':'node cli.mjs start'}
entries['package.json']=(json.dumps(package,ensure_ascii=False,indent=2)+'\n').encode()
entries['RUNBOOK.md']=(ROOT/'docs/QQ与服务器提醒运行说明.md').read_text('utf-8').replace('(../research/','(research/').encode()
entries['research/qq-onebot-2026-12-04.md']=(ROOT/'research/qq-onebot-2026-12-04.md').read_bytes()
manifest={name:sha(data) for name,data in entries.items()}
entries['SHA256SUMS.json']=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
artifact=DIST/'jingjing-qq-gateway-0.7.0-alpha.1.zip'
with zipfile.ZipFile(artifact,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for name,data in sorted(entries.items()):
        info=zipfile.ZipInfo(name,date_time=(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,data)
with zipfile.ZipFile(artifact) as z:
    assert set(z.namelist())==set(entries)
    for name,digest in manifest.items():assert sha(z.read(name))==digest
    private=QQ/'evidence/private';private.mkdir(exist_ok=True)
    extracted=Path(tempfile.mkdtemp(prefix='release-',dir=private));z.extractall(extracted)
for args in [['node','cli.mjs','help'],['node','cli.mjs','init']]:
    result=subprocess.run(args,cwd=extracted,capture_output=True,check=False)
    assert result.returncode==0,result.stderr.decode('utf-8','replace')
assert (extracted/'data/qq.credentials.local.json').exists()
report={'passed':True,'artifact':artifact.relative_to(ROOT).as_posix(),'bytes':artifact.stat().st_size,'sha256':sha(artifact.read_bytes()),'entries':manifest,'verification_sha256':sha((E/'verification.json').read_bytes()),'packager_sha256':sha(Path(__file__).read_bytes()),'packaged_cli_smoke':['help','init'],'contains_real_credentials':False,'contains_qq_engine':False,'contains_node':False}
(E/'release.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='entries'},ensure_ascii=False))

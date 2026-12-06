from pathlib import Path
import json,hashlib,re,zipfile
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent.parent;E=ROOT/'ops/evidence/0.8A'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text('utf-8'))
r=load(E/'release.json');assert r['passed'] and sha(ROOT/r['artifact'])==r['sha256']
for platform in ['win32','linux']:
    p=E/(platform+'.json');report=load(p);assert report['passed']
    assert r['windows_report_sha256' if platform=='win32' else 'linux_report_sha256']==sha(p)
    assert report['tests']['sha256']==sha(E/(platform+'-ops.tap'))
    for name,digest in report['sources'].items():assert sha(ROOT/name)==digest,(platform,name)
s=load(E/'systemd.json');assert s['passed'] and s['stopped']
for name,digest in s['sources'].items():assert sha(ROOT/'ops'/name)==digest
with zipfile.ZipFile(ROOT/r['artifact']) as z:
    assert set(z.namelist())==set(r['entries'])|{'SHA256SUMS.json'}
    for name,digest in r['entries'].items():
        assert hashlib.sha256(z.read(name)).hexdigest()==digest
        if name not in ['RUNBOOK.md','package.json']:assert sha(ROOT/name)==digest,name
    assert z.read('RUNBOOK.md')==(ROOT/'docs/服务器部署与运维运行说明.md').read_bytes()
documents=[ROOT/'README.md',ROOT/'ops/README.md',*sorted((ROOT/'docs').glob('*.md'))];links=0
for path in documents:
    for link in re.findall(r'\]\(([^)]+)\)',path.read_text('utf-8')):
        if re.match(r'^(https?://|#|mailto:)',link):continue
        assert (path.parent/unquote(link.split('#',1)[0].strip('<>'))).resolve().exists(),(path,link)
        links+=1
gaps=(ROOT/'docs/开发缺口台账.md').read_text('utf-8');ids=re.findall(r'^\| ((?:D|E)\d\d) \|',gaps,re.M);assert len(ids)==len(set(ids))==28 and set(ids)=={f'D{i:02}' for i in range(1,22)}|{f'E{i:02}' for i in range(1,8)}
manual=(ROOT/'docs/人工验收清单.md').read_text('utf-8');ids=re.findall(r'^\| (MAN-[A-Z]+-\d\d) \|',manual,re.M);assert len(ids)==len(set(ids))==71
for key in ['MAN-OPS-01','MAN-OPS-02','MAN-OPS-03']:
    row=next(line for line in manual.splitlines() if line.startswith('| '+key+' |'));assert '待' in row.split('|')[-2]
record=(ROOT/'docs/0.8A实施与验收记录.md').read_text('utf-8');assert r['sha256'] in record and '首版未结项' in record and '31/31' in record and '43/43' in record
result={'passed':True,'development_ids':21,'external_ids':7,'manual_ids':71,'local_links':links,'artifact_sha256':r['sha256'],'release_sha256':sha(E/'release.json'),'systemd_stopped':True,'documents':{p.relative_to(ROOT).as_posix():sha(p) for p in documents},'verifier_sha256':sha(Path(__file__))}
(E/'delivery-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in result.items() if k!='documents'}))

import hashlib,json,re,zipfile
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent.parent;E=ROOT/'channels/qq/evidence/0.7D'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_text('utf-8'))
v=load(E/'verification.json');r=load(E/'release.json');assert v['passed'] and r['passed']
assert r['verification_sha256']==sha(E/'verification.json')
assert v['gateway']['sha256']==sha(E/'gateway.tap') and v['foundation']['sha256']==sha(E/'foundation-affected.tap')
for name,digest in v['sources'].items():assert sha(ROOT/name)==digest,('stale source',name)
assert sha(ROOT/r['artifact'])==r['sha256']
with zipfile.ZipFile(ROOT/r['artifact']) as z:
    assert set(z.namelist())==set(r['entries'])|{'SHA256SUMS.json'}
    for name,digest in r['entries'].items():assert hashlib.sha256(z.read(name)).hexdigest()==digest
documents=[ROOT/'README.md',ROOT/'channels/qq/README.md',ROOT/'research/qq-onebot-2026-12-04.md',*sorted((ROOT/'docs').glob('*.md'))]
links=0
for file in documents:
    text=file.read_text('utf-8')
    for link in re.findall(r'\]\(([^)]+)\)',text):
        if re.match(r'^(https?://|#|mailto:)',link):continue
        target=(file.parent/unquote(link.split('#',1)[0].strip('<>'))).resolve()
        assert target.exists(),(str(file),link)
        links+=1
gaps=(ROOT/'docs/开发缺口台账.md').read_text('utf-8');ids=re.findall(r'^\| ((?:D|E)\d\d) \|',gaps,re.M)
assert len(ids)==len(set(ids))==28 and set(ids)=={f'D{i:02}' for i in range(1,22)}|{f'E{i:02}' for i in range(1,8)}
manual=(ROOT/'docs/人工验收清单.md').read_text('utf-8');ids=re.findall(r'^\| (MAN-[A-Z]+-\d\d) \|',manual,re.M);assert len(ids)==len(set(ids))==71
record=(ROOT/'docs/0.7D实施与验收记录.md').read_text('utf-8');assert r['sha256'] in record and '85/85' in record and '130/130' in record and '首版未结项' in record
report={'passed':True,'local_links':links,'development_ids':21,'external_ids':7,'manual_ids':71,'gateway_tests':v['gateway']['tests'],'foundation_affected_tests':v['foundation']['tests'],'artifact_sha256':r['sha256'],'release_sha256':sha(E/'release.json'),'documentation':{p.relative_to(ROOT).as_posix():sha(p) for p in documents},'verifier_sha256':sha(Path(__file__))}
(E/'delivery-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in report.items() if k!='documentation'}))

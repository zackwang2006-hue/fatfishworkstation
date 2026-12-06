import re,json,hashlib
from pathlib import Path
from urllib.parse import unquote
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parent.parent;E=ROOT/'apps/windows/evidence/0.7.0-alpha.2'
files=[ROOT/'README.md',*sorted((ROOT/'docs').glob('*.md'))];texts={p.relative_to(ROOT).as_posix():p.read_text('utf-8') for p in files}
ids=re.findall(r'^\| ((?:D|E)\d\d) \|',texts['docs/开发缺口台账.md'],re.M)
assert len(ids)==len(set(ids))==28 and set(ids)=={f'D{i:02}' for i in range(1,22)}|{f'E{i:02}' for i in range(1,8)}
manual=re.findall(r'^\| (MAN-[A-Z]+-\d\d) \|',texts['docs/人工验收清单.md'],re.M);assert len(manual)==len(set(manual))==71
row=next(x for x in texts['docs/人工验收清单.md'].splitlines() if x.startswith('| MAN-AI-07 |'));assert row.endswith('| 待实测 |') and '≥ 27' in row and '≤ 1' in row
links=0
for name,text in texts.items():
 for link in re.findall(r'\]\(([^)]+)\)',text):
  if re.match(r'^(https?://|#|mailto:)',link):continue
  assert ((ROOT/name).parent/unquote(link.split('#',1)[0].strip('<>'))).resolve().exists(),(name,link)
  links+=1
load=lambda p:json.loads(p.read_text('utf-8'));release=load(E/'release.json');negative=load(E/'release-negative.json');assert release['passed'] and negative['passed'] and release['verifier_sha256']==negative['verifier_sha256']
record=texts['docs/0.7B实施与验收记录.md'];assert '首版未结项' in record and '待验' in record
for a in release['artifacts']:assert a['sha256'] in record
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'passed':True,'at':datetime.now(timezone.utc).isoformat(),'local_links':links,'development_ids':21,'external_ids':7,'manual_ids':71,'real_wake_tested':False,'page_updated':False,'release_sha256':sha(E/'release.json'),'documents':{name:sha(ROOT/name) for name in texts}}
(E/'documentation-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8');print(json.dumps({k:v for k,v in report.items() if k!='documents'}))

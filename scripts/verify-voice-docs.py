"""Check current voice delivery links, permanent IDs, release hashes and pending real tests."""
import hashlib,json,re
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parent.parent
V='0.7.0-alpha.1'; E=ROOT/'foundation/evidence'/V
files=[ROOT/'README.md',*sorted((ROOT/'docs').glob('*.md'))]
texts={p.relative_to(ROOT).as_posix():p.read_text('utf-8') for p in files}
ids=re.findall(r'^\| ((?:D|E)\d\d) \|',texts['docs/开发缺口台账.md'],re.M)
assert len(ids)==len(set(ids))==28
assert set(ids)=={f'D{i:02}' for i in range(1,22)}|{f'E{i:02}' for i in range(1,8)}
manual=re.findall(r'^\| (MAN-[A-Z]+-\d\d) \|',texts['docs/人工验收清单.md'],re.M)
assert len(manual)==len(set(manual))==71
for name in ['MAN-AI-02','MAN-AI-04','MAN-AI-05','MAN-AI-06']:
 row=next(l for l in texts['docs/人工验收清单.md'].splitlines() if l.startswith('| '+name+' |'))
 assert row.endswith('| 待实测 |'),name
assert next(l for l in texts['docs/人工验收清单.md'].splitlines() if l.startswith('| MAN-AI-07 |')).endswith('| 待功能后实测 |')
links=[]
for name,text in texts.items():
 for link in re.findall(r'\]\(([^)]+)\)',text):
  if re.match(r'^(?:https?://|#|mailto:)',link):continue
  p=((ROOT/name).parent/unquote(link.split('#',1)[0].strip('<>'))).resolve()
  assert p.exists(),(name,link)
  links.append({'document':name,'target':str(p.relative_to(ROOT))})
release=json.loads((E/'release.json').read_text('utf-8'));assert release['passed']
negative=json.loads((E/'release-negative.json').read_text('utf-8'))
assert negative['passed'] and len(negative['checks'])==18 and negative['real_evidence_unchanged'] and negative['unmodified_read_only_baseline_passed']
assert negative['verifier_sha256']==release['verifier_sha256']==hashlib.sha256((ROOT/'scripts/verify-release.py').read_bytes()).hexdigest()
record=texts['docs/0.7A实施与验收记录.md']
for a in release['artifacts']:assert a['sha256'] in record and Path(a['file']).name in record
assert '仍未评分' in record and 'page_read_forbidden' in record and '第一版未结项' in record
assert '0.7B' in texts['README.md'] and V in texts['README.md']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':V,'at':datetime.now(timezone.utc).isoformat(),'passed':True,'development_ids':21,'external_condition_ids':7,'manual_ids':71,'local_links_checked':len(links),'page_updated':False,'page_reason':'Previously page_read_forbidden; no write or bypass attempted.','real_asr_scored':False,'documents':{n:sha(ROOT/n) for n in texts},'release_sha256':sha(E/'release.json'),'release_negative_sha256':sha(E/'release-negative.json'),'verifier_sha256':sha(Path(__file__))}
(E/'documentation-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='documents'},ensure_ascii=False))

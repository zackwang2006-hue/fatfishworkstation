"""Verify current local delivery links, IDs and claims without rewriting historical evidence."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parent.parent
VERSION='0.6.0-alpha.4'
names=['README.md','docs/未完成事项.md','docs/开发缺口台账.md','docs/人工验收清单.md','docs/下一批执行方案.md','docs/Agent与模型执行方案.md','docs/开发版使用说明.md','docs/整体联调交付记录.md','docs/整体联调运行说明.md','docs/0.6D能力矩阵.md','docs/0.7A语音输入执行方案.md','docs/人格与记忆社区研究.md','docs/0.6D整体联调执行方案.md','docs/服务器模型与聊天运行说明.md']
texts={name:(ROOT/name).read_text('utf-8') for name in names}
gap_ids=re.findall(r'^\| ((?:D|E)\d\d) \|',texts['docs/开发缺口台账.md'],re.M)
assert len(gap_ids)==len(set(gap_ids))==28
assert set(gap_ids)=={f'D{i:02}' for i in range(1,22)}|{f'E{i:02}' for i in range(1,8)}
manual=re.findall(r'^\| (MAN-[A-Z]+-\d\d) \|',texts['docs/人工验收清单.md'],re.M)
assert len(manual)==len(set(manual))==71
for key in ['MAN-AI-04','MAN-AI-05']:
    row=next(l for l in texts['docs/人工验收清单.md'].splitlines() if l.startswith('| '+key+' |'))
    assert row.endswith('| 待实测 |')
links=[]
for name,text in texts.items():
    for link in re.findall(r'\]\(([^)]+)\)',text):
        if re.match(r'^(?:https?://|#|mailto:)',link):continue
        target=unquote(link.split('#',1)[0].strip('<>'))
        path=((ROOT/name).parent/target).resolve()
        assert path.exists(),(name,link)
        links.append({'document':name,'target':str(path.relative_to(ROOT))})
record=texts['docs/整体联调交付记录.md']
assert '仍未评分' in record and 'page_read_forbidden' in record and '0.6D' in record
release=json.loads((ROOT/'foundation/evidence'/VERSION/'release.json').read_text('utf-8'))
assert release['passed']
for a in release['artifacts']:assert a['sha256'] in record and Path(a['file']).name in record
report={'version':VERSION,'at':datetime.now(timezone.utc).isoformat(),'passed':True,'development_ids':21,'external_condition_ids':7,'manual_ids':71,'local_links_checked':len(links),'page_updated':False,'page_reason':'Previously page_read_forbidden; no Page write attempted or old revision reused.','documents':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names},'release_sha256':hashlib.sha256((ROOT/'foundation/evidence'/VERSION/'release.json').read_bytes()).hexdigest()}
(ROOT/'foundation/evidence'/VERSION/'documentation-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['documents']},ensure_ascii=False))

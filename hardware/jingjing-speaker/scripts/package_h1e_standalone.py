"""Deliver the already frozen H1E PCB files without waiting for the H6 shell.

No CAD execution or mutation. Refuse overwrites; verify frozen inputs, every ZIP
member's CRC/SHA and source stability before publishing the archive.
"""
from pathlib import Path
import hashlib,json,zipfile,datetime
R=Path(__file__).resolve().parents[1]
M=R/'verification/h1e/H1E-delivery-manifest.json'
F=R/'verification/h6/manufacturing/final-review-manifest.json'
OUT=R/'deliverables/Jingjing-H1E-PCB-Review-20261206.zip'
P=OUT.with_suffix('.partial.zip')
REPORT=R/'verification/H1E-standalone-delivery.json'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def safe(rel):
 p=Path(rel)
 assert not p.is_absolute() and not p.drive and '..'not in p.parts
 p=(R/p).resolve();assert p.is_relative_to(R.resolve()) and p.is_file()
 return p
assert sha(M)=='47e3c5b94fc5ab0241b8da1d9430b497182110533e164a71676b595060b5ce01'
assert sha(F)=='c8f2c370665e7685cc771240638898af6989e995454746fa1d0b4ce96dceedf3'
native=json.loads(M.read_text('utf8'));mfg=json.loads(F.read_text('utf8'))
assert len(native['files'])==290 and native['native_files']==40
files={M.resolve(),F.resolve(),Path(__file__).resolve()}
for row in native['files']+mfg['sources']:
 p=safe(row['path']);assert sha(p)==row['sha256'],row['path'];files.add(p)
for rel in ['requirements/h1e-current-review.md','verification/h6/manufacturing/final-review.md']:
 files.add(safe(rel))
rows=[{'path':p.relative_to(R.resolve()).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)}for p in sorted(files)]
start='''鲸鲸 H1E PCB 独立审阅包（2026-12-06）

打开 ecad/Jingjing-Speaker-H1E/Jingjing-Speaker-H1E.eprj3，需保留同目录全部40个原生文件。
先读 requirements/h1e-current-review.md 和 verification/h6/manufacturing/final-review.md。

四板原生工程已保存重开、PCB DRC为0。本批钢网、阻焊和CAM连通检查的实际范围见冻结报告。
真实软件导出在 verification/h1e/cam/native-final-v4；规范化制造候选在 normalized-final-v4。
两者不是同一文件：NPTH中1µm闪点和区域零长段只在有白名单记录的派生CAM中处理，不声称软件导出器已修复。
三条原理图ATTRMATCHCODE警告保留，未以假料号清警告。

本包为PCB工程/制造文件审阅交付，不含H6最终角色外壳；机械部分正在单独收口。
叠层/阻抗、填盖孔、钢网、拼板及贴装工艺仍待厂家确认。未下单，未把功耗、温升、音质、语音或实样当作已测通过。
归档中的MANIFEST.sha256.json列出每个原文件。外部verification/H1E-standalone-delivery.json还验证ZIP内每个成员，包括生成清单本身。
'''.encode('utf8')
manifest={'status':'FROZEN_PCB_REVIEW_FILES_NOT_FACTORY_OR_PHYSICAL_RELEASE','native_files':40,
 'H1E_manifest_sha256':sha(M),'manufacturing_manifest_sha256':sha(F),'files':rows,
 'source_files':len(rows),'START_HERE_sha256':hashlib.sha256(start).hexdigest()}
mb=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf8')
expected={x['path']:(x['bytes'],x['sha256'])for x in rows}
expected['START_HERE.txt']=(len(start),hashlib.sha256(start).hexdigest())
expected['MANIFEST.sha256.json']=(len(mb),hashlib.sha256(mb).hexdigest())
for p in [OUT,P,REPORT]:assert not p.exists(),f'Refuse overwrite: {p}'
with zipfile.ZipFile(P,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
 z.writestr('START_HERE.txt',start);z.writestr('MANIFEST.sha256.json',mb)
 for row in rows:z.write(R/row['path'],row['path'])
verified=[]
with zipfile.ZipFile(P)as z:
 assert z.testzip()is None
 assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(expected)
 for name,(size,digest)in expected.items():
  data=z.read(name);assert len(data)==size and hashlib.sha256(data).hexdigest()==digest,name
  verified.append({'path':name,'bytes':size,'sha256':digest})
for row in rows:assert sha(R/row['path'])==row['sha256'],row['path']
record={'status':'ZIP_CRC_AND_EVERY_MEMBER_SHA_VERIFIED','archive':OUT.relative_to(R).as_posix(),
 'bytes':P.stat().st_size,'sha256':sha(P),'verified_source_files':len(rows),'zip_members':len(verified),
 'native_project':native['native_project'],'native_files':40,'PCB_DRC':native['pcb_drc'],
 'verified_members':verified,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'limits':['PCB-only review package. H6 mechanical final assembly is not included or claimed complete.',
 'Manufacturer process approval, physical power/thermal/acoustic/RF/voice tests and schematic warnings remain as stated in the frozen H1E report.']}
P.rename(OUT)
REPORT.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n','utf8')
print(json.dumps({k:v for k,v in record.items()if k!='verified_members'},ensure_ascii=False,indent=2))

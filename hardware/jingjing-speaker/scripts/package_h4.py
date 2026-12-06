"""Freeze H4 review candidate, keep historical outputs and verify every ZIP member."""
from pathlib import Path
import hashlib,json,zipfile
R=Path(__file__).resolve().parents[1];M=R/'mechanical/H4-slim';D=R/'deliverables'
out=D/'Jingjing-H4-Slim-Review-20261206.zip'
if out.exists():raise SystemExit('Refuse to overwrite a historical archive')
files=[];historical_binaries=[]
for folder in [M,R/'ecad/Jingjing-Speaker-H1C',R/'verification/h1c',R/'verification/h4-slim',R/'sources']:
 for p in folder.rglob('*'):
  if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.blend1','.tmp'] and p != M/'artifact-manifest.json':
   if p.suffix in ['.blend','.glb'] and any(part.lower().startswith('history') for part in p.parts):
    historical_binaries.append({'path':p.relative_to(R).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'status':'Preserved in workspace; ZIP includes failure evidence and final editable model.'});continue
   files.append(p)
for p in (R/'requirements').glob('h1c*'):files.append(p)
for p in (R/'requirements').glob('h4*'):files.append(p)
for n in ['acceptance-matrix.json','h1-bom.json','h1-current-baseline.md']:files.append(R/'requirements'/n)
for n in ['PROVENANCE.md','tegnike-LICENSE-CC-BY-NC-SA-4.0.txt','tegnike-README.zh-CN.md','download-manifest.json']:files.append(R/'mechanical/source'/n)
files.extend([Path(__file__).resolve(),R/'README.md'])
# Include the frozen native captures and source documents referenced by the
# electrical delivery manifest, not merely a report pointing outside the ZIP.
native_manifest=json.loads((R/'verification/h1c/H1C-delivery-manifest.json').read_text(encoding='utf-8-sig'))
for row in native_manifest['files']:
 p=(R/row['path']).resolve();assert R.resolve() in p.parents and p.is_file()
 if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise RuntimeError('Electrical freeze changed: '+row['path'])
 files.append(p)
skin_root=M/'skin';skin_delivery=json.loads((skin_root/'delivery-manifest.json').read_text(encoding='utf-8-sig'))
for row in skin_delivery['current_files']:
 p=skin_root/row['path']
 if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise RuntimeError('Visual freeze changed: '+row['path'])
files=sorted(set(files));rows=[]
for p in files:
 b=p.read_bytes();rows.append({'path':p.relative_to(R).as_posix(),'size':len(b),'sha256':hashlib.sha256(b).hexdigest()})
manifest={'status':'REVIEW_CANDIDATE_NOT_PCBA_OR_COMPLETE_SHELL_RELEASE','scope':'Native four-board H1C compact layout, actual H4 internal CAD, curved cover, source character visual assembly, independent checks and preserved failures. Boards remain unrouted; unresolved manufacturing/physical tests are explicit.','file_count':len(rows),'total_bytes':sum(x['size'] for x in rows),'historical_binaries_preserved_in_workspace':historical_binaries,'files':rows}
(M/'artifact-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
start='''鲸鲸 H4 薄背壳审阅候选 2026-12-06

先读 mechanical/H4-slim/README.md 与 verification/h4-slim/README.md。
ecad/Jingjing-Speaker-H1C 是本轮真实紧凑四板原生工程；已经布置器件，但未布线、未通过制造放行。
mechanical/H4-slim 包含曲面后盖、内框、支架、匹配紧固件、实体FFC和角色装配预览。
角色源授权/署名见 mechanical/source。完整角色动画网格尚未转换为全部闭合可制造壳体。
独立几何检查不能代替实际音质、温升、射频、插拔、承载和稳定性测试；未完成项在报告中保留。
全量从原始角色重建还依赖工作区 H1R3e 源文件与工具环境；本包包含本轮可编辑结果及生成代码。
'''
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 z.writestr('START_HERE.txt',start);z.write(M/'artifact-manifest.json','artifact-manifest.json')
 for p,row in zip(files,rows):
  b=p.read_bytes()
  if hashlib.sha256(b).hexdigest()!=row['sha256']:raise RuntimeError('Input changed during packaging: '+str(p))
  z.writestr(row['path'],b)
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 for row in rows:
  b=z.read(row['path']);assert len(b)==row['size'] and hashlib.sha256(b).hexdigest()==row['sha256']
report={'status':'ZIP_CRC_AND_ALL_MEMBER_SHA_VERIFIED','archive':str(out),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'verified_files':len(rows),'manufacturing_release':False}
(R/'verification/H4-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report))

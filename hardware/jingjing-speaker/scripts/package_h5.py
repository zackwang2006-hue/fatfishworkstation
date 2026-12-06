"""Freeze a new H5 review package; never overwrite prior releases or conceal gaps."""
from pathlib import Path
import hashlib,json,zipfile
R=Path(__file__).resolve().parents[1];M=R/'mechanical/H5-body';D=R/'deliverables'
out=D/'Jingjing-H5-Integrated-Review-20261206.zip'
if out.exists():raise SystemExit('Refuse to overwrite a historical archive')
partial=out.with_suffix('.partial.zip')
if partial.exists():raise SystemExit('Preserved incomplete archive exists; inspect and archive it before retrying')
files=[];history=[]
for folder in [M,R/'ecad/Jingjing-Speaker-H1D',R/'verification/h1d',R/'verification/h5',R/'sources']:
 assert folder.is_dir(),folder
 for p in folder.rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts or p.suffix in ['.blend1','.tmp'] or p==M/'artifact-manifest.json':continue
  if p.suffix in ['.blend','.glb'] and any(x.lower().startswith('history') for x in p.parts):
   history.append(dict(path=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),status='Preserved in workspace; compact failure evidence is included.'));continue
  files.append(p)
for pattern in ['h1d*','h5*']:
 files.extend(p for p in (R/'requirements').glob(pattern) if p.is_file())
# Read-only geometry inputs used by the retained H5 generation scripts.
# Keep their original paths so opening the review files needs no historical ZIP extraction.
for rel in ['mechanical/H4-slim/skin/input','mechanical/H4-slim/support','mechanical/H4-slim/cover-hardware']:
 files.extend(p for p in (R/rel).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
files.extend(p for p in (R/'mechanical/H4-slim/skin/evidence').glob('*') if p.is_file() and p.suffix in ['.json','.npz'])
for rel in ['mechanical/H4-slim/skin/assemble_H4.py','mechanical/H4-slim/cover-hardware-report.json','mechanical/H4-slim/skin/output/SKIN_H4_curved_perforated_cover_with_duct.stl','mechanical/H4-slim/skin/output/SKIN_H4_fixed_curved_lip_with_seats.stl','mechanical/H1R3-face/output/Jingjing_H1R3e_face_candidate.blend']:
 files.append(R/rel)
for n in ['acceptance-matrix.json','h1-bom.json','h1-current-baseline.md','h1c-harness-spec.json']:
 files.append(R/'requirements'/n)
for n in ['PROVENANCE.md','tegnike-LICENSE-CC-BY-NC-SA-4.0.txt','tegnike-README.zh-CN.md','download-manifest.json']:
 files.append(R/'mechanical/source'/n)
files.extend([Path(__file__).resolve(),R/'README.md',R/'verification/H4-delivery.json'])
# Both teams freeze before packaging; a rolling capture is insufficient.
native=json.loads((R/'verification/h1d/H1D-delivery-manifest.json').read_text(encoding='utf-8-sig'))
for row in native['files']:
 p=(R/row['path']).resolve();assert p.is_relative_to(R.resolve()) and p.is_file()
 assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],('Native freeze changed',row['path'])
 files.append(p)
skin=M/'skin';delivery=json.loads((skin/'delivery-manifest.json').read_text(encoding='utf-8-sig'))
for row in delivery['current_files']:
 p=skin/row['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],('Skin freeze changed',row['path'])
files=sorted(set(p.resolve() for p in files));rows=[]
for p in files:
 b=p.read_bytes();rows.append(dict(path=p.relative_to(R.resolve()).as_posix(),size=len(b),sha256=hashlib.sha256(b).hexdigest()))
manifest=dict(status='REVIEW_CANDIDATE_NOT_FACTORY_RELEASE',scope='Editable native H1D, H5 actual mechanical parts, explicit envelopes, routed harnesses, source-character review assembly, independent acceptance matrix and retained failure evidence. Read current reports for routing/manufacturing and remaining decorative-shell scope.',files=rows,file_count=len(rows),total_bytes=sum(r['size'] for r in rows),historical_binaries_preserved_in_workspace=history)
(M/'artifact-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
start='''鲸鲸 H5 整合审阅候选 2026-12-06

先读 mechanical/H5-body/README.md、verification/h5/README.md 和 requirements/h5-acceptance-matrix.json。
ecad/Jingjing-Speaker-H1D 为四板可编辑原生工程。布线/规则/制造文件的实际完成情况以该版独立验收记录为准。
mechanical/H5-body 为本轮实体机构、线束、闭壳分件和角色装配，构造参考/元件包络不能重复计质量。
完整角色的装饰头发、衣边等是否已成为可打印零件，请看覆盖清单；局部闭壳不等于全角色制造放行。
实际音质、温升、射频、插拔、承载和稳定性尚需样机验证；没有实体测试就不标已通过。
角色来源、署名和CC BY-NC-SA4.0见 mechanical/source，不授予额外商业许可。
旧H4/H1C完整档案保留在工作区，本包保留其交付哈希并包含本轮失败证据。
包内少量H4和H1R3e文件是按原路径保留的只读生成输入；当前成果以H5及H1D目录为准。生成仍需独立安装相应CAD/Blender/Python运行环境，包内不附安装程序。
'''
D.mkdir(exist_ok=True)
with zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 z.writestr('START_HERE.txt',start);z.write(M/'artifact-manifest.json','artifact-manifest.json')
 for p,row in zip(files,rows):
  b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==row['sha256'],('Input changed during packaging',str(p));z.writestr(row['path'],b)
with zipfile.ZipFile(partial) as z:
 assert z.testzip() is None
 for row in rows:
  b=z.read(row['path']);assert len(b)==row['size'] and hashlib.sha256(b).hexdigest()==row['sha256']
assert not out.exists(),'A release appeared during packaging; preserve both files for review'
partial.rename(out)
report=dict(status='ZIP_CRC_AND_ALL_MEMBER_SHA_VERIFIED',archive=str(out),bytes=out.stat().st_size,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),verified_files=len(rows),manufacturing_release=False)
(R/'verification/H5-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report))

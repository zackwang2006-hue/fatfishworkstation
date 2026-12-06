"""Package a reviewable H3I candidate without overwriting historical deliveries."""
from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parents[1];MECH=ROOT/'mechanical/H3I-enclosure';VER=ROOT/'verification/h3i'
OUT=ROOT/'deliverables/Jingjing-H3I-Integration-Candidate-20261205.zip'
if OUT.exists():raise SystemExit('Refusing to overwrite an existing delivery archive')
files=[]; historical_binary_files=[]
for folder in [MECH,VER,ROOT/'ecad/Jingjing-Speaker-H1']:
 for p in folder.rglob('*'):
  if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.blend1','.tmp'] and p != MECH/'artifact-manifest.json':
   if p.suffix in ['.blend','.glb'] and 'skin' in p.parts and 'output-delivery' not in p.parts:
    historical_binary_files.append({'workspace_path':str(p),'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'reason':'Historical failed/superseded binary remains intact in workspace; package contains its reports and the current I3 editable model.'})
   else:files.append(p)
for n in ['PROVENANCE.md','tegnike-LICENSE-CC-BY-NC-SA-4.0.txt','tegnike-README.zh-CN.md','download-manifest.json']:
 files.append(ROOT/'mechanical/source'/n)
for n in ['h1-current-baseline.md','acceptance-matrix.json','h1-bom.json']:
 files.append(ROOT/'requirements'/n)
files.append(Path(__file__).resolve())
rows=[]
for p in sorted(set(files)):
 b=p.read_bytes();rows.append({'path':p.relative_to(ROOT).as_posix(),'size':len(b),'sha256':hashlib.sha256(b).hexdigest()})
manifest={'status':'INTEGRATION_CANDIDATE_NOT_PRINT_OR_PCBA_RELEASE','cad_report_sha256':hashlib.sha256((MECH/'cad-report.json').read_bytes()).hexdigest(),'scope':'Editable current H3I character/structure, traces, source attribution and unchanged unrouted H1 native PCB. Prior H1R3 source remains a regeneration dependency in the workspace.','file_count':len(rows),'total_uncompressed_bytes':sum(x['size'] for x in rows),'historical_binaries_preserved_in_workspace':historical_binary_files,'files':rows}
(MECH/'artifact-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
readme='''鲸鲸 H3I 结构配套候选（未投产放行）\n\n先阅读 mechanical/H3I-enclosure/README.md 及 verification/h3i/README.md。\n包含真实配对孔、背盖开孔、内部载体、S3支架、人物装配、独立失败/通过证据。\n排线、全器件布局、麦声路、闭壳/装拆、声热和稳定性仍有明确未完成项。\necad/Jingjing-Speaker-H1 为未修改的H1原生工程，仍未布线，不能发厂。\n角色源许可和署名见 mechanical/source。现人物文件可编辑；全量算法重建仍依赖工作区已有H1R3e源。\n'''
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 z.writestr('START_HERE.txt',readme)
 z.write(MECH/'artifact-manifest.json','artifact-manifest.json')
 for p,row in zip(sorted(set(files)),rows):
  b=p.read_bytes()
  if hashlib.sha256(b).hexdigest()!=row['sha256']:raise RuntimeError('Input changed during packaging: '+str(p))
  z.writestr(row['path'],b)
with zipfile.ZipFile(OUT) as z:
 assert z.testzip() is None
 for row in rows:
  b=z.read(row['path']);assert len(b)==row['size'] and hashlib.sha256(b).hexdigest()==row['sha256']
result={'status':'ARCHIVE_CRC_AND_EVERY_MEMBER_SHA_VERIFIED','archive':str(OUT),'bytes':OUT.stat().st_size,'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest(),'members_verified':len(rows),'manufacturing_release':False}
(ROOT/'verification/H3I-delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))

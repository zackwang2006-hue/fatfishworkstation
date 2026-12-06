"""Freeze all skin evidence, separately identify sole current review candidate."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'artifact-manifest.json'
primary=['output-delivery/Jingjing_H3I_I3_review_candidate.blend','output-delivery/Jingjing_H3I_I3_review_candidate.glb','output-delivery/SKIN_transition_I3_main_component.stl','preview-delivery/H3I_I3_front.png','preview-delivery/H3I_I3_rear.png','preview-delivery/H3I_I3_internal.png','evidence-delivery/I3-native-readback.json','evidence-delivery/I3-readback-meshes.json','evidence-delivery/I3-main-component-selection.json','README.md']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
rows=[]
for p in sorted(ROOT.rglob('*')):
 if not p.is_file() or p==OUT or '__pycache__' in p.parts:continue
 rel=p.relative_to(ROOT).as_posix()
 rows.append({'file':rel,'bytes':p.stat().st_size,'sha256':sha(p),'current_primary':rel in primary})
assert all(any(r['file']==f for r in rows) for f in primary)
report={'status':'I3_REVIEW_CANDIDATE_FROZEN_NOT_COMPLETE_PRINTABLE_HOUSING','current_primary_files':primary,'history_only_directories':['output','output-I2','output-final','preview','preview-I2','preview-final'],'file_count':len(rows),'bytes_total':sum(r['bytes'] for r in rows),'all_manifest_hashes_rechecked':False,'files':rows,'limits':['Bottom/source skin joins open; 14 unsecured fragments archived outside assembly.','Thick rear cover and compact PCB redesign remain pending.','Only saved-file and named geometric subsets pass; no manufacture, full PCB fit, acoustic/thermal or strength release.']}
assert all((ROOT/r['file']).stat().st_size==r['bytes'] and sha(ROOT/r['file'])==r['sha256'] for r in rows)
report['all_manifest_hashes_rechecked']=True
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'file_count':len(rows),'bytes_total':report['bytes_total'],'manifest_sha256':sha(OUT),'current_primary':[r for r in rows if r['current_primary']]},ensure_ascii=False,indent=2))

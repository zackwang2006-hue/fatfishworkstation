from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent;THERMAL=PROJ/'mechanical/H10-thermal-edge'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
out=ROOT/'delivery-manifest.json';index=ROOT/'current-selection.json';assert not out.exists() and not index.exists()
c=read(ROOT/'coupon-manifest.json');t=read(PROJ/'verification/h10/mechanical/thermal-R1-bounded-review.json')
assert not t['all_sampled_view_depths_unchanged']
current_step=PROJ/'mechanical/H9-hidden-reinforcement/output/H9_current_engineering_assembly.step'
current_p04=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'
assert sha(current_step)=='1e1014392d7403c504eec686260f1afa4891fd4dc0753c3688bd9f822cfdf7b3'
assert sha(current_p04)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
idx={'status':'H10_COUPON_DELIVERED_THERMAL_CANDIDATE_NOT_PROMOTED','source_path_base':'project-relative','current_engineering_STEP_unchanged':rec(current_step),'current_P04_unchanged':rec(current_p04),'new_current_character_parts':[],'coupon_not_full_part':[rec(ROOT/'output/C21_R3_AF4p2_post_and_root.step'),rec(ROOT/'output/C21_R3_AF4p2_post_and_root.stl')],'thermal_review_only':rec(THERMAL/'output/H10_P04_hidden_thermal_lip_R1_candidate.stl'),'reason_not_promoted':'Actual P04 rear+20deg view has452/4096 depth changes. Existing channel stays free, but visible-surface protection is not established.','open_items':['Actual material, slicing/support, wash/cure and trial measurements','C21 fixture boundary is not the full carrier load path','Thermal terminal feature printability and any locally visible redesign require further review']}
index.write_text(json.dumps(idx,indent=2),encoding='utf-8')
bindings={current_step,current_p04,PROJ/'mechanical/H9-hidden-reinforcement/current-assembly-manifest.json',PROJ/'mechanical/H9-hidden-reinforcement/delivery-manifest.json',PROJ/'mechanical/H9-hidden-reinforcement/sources/official-process-sources.json',PROJ/'mechanical/H9-hidden-reinforcement/PROCESS-NOTES.md',PROJ/'mechanical/H8-print-prep/part-inspection-plan.json',PROJ/'mechanical/H8-print-prep/thin-feature-review/upper_thermal_relief_edges.json'}
bindings.add(PROJ/c['source']['path']);bindings.add(PROJ/c['actual_nut']['source']['path'])
vis=read(THERMAL/'evidence/thermal-visibility-and-roof.json')
for r in vis['sources']:
 p=PROJ/r['path'];assert sha(p)==r['sha256'];bindings.add(p)
for r in t['source_bindings']:
 p=PROJ/r['path'];assert sha(p)==r['sha256']
 if not str(p).startswith(str(THERMAL)):bindings.add(p)
for r in t['continuous_side_air_routes']:bindings.add(PROJ/r['source']['path'])
bindings.add(PROJ/'mechanical/H6-body/joints/construction/cover-thermal-side-relief/two_vent_underside_negative.stl')
sourcedoc=read(PROJ/'mechanical/H9-hidden-reinforcement/sources/official-process-sources.json')
for s in sourcedoc['sources']:
 p=PROJ/'mechanical/H9-hidden-reinforcement/sources'/s['path'];assert sha(p)==s['sha256'];bindings.add(p)
files=[]
for directory in [ROOT,THERMAL,PROJ/'verification/h10/mechanical']:
 for p in sorted(directory.rglob('*')):
  if not p.is_file() or p==out or '__pycache__' in p.parts:continue
  role='author_evidence_or_process'
  if p.parent==ROOT/'output':role='local_test_coupon_not_full_part'
  if p.parent==THERMAL/'output':role='review_only_not_promoted'
  if 'construction' in p.parts:role='construction_reference_not_print_list'
  if 'history' in p.parts:role='superseded_analysis_preserved'
  files.append({**rec(p),'role':role})
r={'status':'FROZEN_H10_LOCAL_COUPON_AND_THERMAL_REVIEW_WITH_OPEN_ISSUES','source_path_base':'project-relative','file_path_base':'project-relative','files':files,'source_bindings':[rec(p) for p in sorted(bindings)],'current_selection':rec(index),'notes':['Only C21 is a new test article. Thermal candidate is not current P04.','No H6/H6T/H7/H8/H9 source changed; no current engineering assembly replacement was needed.','C21 exact source domain and nonrepresentative fixture domain are explicitly separated.','Measurement template is empty; geometric validity is not SLA/torque/creep/temperature approval.']}
out.write_text(json.dumps(r,indent=2),encoding='utf-8')
for f in r['files']+r['source_bindings']:assert sha(PROJ/f['path'])==f['sha256'],f['path']
print(json.dumps({'manifest':rec(out),'files':len(files),'bytes':sum(f['bytes'] for f in files),'sources':len(bindings)},indent=2))

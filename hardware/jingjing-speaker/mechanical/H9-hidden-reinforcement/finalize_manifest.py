"""Freeze this bounded H9 component; no source or historical file is rewritten."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
def rec(p):return {'path':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
manifest=ROOT/'delivery-manifest.json';index=ROOT/'current-index.json'
assert not manifest.exists() and not index.exists(),'Refuse overwrite frozen manifest/index'
assembly=read(ROOT/'current-assembly-manifest.json');local=read(PROJ/'verification/h9/mechanical/R3-local-geometry-review.json')
assert assembly['entity_count']==313 and assembly['H9_override_count']==1
assert local['status']=='LOCAL_NOMINAL_GEOMETRY_PASS_NOT_MANUFACTURING_OR_STRENGTH_RELEASE'
step=ROOT/'output/H9_E01_slot_terminal_relief_R3_candidate.step';stl=step.with_suffix('.stl')
bindpaths={PROJ/'mechanical/H8-engineering-assembly/current-assembly-manifest.json',PROJ/'mechanical/H8-engineering-assembly/H8_current_engineering_assembly.step',PROJ/'mechanical/H8-print-prep/delivery-manifest.json',PROJ/'mechanical/H8-print-prep/part-inspection-plan.json',PROJ/'mechanical/H8-print-prep/thin-feature-action-plan.json'}
for p in assembly['parts']:
 r=p['H8_source'];path=PROJ/r['path_from_project_root'];assert sha(path)==r['sha256'];bindpaths.add(path)
for r in assembly['engineering_reports']:
 path=PROJ/r['path_from_project_root'];assert sha(path)==r['sha256'];bindpaths.add(path)
arts=[]
for r in local['visible_13_sources_unchanged']:
 path=PROJ/r['path_from_project_root'];assert sha(path)==r['sha256'];bindpaths.add(path);arts.append({'id':r['id'],**rec(path)})
for p in [PROJ/'mechanical/H8-print-prep/thin-feature-review/upper_thermal_relief_edges.json',PROJ/'mechanical/H8-print-prep/thin-feature-review/upper_torso_load_post.json',PROJ/'mechanical/H6-body/joints/construction/cover-thermal-side-relief/two_vent_underside_negative.stl']:
 assert p.exists();bindpaths.add(p)
idx={'status':'CURRENT_INTERNAL_ENGINEERING_CANDIDATE_PHYSICAL_VALIDATION_OPEN','source_path_base':'project-relative','current_E01':[rec(step),rec(stl)],'current_engineering_STEP':rec(ROOT/'output/H9_current_engineering_assembly.step'),'current_assembly_manifest':rec(ROOT/'current-assembly-manifest.json'),'inherited_visible_parts':arts,'visible_meshes_modified_count':0,'tail_current':next(x for x in arts if x['id']=='P04'),'rejected_never_install':[{'label':'R1 four ribs','report':rec(ROOT/'evidence/post-candidate-author.json'),'reason':'Skirt/front torso material collision'},{'label':'R2 two inboard ribs','report':rec(ROOT/'evidence/post-R2-contact-location.json'),'reason':'Front torso1.094684mm3 material collision at Z164..164.5'},{'label':'thermal underside pad','report':rec(ROOT/'evidence/thermal-edge-constraint.json'),'reason':'Consumes0.288mm3 of protected air volume'}],'current_change':'Only pure terminal-wedge subtraction on E01. No R1/R2 additions, no P04 thermal pad.','open_conditions':['Physical material/SKU, print orientation and support approval','Roof-under-support/overhang evaluation after wedge subtraction','Low-torque fit, crack/creep/strength validation','P04 thermal-edge printability and channel preservation','Thermal and voice performance tests']}
index.write_text(json.dumps(idx,ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for p in sorted(ROOT.rglob('*')):
 if not p.is_file() or '__pycache__' in p.parts or p==manifest:continue
 role='author_or_process_evidence'
 if p in [step,stl,ROOT/'output/H9_current_engineering_assembly.step']:role='current_engineering_candidate'
 elif 'construction' in p.parts:role='construction_or_failure_evidence_not_print_list'
 elif 'failed-candidates' in p.parts or 'history' in p.parts:role='rejected_history_not_current'
 elif p.parent==ROOT/'output':role='rejected_candidate_not_current'
 files.append({**rec(p),'role':role})
for p in sorted((PROJ/'verification/h9/mechanical').glob('*.json')):
 files.append({**rec(p),'role':'author_local_verification'})
sources=[rec(p) for p in sorted(bindpaths)]
r={'status':'FROZEN_H9_INTERNAL_CANDIDATE_WITH_OPEN_PRODUCT_ISSUES','source_path_base':'project-relative','file_path_base':'project-relative','files':files,'source_bindings':sources,'current_index':rec(index),'current_E01':[rec(step),rec(stl)],'all_sources_readonly_and_sha_verified':True,'notes':['files includes rejected evidence; current-index is the sole assembly selection. Never glob output/construction into an assembly.','Old H8/H6/H6T sources remain unchanged. Source geometry and old big assemblies are indexed rather than copied into this component.','Root independently packages and records its separate mechanical-independent review; this author manifest does not impersonate independent approval.','R30.819mm local section is not global thickness, printing tolerance, structural or acoustic release.']}
manifest.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
for x in files+sources:assert sha(PROJ/x['path'])==x['sha256'],x['path']
print(json.dumps({'manifest':rec(manifest),'index':rec(index),'file_count':len(files),'file_bytes':sum(x['bytes'] for x in files),'readonly_bindings':len(sources)},indent=2))

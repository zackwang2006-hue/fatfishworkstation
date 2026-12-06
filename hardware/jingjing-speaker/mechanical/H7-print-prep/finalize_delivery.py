"""Freeze the bounded print-preparation payload; references old role parts read-only."""
from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
parts=load(ROOT/'coupon-manifest.json')['parts']+load(ROOT/'coupon-addendum-manifest.json')['parts']
plan=load(ROOT/'process-plan-19-parts.json')
for p in parts:
 for k in ['step','stl']:assert sha(ROOT/p[k]['path'])==p[k]['sha256'],p['id']
for p in plan['parts']:
 b=p['baseline'];assert sha(PROJ/b['path_from_project_root'])==b['sha256'],p['id']
preview=ROOT/'preview/H7_coupon_overview_current.png'
evidence={'status':'AUTHOR_VISUAL_CHECKED_ACTUAL_DEPTH_BUFFER_STL_PREVIEW','image':{'path':str(preview.relative_to(ROOT)).replace('\\','/'),'sha256':sha(preview)},'render_script':{'path':'render_depth_preview.py','sha256':sha(ROOT/'render_depth_preview.py')},'sources':[{'id':p['id'],**p['stl']} for p in parts],'limits':'Engineering preview only, no actual printing, no slicer support generation; no synthetic image or model geometry overpainting.'}
(ROOT/'evidence/preview-current.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
legacy=ROOT/'preview/H7_coupon_overview.png'
if legacy.exists():
 history=ROOT/'evidence/history';history.mkdir(exist_ok=True)
 target=history/'H7_coupon_overview_painter_artifact.png'
 assert legacy.resolve().is_relative_to(ROOT.resolve()) and target.resolve().is_relative_to(ROOT.resolve())
 if not target.exists():legacy.rename(target)
 (ROOT/'evidence/preview-history.json').write_text(json.dumps({'status':'RETIRED_PREVIEW_RENDERER_ARTIFACT_NOT_CAD_FAILURE','path':str(target.relative_to(ROOT)).replace('\\','/'),'sha256':sha(target),'reason':'Matplotlib painter ordering displayed inner/back triangles through front faces. Actual STEP/STL were unchanged; current preview uses depth buffering.'},indent=2),encoding='utf-8')
files=['parameters.json','build_coupons.py','build_addendum_coupons.py','coupon-manifest.json','coupon-addendum-manifest.json','measurement-template.json','measurement-addendum-template.json','build_process_plan.py','process-plan-19-parts.json','process-plan.md','process-sources.json','interface-map.json','known-risks-and-compensation-plan.json','print-trial-instructions.md','render_depth_preview.py','preview/H7_coupon_overview_current.png','evidence/preview-current.json','evidence/preview-history.json','finalize_delivery.py']
for p in parts:files += [p['step']['path'],p['stl']['path']]
assert len(set(files))==len(files)
current=[]
for f in files:
 p=ROOT/f;assert p.resolve().is_relative_to(ROOT.resolve()) and p.is_file()
 current.append({'path':f,'sha256':sha(p),'bytes':p.stat().st_size})
manifest={'status':'FROZEN_PRINT_PREPARATION_CANDIDATE_NOT_PRINTED','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'15 calibration coupons + 19-part process/paint/interface plan. NO frozen character or engineering geometry changes.','counts':{'coupon_parts':len(parts),'STEP':len(parts),'STL':len(parts),'feature_groups':sum(len(p['features']) for p in parts),'production_plastics_planned':19,'current_files':len(current)},'current_files':current,'readonly_baseline':[{'id':p['id'],'name':p['name_zh'],**p['baseline']} for p in plan['parts']],'role_geometry_changed':False,'global_scale_applied':False,'measured_results_present':False,'manufacturing_release':False,'independent_review_locations':['verification/h7/coupons-independent.json','verification/h7/coupons-addendum-independent.json','verification/h7/tolerance-budget-independent.json'],'history_not_current':[{'path':'evidence/history/H7_coupon_overview_painter_artifact.png','reason':'Renderer sorting artifact, not a printable part'},{'path':'render_coupon_preview.py','reason':'Superseded preview renderer; retained for evidence only'}],'limits':['Actual resin SKU/machine/layer/wash/cure remain undecided.','Clearances are calibration choices, not guaranteed fits.','C05 large pockets can lose antirotation; C13 .4 radial leaves 1.2 mm web.','No actual support/slice files, full-body tolerance compensation or new role-part manufacturing approval.','H6/H6T/H1E and old deliverables remain read-only.']}
(ROOT/'delivery-manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
print('FILES',len(current),'BYTES',sum(x['bytes'] for x in current),'FEATURES',manifest['counts']['feature_groups'])
print('MANIFEST_SHA',sha(ROOT/'delivery-manifest.json'))

"""Build H12 paperwork from frozen coupons. Never writes geometry or old files."""
from pathlib import Path
import copy, hashlib, json, urllib.request
from datetime import datetime, timezone
P=Path(__file__).resolve().parents[2]
R=Path(__file__).resolve().parent
V=P/'verification/h12/process'
R.mkdir(exist_ok=True);V.mkdir(parents=True,exist_ok=True)
def read(path):return json.loads((P/path).read_text(encoding='utf-8-sig'))
def ref(path,expected=None):
 p=P/path;b=p.read_bytes();h=hashlib.sha256(b).hexdigest()
 if expected:assert h==expected,(path,h,expected)
 return {'path':path,'sha256':h,'bytes':len(b)}
def save(path,data):
 p=P/path
 if p.exists():raise FileExistsError(p)
 p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
base='mechanical/H12-process-plan/'
old=read('mechanical/H9-calibration/calibration-plan.json')
oldblank=read('mechanical/H9-calibration/measurement-template.json')
legacy_ids=read('requirements/h6-acceptance-matrix.json')
source_paths=['mechanical/H9-calibration/calibration-plan.json','mechanical/H9-calibration/measurement-template.json','mechanical/H9-calibration/decision-input-template.json','mechanical/H9-calibration/evaluate_radial_fit.py','mechanical/H9-calibration/metal-and-instrument-checklist.json','mechanical/H9-calibration/README.md','requirements/h6-acceptance-matrix.json','requirements/h11-next-batch-plan.md','mechanical/H10-r3-coupon/C21-measurements-empty.json','mechanical/H10-r3-coupon/README.md','mechanical/H11-thermal-coupon/process-interface.json','mechanical/H11-thermal-coupon/C22-measurements-empty.json','mechanical/H11-thermal-coupon/README.md']
bindings={p:ref(p) for p in source_paths}
for s in old['source_bindings']:bindings[s['path']]=ref(s['path'],s['sha256'])
coupons=[]
for c in old['coupons']:
 n=copy.deepcopy(c)
 for f in n['files'].values():bindings[f['path']]=ref(f['path'],f['sha256'])
 n['record_form']='H9_88_feature_templates_preserved'
 n['trial_category']='fit_and_process_calibration' if c['coupon_id'] not in ['C10','C11','C12'] else 'seam_paint_or_thin_feature_process'
 n['acceptance_limit_status']='MATERIAL_RECIPE_AND_FUNCTION_SPECIFIC_NOT_SET'
 coupons.append(n)
for batch,cid in [('H10-r3-coupon','C21'),('H11-thermal-coupon','C22')]:
 path=f'mechanical/{batch}/coupon-manifest.json';src=read(path);bindings[path]=ref(path)
 files={Path(f['path']).suffix[1:]:f for f in src['files']}
 for f in files.values():bindings[f['path']]=ref(f['path'],f['sha256'])
 bindings[src['source']['path']]=ref(src['source']['path'],src['source']['sha256'])
 record_path=f'mechanical/{batch}/{cid}-measurements-empty.json'
 n={'coupon_id':cid,'name':'actual_R3_AF4p2_roof_and_support' if cid=='C21' else 'formal_P04_thermal_tip_and_airway','source_manifest':path,'files':files,'nominal_features':src['features'],'record_form':record_path,'trial_category':'local_capture_torque_creep_process' if cid=='C21' else 'original_thin_tip_and_channel_process','acceptance_limit_status':'MATERIAL_RECIPE_AND_FUNCTION_SPECIFIC_NOT_SET','nonrepresentative_fixture':src.get('nonrepresentative_region',src.get('nonrepresentative_fixture')),'world_to_coupon_matrix':src['world_to_coupon_matrix'],'test_boundary':src.get('test_boundary',src.get('limits'))}
 if cid=='C22':
  for point in read('mechanical/H11-thermal-coupon/process-interface.json')['measurement_points']:
   if point['id'] not in {f['id'] for f in n['nominal_features']}:n['nominal_features'].append({'type':'source_directional_witness_not_production_limit',**point})
 coupons.append(n)
assert [c['coupon_id'] for c in coupons]==[f'C{i:02}' for i in range(1,23)]
assert len(oldblank['specimens'])==60
catalog={'status':'SOURCE_CATALOG_ONLY_NO_NEW_GEOMETRY','source_path_base':'project-relative','coupons':coupons,'coupon_count':22,'legacy_coupon_count':20,'legacy_feature_groups':old['feature_groups'],'geometry_file_count':44,'sources':list(bindings.values())}
save(base+'coupon-catalog.json',catalog)
save(base+'legacy-60-specimen-plan.json',{'status':'ORIGINAL_IDS_AND_PLANNED_STATE_PRESERVED','source':bindings['mechanical/H9-calibration/measurement-template.json'],'specimens':oldblank['specimens'],'actual_observations':[],'note':'Exact original60 plan. C21/C22 are separate supplemental requests, not a renumbering or evidence of extra printing.'})

operation=lambda:{'applicability':None,'basis_document':None,'procedure_record':None,'not_applicable_reason':None,'completed':None,'actual_evidence':None,'observations':None}
sample={'specimen_id':None,'coupon_id':None,'source_STL_sha256':None,'recipe_id':None,'print_job_id':None,'platform_position_mm':None,'orientation_matrix':None,'state':'PLANNED_NOT_PRINTED','instrument_record':None,'stage_evidence':[],'measurement_form_record':None,'acceptance_profile_ref':None,'functional_result':'NOT_MEASURED','destructive_or_glued_history':[]}
sample.update(replacement_of=None,replacement_reason=None)
batch={'schema':'H12-process-batch-01','phase':'PREPARATION','data_origin':'UNMEASURED','recipe':{'recipe_id':None,'process_family':None,'supplier':None,'material_full_SKU':None,'material_lot':None,'machine_id':None,'layer_height_mm':None,'manufacturer_process_document':None,'environment_record':None,'slicer_version':None,'slicer_project':None,'toolpath_file':None,'support_map':None},'SLA':{'resin_version':None,'wash':operation(),'dry':operation(),'post_cure':operation(),'support_removal':operation(),'drain_and_channel_inspection':operation()},'FDM':{'nozzle_diameter_mm':None,'extrusion_width_mm':None,'nozzle_bed_chamber_profile':None,'perimeter_infill_and_raster':None,'filament_conditioning':operation(),'cooling':operation(),'support_removal':operation(),'soluble_support_cleaning':operation(),'annealing':operation()},'specimens':[],'blank_specimen':sample,'acceptance_profile':{'profile_id':None,'recipe_id':None,'process_family':None,'material_full_SKU':None,'machine_id':None,'approved_by':None,'approval_document':None,'approved_limits':[],'blank_limit':{'feature_id':None,'metric':None,'unit':None,'minimum':None,'maximum':None,'allowable_condition':None,'basis_document':None},'clearance_budget_template':{'CAD_variant_clearance_mm':None,'clearance_definition':None,'measured_trial_clearance_mm':None,'required_min_operating_gap_mm':None,'allowed_max_operating_gap_mm':None,'same_rigid_alignment_residual_mm':None,'combined_radial_uncertainty_mm':None,'unmodelled_allowance_mm':None,'coating_included_in_measurements':None,'additional_coating_closure_mm':None,'basis_document':None}},'deviations':[],'result':'NOT_MEASURED'}
save(base+'batch-record-empty.json',batch)
supp={'status':'SUPPLEMENTAL_PLANNING_ONLY','legacy_specimens_unchanged':60,'requests':[]}
for c in coupons[-2:]:
 sourceform=read(c['record_form'])
 supp['requests'].append({'coupon_id':c['coupon_id'],'planned_quantity':None,'quantity_approval_ref':None,'recipe_id':None,'source_STL':c['files']['stl'],'physical_records':[],'original_empty_form':copy.deepcopy(sourceform),'specimen_prefix':c['coupon_id']+'-H12-S','note':'Allocate separately after material/process and replicate count are agreed. Never overwrite legacy C01-R1..C20-R3 or reuse a damaged/glued specimen as an untouched repeat.'})
save(base+'C21-C22-supplemental-empty.json',supp)

families={
 'SLA':{'selection':None,'role':'Candidate for fine character surfaces; no material SKU or process is approved.','record':['resin version/batch','build axis and platform position','layer and actual exposure profile in slicer project','support contact map','wash-fluid/process and drain access','verified dry state','material-version-specific cure and support-removal sequence'],'do_not_transfer':['Do not reuse FDM dimensional compensation or thermal treatment.','Generic wash/cure times are not supplied; bind the selected resin/machine official procedure.','Any opaque channel with unverified resin/solvent removal remains pending.']},
 'FDM':{'selection':None,'role':'Separate filament-process experiment, not an equivalent substitute for SLA results.','record':['filament SKU/batch and moisture conditioning','nozzle and extrusion width','layer axes/raster/perimeters/infill','nozzle/bed/chamber profile','cooling','support type/removal and any soluble-support cleaning','annealing only when applicable and documented'],'do_not_transfer':['No resin wash/UV cure is implied for FDM. Optional dissolvable-support cleaning or annealing requires its own applicability and source.','Tiny lips that disappear in the actual toolpath are recorded as unprintable under that recipe, not silently repaired or globally enlarged.','FDM strength/size is not validated by SLA data or vice versa.']}}
plan={'revision':'H12-process-preparation-01','status':'DOCUMENTS_READY_PHYSICAL_WORK_NOT_DONE','source_path_base':'project-relative','source_catalog':base+'coupon-catalog.json','process_families':families,'first_round':[{'stage':1,'action':'Select one explicit material/machine/recipe and a slicer/support review; different family/material/axis/batch changes require separate traceable records.','gate':'No print request is released while recipe and slice/support evidence are missing.'},{'stage':2,'action':'Reuse original C01-C20 and all60 legacy planned IDs. Plan C21/C22 quantities separately; keep unprinted states.','gate':'Never fabricate physical results or equate 3 repeats with process capability.'},{'stage':3,'action':'Inspect actual toolpath islands/overhangs, open pockets and channels before supplier printing. No source geometry edit or automatic compensation.','gate':'C22 original thin tip must be represented or explicitly recorded as lost under this recipe; no unapproved smoothing/thickening.'},{'stage':4,'action':'Print and postprocess under selected recipe; document each stage with matched sample identity and source hash.','gate':'Unobserved, damaged, blocked or changed surfaces cannot inherit CAD PASS.'},{'stage':5,'action':'Measure fit/functional evidence using original88 templates; C21 uses actual AF4.2/roof/load boundary, C22 uses exact directional witnesses and channel inspection.','gate':'Unknown material/torque/creep/fit/edge-loss limits remain null and prevent qualification.'},{'stage':6,'action':'Engineering reviews measured limits, repeat consistency, coating/assembly and local compensation candidates.','gate':'Checker may only declare record readiness for authorized review, never production release or visible geometry change.'}],'special_coupon_rules':{'C05_C21':'C05 AF4.3 ladder cannot substitute for C21 actual AF4.2 and trimmed R3 roof/support.','C13_C14':'Keep5mm pitch, simultaneous rigid alignment, measured .2 shoulder spacer and both depth/axis budgets; diameter subtraction alone is insufficient.','C18_C19_C20':'Polymer gauges cannot approve the original steel load path, metal properties or sleeve preload bypass.','C21':'Clamp only nonrepresentative flange; record fixture preload, spacer and actual M2 hardware. Roof displacement/torque/hold time limits stay unset pending material plan. This does not test complete carrier/torso load path.','C22':'Retain formalP04 f459 tip and original airway. Never substitute rejected H10 trim. The8.574um directional chord is not a manufacturable minimum or global wall thickness. Fixture/crop changes restraint/thermal surroundings; no full-cover thermal/convection inference.','thin_features':'Record stage of loss/warping, size/location and instrument capability. A feature below instrument resolution is indeterminate, not a zero measurement.'},'coating':'Mask bores, slots, seating/mating surfaces, sound/thermal/microphone paths. Record paint state and same-point before/after measurements; do not mistake total gap or two-sided coating for radial/per-side values.','observation_ages_h':[24,72,168],'age_note':'Inherited observation targets only, not universal cure duration. Record actual age and origin timestamp; FDM uses documented conditioning completion, SLA documented postprocess completion. Never pool different origins as identical.','quantitative_limits':None,'legacy_specimens':{'count':60,'sets':20,'path':base+'legacy-60-specimen-plan.json'},'supplemental_requests':base+'C21-C22-supplemental-empty.json','original_34_ids':legacy_ids['original_34_ids'],'original_manual_ids':legacy_ids['original_manual_ids'],'physical_printed_count':0,'geometry_modifications':[],'actual_slicing_executed':False,'next_step':'Select actual process/material and allocate C21/C22 quantities; fill recipe and slicer evidence before any printing. Preserve source geometry until evidence supports a separately reviewed hidden compensation.'}
save('requirements/h12-process-plan.json',plan)

# Evidence snapshots are primary process references, not selected shop parameters.
S=R/'sources';S.mkdir(exist_ok=True)
urls=[('prusa-drying-filament','https://help.prusa3d.com/article/drying-filament_332086'),('prusa-support-material','https://help.prusa3d.com/article/support-material_1698'),('formlabs-cleaning-channels','https://formlabs.com/support/Cleaning-Internal-Cavities-and-Channels/'),('formlabs-form-cure','https://formlabs.com/support/Using-Form-Cure/')]
web=[]
for name,url in urls:
 request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
 try:
  with urllib.request.urlopen(request,timeout=30) as response:b=response.read();finalurl=response.url;status=response.status
  path=S/(name+'.html');path.write_bytes(b)
  web.append({'url':url,'final_url':finalurl,'http_status':status,**ref(path.relative_to(P).as_posix())})
 except Exception as e:web.append({'url':url,'cache_status':'FAILED','error':str(e)})
save(base+'sources/official-process-sources.json',{'checked_utc':datetime.now(timezone.utc).isoformat(),'sources':web,'use_limit':'Process-family distinctions only. These are not approval of any material, print settings, universal wash/cure time or functional acceptance limit.'})
print(json.dumps({'coupons':len(coupons),'geometry_files':44,'legacy_specimens':len(oldblank['specimens']),'sources':len(bindings),'official_cached':sum('sha256'in r for r in web)},indent=2))

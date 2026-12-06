"""H12 record gate, not a slicer or physical/production qualification engine."""
from pathlib import Path
import argparse, hashlib, json, math
P=Path(__file__).resolve().parents[2]
R=Path(__file__).resolve().parent
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def artifact(r):
 if not isinstance(r,dict) or not isinstance(r.get('path'),str) or not isinstance(r.get('sha256'),str):return False
 p=Path(r['path'])
 if p.is_absolute() or '..' in p.parts:return False
 try:
  p=(P/p).resolve();p.relative_to(P.resolve())
  return p.is_file() and sha(p)==r['sha256']
 except (OSError,ValueError):return False
def number(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def rotation(m):
 if not isinstance(m,list) or len(m)!=3 or any(not isinstance(row,list) or len(row)!=3 for row in m):return False
 if any(not number(v) for row in m for v in row):return False
 if any(abs(sum(m[k][i]*m[k][j] for k in range(3))-(i==j))>1e-6 for i in range(3) for j in range(3)):return False
 a,b,c=m
 return abs(a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])-1)<1e-6

def check_record(d,catalog=None,verify_artifact=artifact):
 catalog=catalog or load(R/'coupon-catalog.json')
 coupons={c['coupon_id']:c for c in catalog['coupons']}
 invalid=[];missing=[];adverse=[]
 def need(value,label):
  if value is None or value=='':missing.append(label);return False
  return True
 def evidence(value,label):
  if need(value,label) and not verify_artifact(value):invalid.append(label+': missing/mismatched artifact')
 def positive(value,label):
  if need(value,label) and (not number(value) or value<=0):invalid.append(label+': require finite positive number')
 def scan(v,path='record'):
  if isinstance(v,float) and not math.isfinite(v):invalid.append(path+': nonfinite number')
  if isinstance(v,dict):
   for k,x in v.items():scan(x,path+'.'+k)
  elif isinstance(v,list):
   for i,x in enumerate(v):scan(x,path+f'[{i}]')
 scan(d)
 if not isinstance(d,dict):return {'status':'INVALID_RECORD','invalid':['record must be an object'],'missing':[],'production_release':False}
 if d.get('schema')!='H12-process-batch-01':invalid.append('schema')
 phase=d.get('phase')
 recipe=d.get('recipe')
 if not isinstance(recipe,dict):recipe={};invalid.append('recipe object')
 family=recipe.get('process_family')
 if phase not in ['PREPARATION','POSTPROCESS','MEASUREMENT_REVIEW']:invalid.append('phase')
 if family is None:missing.append('recipe.process_family')
 elif family not in ['SLA','FDM']:invalid.append('recipe.process_family')
 for key in ['recipe_id','supplier','material_full_SKU','material_lot','machine_id','slicer_version']:
  v=recipe.get(key)
  if need(v,'recipe.'+key) and not isinstance(v,str):invalid.append('recipe.'+key+': string required')
 positive(recipe.get('layer_height_mm'),'recipe.layer_height_mm')
 for key in ['manufacturer_process_document','slicer_project','toolpath_file','support_map','environment_record']:evidence(recipe.get(key),'recipe.'+key)
 if family in ['SLA','FDM']:
  block=d.get(family)
  if not isinstance(block,dict):block={};invalid.append(family+' object')
  if family=='SLA':
   need(block.get('resin_version'),'SLA.resin_version')
   operations=['wash','dry','post_cure','support_removal','drain_and_channel_inspection']
  else:
   positive(block.get('nozzle_diameter_mm'),'FDM.nozzle_diameter_mm');positive(block.get('extrusion_width_mm'),'FDM.extrusion_width_mm')
   for key in ['nozzle_bed_chamber_profile','perimeter_infill_and_raster']:evidence(block.get(key),'FDM.'+key)
   operations=['filament_conditioning','cooling','support_removal','soluble_support_cleaning','annealing']
  for key in operations:
   op=block.get(key);label=family+'.'+key
   if not isinstance(op,dict):missing.append(label);continue
   applicable=op.get('applicability')
   if applicable is None:missing.append(label+'.applicability');continue
   if not isinstance(applicable,bool):invalid.append(label+'.applicability');continue
   evidence(op.get('basis_document'),label+'.basis_document')
   if not applicable:need(op.get('not_applicable_reason'),label+'.not_applicable_reason')
   else:
    evidence(op.get('procedure_record'),label+'.procedure_record')
    if phase!='PREPARATION':
     if op.get('completed') is not True:missing.append(label+'.completed')
     evidence(op.get('actual_evidence'),label+'.actual_evidence')
 # Inactive-family blank fields are allowed; performed operations cannot be silently mixed.
 inactive='FDM' if family=='SLA' else 'SLA'
 if family in ['SLA','FDM']:
  inactive_block=d.get(inactive,{})
  if not isinstance(inactive_block,dict):inactive_block={};invalid.append(inactive+' object')
  for key,value in inactive_block.items():
   if isinstance(value,dict) and value.get('completed') is True:invalid.append('Completed inactive-process operation '+inactive+'.'+key)
 specimens=d.get('specimens',[])
 if not isinstance(specimens,list):specimens=[];invalid.append('specimens list')
 if not specimens:missing.append('specimens')
 seen=set()
 for s in specimens:
  if not isinstance(s,dict):invalid.append('specimen object');continue
  sid=s.get('specimen_id');cid=s.get('coupon_id');tag=f'specimen:{sid}'
  if sid is None:missing.append(tag+'.specimen_id')
  elif not isinstance(sid,str) or not sid:invalid.append(tag+'.specimen_id')
  elif sid in seen:invalid.append(tag+': duplicate specimen')
  if isinstance(sid,str):seen.add(sid)
  if not isinstance(cid,str) or cid not in coupons:invalid.append(tag+'.coupon_id');continue
  c=coupons[cid]
  if int(cid[1:])<=20 and sid not in [cid+'-R1',cid+'-R2',cid+'-R3']:
   replaced=s.get('replacement_of')
   if replaced not in [cid+'-R1',cid+'-R2',cid+'-R3'] or not isinstance(sid,str) or not sid.startswith(str(replaced)+'-replacement-'):invalid.append(tag+': preserve legacy60; replacement needs original identity link')
   need(s.get('replacement_reason'),tag+'.replacement_reason')
  if int(cid[1:])>20 and (not isinstance(sid,str) or not sid.startswith(cid+'-H12-S')):invalid.append(tag+': use separate supplemental identity')
  if s.get('source_STL_sha256')!=c['files']['stl']['sha256']:invalid.append(tag+'.source_STL_sha256')
  if s.get('recipe_id')!=recipe.get('recipe_id'):invalid.append(tag+': recipe differs')
  need(s.get('print_job_id'),tag+'.print_job_id')
  m=s.get('orientation_matrix')
  if need(m,tag+'.orientation_matrix') and not rotation(m):invalid.append(tag+': orientation must be right-handed3x3 rigid rotation; no scale/mirror')
  pos=s.get('platform_position_mm')
  if need(pos,tag+'.platform_position_mm') and (not isinstance(pos,list) or len(pos)!=3 or not all(number(x) for x in pos)):invalid.append(tag+'.platform_position_mm')
  if phase=='PREPARATION':
   if s.get('state')!='PLANNED_NOT_PRINTED':invalid.append(tag+': preparation cannot claim completed specimen')
  else:
   if s.get('state') not in ['POSTPROCESSED','MEASURED']:missing.append(tag+'.physical_state')
   stages=s.get('stage_evidence',[])
   if not isinstance(stages,list) or not stages:missing.append(tag+'.stage_evidence')
   else:
    for stage in stages:
     if not isinstance(stage,dict):invalid.append(tag+'.stage_evidence entry object')
     else:evidence(stage.get('evidence'),tag+'.stage_evidence')
   if s.get('destructive_or_glued_history'):adverse.append(tag+': altered specimen cannot be counted as an untouched repeat')
  if phase=='MEASUREMENT_REVIEW':
   evidence(s.get('instrument_record'),tag+'.instrument_record');evidence(s.get('measurement_form_record'),tag+'.measurement_form_record')
   if s.get('functional_result') in [None,'NOT_MEASURED']:missing.append(tag+'.functional_result')
   elif s.get('functional_result')=='ADVERSE_OBSERVATION':adverse.append(tag+'.functional_result')
   elif s.get('functional_result')!='OBSERVED_WITHOUT_RELEASE':invalid.append(tag+': no PASS/production-release field accepted')
 if phase!='PREPARATION' and d.get('data_origin')!='PHYSICAL_EVIDENCE':missing.append('physical data origin')
 profile=d.get('acceptance_profile',{})
 if not isinstance(profile,dict):profile={};invalid.append('acceptance_profile object')
 if phase=='MEASUREMENT_REVIEW':
  for key in ['profile_id','approved_by']:need(profile.get(key),'acceptance_profile.'+key)
  for key in ['recipe_id','process_family','material_full_SKU','machine_id']:
   if profile.get(key)!=recipe.get(key):invalid.append('acceptance profile differs from recipe: '+key)
  evidence(profile.get('approval_document'),'acceptance_profile.approval_document')
  limits=profile.get('approved_limits',[])
  if not limits:missing.append('acceptance_profile.approved_limits')
  valid_features={f['id'] for c in coupons.values() for f in c['nominal_features']}
  if isinstance(limits,list):
   for limit in limits:
    if not isinstance(limit,dict):invalid.append('limit object');continue
    if not isinstance(limit.get('feature_id'),str) or limit.get('feature_id') not in valid_features:invalid.append('unknown limit feature')
    need(limit.get('metric'),'limit.metric');need(limit.get('unit'),'limit.unit')
    lo=limit.get('minimum');hi=limit.get('maximum');condition=limit.get('allowable_condition')
    if lo is None and hi is None and not condition:missing.append('limit value or approved qualitative condition')
    if lo is not None and not number(lo):invalid.append('limit.minimum')
    if hi is not None and not number(hi):invalid.append('limit.maximum')
    if number(lo) and number(hi) and lo>hi:invalid.append('reversed limit range')
    evidence(limit.get('basis_document'),'limit.basis_document')
  else:invalid.append('approved_limits list')
 known_empty={s['sha256'] for s in catalog['sources'] if s['path'].endswith(('measurement-template.json','C21-measurements-empty.json','C22-measurements-empty.json'))}
 if phase=='MEASUREMENT_REVIEW':
  for s in specimens:
   if isinstance(s,dict) and isinstance(s.get('measurement_form_record'),dict):
    value=s['measurement_form_record'].get('sha256')
    if isinstance(value,str) and value in known_empty:missing.append(str(s.get('specimen_id'))+': referenced measurement file is still a known blank template')
 if d.get('result') not in ['NOT_MEASURED','NO_RELEASE_REQUESTED']:invalid.append('record.result: automatic PASS is not allowed')
 status='INVALID_RECORD' if invalid else 'INCOMPLETE_EVIDENCE' if missing else 'OBSERVED_ISSUES_REQUIRE_ENGINEERING_REVIEW' if adverse else 'READY_FOR_AUTHORIZED_RECORD_REVIEW_ONLY'
 return {'status':status,'phase':phase,'invalid':invalid,'missing':list(dict.fromkeys(missing)),'observed_issues':adverse,'production_release':False,'geometry_modified':False,'limit':'Checks traceable record prerequisites only. Does not verify truth of measurements, evaluate every numerical limit, approve slicing, infer strength/thermal performance or change compensation. Use H9 radial evaluator only for its bounded circular-fit scope.'}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('record');ap.add_argument('--output',required=True);args=ap.parse_args()
 out=Path(args.output)
 if out.exists():raise FileExistsError(out)
 src=Path(args.record);result=check_record(load(src))
 result['input']={'path':str(src.resolve()),'sha256':sha(src)}
 out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'status':result['status'],'missing':len(result['missing']),'invalid':len(result['invalid']),'production_release':False}))
if __name__=='__main__':main()

"""Verify H12 paperwork and frozen references, then create the immutable local index."""
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parents[2];R=Path(__file__).resolve().parent;V=P/'verification/h12/process'
def read(p):return json.loads((P/p).read_text(encoding='utf-8-sig'))
def reference(p):
 p=(P/p).resolve() if isinstance(p,str) else p.resolve();b=p.read_bytes()
 return {'path':p.relative_to(P).as_posix(),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def write(p,d):
 if p.exists():raise FileExistsError(p)
 p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
out=R/'delivery-manifest.json'
if out.exists():raise FileExistsError(out)
catalog=read('mechanical/H12-process-plan/coupon-catalog.json');plan=read('requirements/h12-process-plan.json')
legacy=read('mechanical/H9-calibration/calibration-plan.json');oldblank=read('mechanical/H9-calibration/measurement-template.json')
newlegacy=read('mechanical/H12-process-plan/legacy-60-specimen-plan.json');forms=read('mechanical/H12-process-plan/C21-C22-supplemental-empty.json')
oldids=read('requirements/h6-acceptance-matrix.json');blank=read('mechanical/H12-process-plan/batch-record-empty.json')
checks=[];bindings={}
def check(name,ok,detail=None):
 checks.append({'name':name,'passed':bool(ok),'detail':detail})
 if not ok:raise AssertionError((name,detail))
def bind(s):
 r=reference(s['path']);check('source:'+s['path'],r['sha256']==s['sha256'])
 bindings[r['path']]=r
for s in catalog['sources']:bind(s)
for c in catalog['coupons']:
 for f in c['files'].values():
  r=reference(f['path']);check(c['coupon_id']+':'+Path(f['path']).suffix,r['sha256']==f['sha256'])
check('22_unique_source_coupon_IDs',[c['coupon_id'] for c in catalog['coupons']]==[f'C{i:02}' for i in range(1,23)])
check('44_original_geometry_files',sum(len(c['files']) for c in catalog['coupons'])==44)
for a,b in zip(catalog['coupons'][:20],legacy['coupons']):check(a['coupon_id']+':nominal_features_unchanged',a['nominal_features']==b['nominal_features'])
check('88_legacy_feature_groups',sum(len(c['nominal_features']) for c in catalog['coupons'][:20])==88)
check('exact_60_legacy_plan',newlegacy['specimens']==oldblank['specimens'] and len(newlegacy['specimens'])==60)
check('zero_actual_observations',newlegacy['actual_observations']==[])
check('C21_C22_separate_and_unallocated',[r['coupon_id'] for r in forms['requests']]==['C21','C22'] and all(r['planned_quantity'] is None and r['physical_records']==[] for r in forms['requests']))
check('C21_exact_AF4p2',catalog['coupons'][20]['nominal_features'][0]['AF_mm']==4.2)
formal22=read('mechanical/H11-thermal-coupon/coupon-manifest.json')
check('C22_formalP04_not_rejected_H10',formal22['source']['sha256']=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7' and formal22['H10_trim_candidate_used'] is False)
check('four_C22_thin_witnesses',len([f for f in catalog['coupons'][21]['nominal_features'] if f['id'].startswith('C22-E')])==4)
check('original34_ids_unchanged',plan['original_34_ids']==oldids['original_34_ids'] and len(plan['original_34_ids'])==34)
check('original8_MAN_ids_unchanged',plan['original_manual_ids']==oldids['original_manual_ids'] and len(plan['original_manual_ids'])==8)
check('no_universal_numeric_limits',plan['quantitative_limits'] is None and blank['acceptance_profile']['approved_limits']==[])
check('nothing_printed_or_sliced',plan['physical_printed_count']==0 and plan['actual_slicing_executed'] is False and plan['geometry_modifications']==[])
check('no_new_geometry',not any(x.suffix.lower() in ['.step','.stp','.stl','.blend','.glb'] for x in R.rglob('*')))
blankresult=read('verification/h12/process/blank-record-check.json');tests=read('verification/h12/process/record-checker-tests.json')
check('actual_blank_CLI_not_qualified',blankresult['status']=='INCOMPLETE_EVIDENCE' and blankresult['production_release'] is False)
check('33_synthetic_regressions',tests['count']==33 and tests['passed']==33 and tests['physical_measurements']==0)
for s in tests['sources']:check('test_bound:'+s['path'],reference(s['path'])['sha256']==s['sha256'])
check('blank_CLI_bound',reference('mechanical/H12-process-plan/batch-record-empty.json')['sha256']==blankresult['input']['sha256'])
preserved=[]
for part in read('mechanical/H8-print-prep/part-inspection-plan.json')['parts']:
 if part['id'].startswith('P'):
  s=part['source'];r=reference(s['path_from_project_root']);check('formal_'+part['id'],r['sha256']==s['sha256']);bindings[r['path']]=r;preserved.append({'id':part['id'],**r})
assembly=reference('mechanical/H9-hidden-reinforcement/output/H9_current_engineering_assembly.step')
check('H9_current_assembly_unchanged',assembly['sha256']=='1e1014392d7403c504eec686260f1afa4891fd4dc0753c3688bd9f822cfdf7b3');bindings[assembly['path']]=assembly
check('13_formal_surfaces_preserved',len(preserved)==13)
sources=read('mechanical/H12-process-plan/sources/official-process-sources.json')
for s in sources['sources']:
 if 'sha256' in s:check('official_cache:'+s['path'],reference(s['path'])['sha256']==s['sha256'])
write(V/'inventory-and-preservation.json',{'status':'PASS_SOURCE_AND_DOCUMENT_CHECKS_NOT_PHYSICAL_TESTS','count':len(checks),'passed':sum(c['passed'] for c in checks),'checks':checks,'formal_13_preserved':preserved,'current_H9_assembly':assembly,'physical_samples_measured':0})
write(V/'record-checker-corrections.json',{'status':'DRAFT_NESTED_TYPE_REVIEW_RESOLVED','reported_by':'root read-only review','findings':['recipe=null/list reached .get before type guard','inactive process block null reached .items','specimen_id=list reached set.add','stage_evidence null entry reached .get','acceptance_profile=null reached .get'],'resolution':'Validate nested objects and string identities first; return INVALID_RECORD instead of uncaught exceptions. Adjacent malformed coupon/feature IDs also rejected.','regressions':'record-checker-tests.json','historical_note':'These findings concerned an unfrozen draft. No frozen source, geometry or prior acceptance result was replaced.'})
files=[]
for directory in [R,V]:
 for p in sorted(directory.rglob('*')):
  if p.is_file() and p!=out and '__pycache__' not in p.parts:files.append(reference(p))
for p in ['requirements/h12-process-plan.json','requirements/h12-process-plan.md']:files.append(reference(p))
result={'status':'FROZEN_PROCESS_DOCUMENTS_ONLY_NO_GEOMETRY_OR_PRINT_RELEASE','file_path_base':'project-relative','source_path_base':'project-relative','files':files,'source_bindings':list(bindings.values()),'scope':{'coupon_classes':22,'original_geometry_files':44,'original_sets':20,'original_planned_specimens':60,'additional_C21_C22_quantities':None,'physical_measurements':0,'new_geometry_files':0,'original_acceptance_ids':34,'original_MAN_ids':8},'checks':{'source_and_document_checks':len(checks),'synthetic_logic_tests':tests['count'],'blank_record_status':blankresult['status'],'all_source_hashes_rechecked':True},'limitations':['No material or machine selected; all production limits pending.','No slicing, support generation, printing, cleaning, curing, fit, torque, creep or thermal test performed.','Record checker only gates documentation prerequisites, never production release or measured truth.','C22 retains original formal thin terminal and cannot represent fullP04 thermal/convection performance.','Prusa support-page cache failed and is retained as explicit failed download; other3 official caches are bound.'],'next_step':'Select process and approve actual slicing/support/measurement plan, allocate separate C21/C22 repeats, then fill new physical records without altering legacy IDs or geometry.'}
write(out,result)
for f in files:assert reference(f['path'])==f
for s in bindings.values():assert reference(s['path'])==s
print(json.dumps({'manifest':reference(out),'files':len(files),'bytes':sum(f['bytes'] for f in files),'source_bindings':len(bindings),'inventory_checks':len(checks),'logic_tests':tests['count']},indent=2))

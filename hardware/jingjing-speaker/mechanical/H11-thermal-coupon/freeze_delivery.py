"""Freeze C22 only. Old geometry is read/hash-checked, never rewritten."""
from pathlib import Path
import hashlib, json

PROJECT=Path(__file__).resolve().parents[2]
ROOT=Path(__file__).resolve().parent
VERIFY=PROJECT/'verification/h11/mechanical'
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def record(p):
    p=p.resolve()
    return {'path':p.relative_to(PROJECT).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
def write(p,d):
    if p.exists(): raise FileExistsError(p)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

manifest=ROOT/'delivery-manifest.json'
if manifest.exists(): raise FileExistsError(manifest)
coupon=read(ROOT/'coupon-manifest.json')
sources={}
def bind(p,expected=None):
    p=PROJECT/p if isinstance(p,str) else p
    r=record(p)
    if expected is not None: assert r['sha256']==expected,(r['path'],r['sha256'],expected)
    sources[r['path']]=r
    return r
plan=read(PROJECT/'mechanical/H8-print-prep/part-inspection-plan.json')
formal=[]
for part in plan['parts']:
    if part['id'].startswith('P'):
        s=part['source']
        formal.append({'id':part['id'],**bind(s['path_from_project_root'],s['sha256'])})
assert len(formal)==13
bind(coupon['source']['path'],coupon['source']['sha256'])
for route in coupon['continuous_air_routes']:
    bind(route['source']['path'],route['source']['sha256'])
for p in [
    'mechanical/H8-print-prep/part-inspection-plan.json',
    'mechanical/H8-print-prep/thin-feature-review/upper_thermal_relief_edges.json',
    'mechanical/H6-body/skin/evidence/thermal-side-channel-independent-review.json',
    'mechanical/H9-hidden-reinforcement/current-index.json',
    'mechanical/H9-hidden-reinforcement/current-assembly-manifest.json',
    'mechanical/H9-hidden-reinforcement/PROCESS-NOTES.md',
    'mechanical/H9-hidden-reinforcement/sources/official-process-sources.json',
    'requirements/h10-next-batch-plan.md',
    'verification/h11/C22-independent-review.json',
]: bind(p)
bind('mechanical/H9-hidden-reinforcement/output/H9_current_engineering_assembly.step','1e1014392d7403c504eec686260f1afa4891fd4dc0753c3688bd9f822cfdf7b3')
official=read(PROJECT/'mechanical/H9-hidden-reinforcement/sources/official-process-sources.json')
for s in official['sources']:
    bind('mechanical/H9-hidden-reinforcement/sources/'+s['path'],s['sha256'])
for f in coupon['files']:
    assert record(PROJECT/f['path'])['sha256']==f['sha256']
template=read(ROOT/'C22-measurements-empty.json')
assert template['records']==[] and template['blank_record']['result']=='NOT_MEASURED'
assert all(x['measured_edge_position_mm'] is None for x in template['blank_record']['edge_observations'])
preservation={'status':'ALL_13_FORMAL_CHARACTER_HASHES_AND_H9_CURRENT_ASSEMBLY_UNCHANGED','source_path_base':'project-relative','formal_parts':formal,'source_bindings':list(sources.values()),'H10_unpromoted_trim_used':False,'write_scope':'Only mechanical/H11-thermal-coupon and verification/h11/mechanical; no formal-source writes.'}
write(VERIFY/'C22-source-preservation.json',preservation)
files=[]
for directory in [ROOT,VERIFY]:
    for p in sorted(directory.rglob('*')):
        if p.is_file() and p!=manifest and '__pycache__' not in p.parts:
            files.append(record(p))
assert len({f['path'] for f in files})==len(files)
result={
 'status':'FROZEN_C22_PROCESS_COUPON_NOT_PRINTED_NOT_FORMAL_PART_REVISION',
 'file_path_base':'project-relative','source_path_base':'project-relative',
 'files':files,'source_bindings':list(sources.values()),
 'current_selection':{'coupon_id':'C22','authoritative_STL':coupon['files'][0],'faceted_companion_STEP':coupon['files'][1],'measurement_template':'mechanical/H11-thermal-coupon/C22-measurements-empty.json','process_interface':'mechanical/H11-thermal-coupon/process-interface.json','preview':'mechanical/H11-thermal-coupon/evidence/C22_actual_geometry_and_sections.png'},
 'source_region':{'world_bounds_mm':coupon['source_ROI_world_mm'],'volume_mm3':coupon['source_region_volume_mm3'],'source_region_added_or_removed_mm3':[0,0],'nonrepresentative_fixture_side':'coupon X<0'},
 'checks':{'author_stl_single_closed':True,'saved_STEP_one_valid_solid':True,'independent_saved_file_checks':'verification/h11/C22-independent-review.json','independent_check_count':11,'independent_limit':'Independent saved-file/source reconstruction uses the same mesh Boolean kernel, not an independent geometric solver.'},
 'precision':coupon['model_precision'],
 'open_items':['Actual resin SKU, printer, slicing orientation/supports and wash/cure schedule not selected.','Original sub-resolution thin terminal intentionally preserved; survival/edge loss must be observed on samples.','No slicing, printing, cleanup, thermal performance or whole-cover qualification completed.','STEP has documented tiny sewing-face effects; STL is authoritative.','Crop/fixture alters full-cover restraint and thermal environment.'],
 'preserved_scope':['13 formal character/skin files including accepted H6T tail','H9 current 313-solid engineering assembly','C01-C21 and all prior failed candidates','Original 34 plus 8 acceptance IDs'],
 'next_step':'Select material/slicer process; record C22 specimens using blank form before deciding process acceptance limits. No automatic promotion of H10 trim or other cover changes.'
}
write(manifest,result)
for f in files: assert record(PROJECT/f['path'])==f
for s in sources.values(): assert record(PROJECT/s['path'])==s
print(json.dumps({'manifest':record(manifest),'files':len(files),'bytes':sum(f['bytes'] for f in files),'source_bindings':len(sources)},indent=2))

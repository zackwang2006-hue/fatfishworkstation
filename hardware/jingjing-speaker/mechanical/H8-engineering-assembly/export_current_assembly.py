"""Headless H8 engineering-only STEP, replacing exactly one allocated C1 envelope.

No edits to H6/H6T/H7/H8-print-prep, no character surface or Blender export.
"""
from pathlib import Path
import json,hashlib,re
from collections import Counter
import numpy as np
import cadquery as cq
from scipy.optimize import linear_sum_assignment

ROOT=Path(__file__).resolve().parent
MECH=ROOT.parent;PROJ=MECH.parent;BASE=MECH/'H6-body'
REPORTS=[('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware'),('neck-hardware-report.json','neck-hardware'),('arm-hardware-report.json','arm-hardware'),('hair-hardware-report.json','hair-hardware')]
TARGET='ENV_MainPower_C1'
REPLACEMENT=MECH/'H8-pcb-placement/ENV_MainPower_C1_H1G_final.step'
OVERLAY=MECH/'H8-pcb-placement/current-placement-overlay-v2.json'
BASESTEP=BASE/'H6_engineering_assembly.step'
FROZEN_PREP=MECH/'H8-print-prep/delivery-manifest.json'
OUT=ROOT/'H8_current_engineering_assembly.step'
MANIFEST=ROOT/'current-assembly-manifest.json'
assert not OUT.exists() and not MANIFEST.exists(),'Do not overwrite a current/frozen output; create a deliberate new revision.'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def record(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def metrics(s):
    b=s.BoundingBox();c=s.Center()
    return {'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'volume_mm3':s.Volume(),'centre_of_mass_mm':[c.x,c.y,c.z]}
baseline_report=read(BASE/'combined-assembly-report.json')
assert baseline_report['parts']==313 and baseline_report['STEP_reread_solids']==313
assert sha(BASESTEP)==baseline_report['sha256']
overlay=read(OVERLAY)
assert overlay['replaces_object']==TARGET
expected=np.asarray(overlay['world_allocated_body_bounds_mm'])
replacement_declared=next(x for x in overlay['files'] if x['path'].endswith('ENV_MainPower_C1_H1G_final.step'))
assert sha(REPLACEMENT)==replacement_declared['sha256']
frozen_prep_before=sha(FROZEN_PREP)
sources=[record(BASESTEP),record(BASE/'combined-assembly-report.json'),record(BASE/'export_engineering_assembly.py'),record(OVERLAY),record(FROZEN_PREP)]
# Lock all inherited overlay references, including actual final native capture.
for x in overlay['source_bindings']:
    q=PROJ/x['path'];assert sha(q)==x['sha256'],x['path']
overlay_binding_audit={'all_declared_sources_unchanged':True,'sources':overlay['source_bindings']}
parts=[];excluded=[];report_records=[]
for report_rel,folder in REPORTS:
    rp=BASE/report_rel;d=read(rp);r=record(rp)
    old=next(x for x in baseline_report['sources'] if x['report']==report_rel)
    assert r['sha256']==old['sha256'],report_rel
    report_records.append(r)
    for item in d['parts']:
        name=item['name']
        if item.get('role')=='integrated_shell_construction_feature':
            excluded.append(name);continue
        bp=BASE/folder/(name+'.step');sp=REPLACEMENT if name==TARGET else bp
        parts.append({'name':name,'role':item.get('role'),'report':r['path_from_project_root'],
            'baseline_source':record(bp),'current_source':record(sp),'source_override':name==TARGET,
            'color':item.get('color',[.25,.28,.34])})
assert len(parts)==313 and len(set(p['name'] for p in parts))==313
assert sum(p['source_override'] for p in parts)==1
assert sorted(excluded)==sorted(baseline_report['excluded_integrated_features'])
for p in parts:
    if not p['source_override']:assert p['baseline_source']==p['current_source']

manifest={'status':'CURRENT_ENGINEERING_ASSEMBLY_WITH_SINGLE_C1_ALLOCATION_OVERRIDE',
    'scope':'Engineering STEP only: native designed solids plus explicitly allocated component/connector/wire envelopes; not vendor component 3D and not a complete character model.',
    'baseline_size_bytes':BASESTEP.stat().st_size,'baseline':sources,'engineering_reports':report_records,
    'overlay_reference':record(OVERLAY),'overlay_source_audit':overlay_binding_audit,'parts':parts,
    'excluded_integrated_features':excluded,'expected_entity_count':313,'non_C1_sources_unchanged':312,
    'limits':['Character/freeform print surfaces and four front-hair magnets are supplied separately by frozen H6/H6T assets; not fabricated as boxes here.',
        'The two front Mic cradles are integrated into the torso STL and omitted as duplicate engineering entities.',
        'ENV/REF/MATED/FFC bodies are space allocations, not vendor-certified electronics or material/mass evidence.',
        'Only C1 saved placement was synchronized. No role, print-prep, board outline, connector, carrier or support geometry changed.',
        'This export/readback does not repeat full static/kinematic tests or confer manufacturing, thermal, acoustic or physical fit release. The final C1 overlay contains its local checked scope.']}
if BASESTEP.stat().st_size>100_000_000:
    manifest['status']='SCRIPT_AND_OVERLAY_ONLY_BASELINE_OVER100MB'
    manifest['current_files']=[{'path':'export_current_assembly.py','sha256':sha(__file__)}]
    MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Baseline exceeds100MB; no large STEP copy generated.');raise SystemExit

assy=cq.Assembly(name='H8_current_engineering_candidate')
source_metrics=[]
for i,p in enumerate(parts):
    shape=cq.importers.importStep(str(PROJ/p['current_source']['path_from_project_root'])).val()
    assert shape.isValid() and len(shape.Solids())==1,p['name']
    p['actual_source_geometry']=metrics(shape)
    source_metrics.append(p['actual_source_geometry'])
    assy.add(shape,name=p['name'],color=cq.Color(*p['color']))
    if i%75==0:print('Imported',i+1,'/',len(parts),flush=True)
target=next(p for p in parts if p['name']==TARGET)
assert np.max(np.abs(np.asarray(target['actual_source_geometry']['bounds_mm'])-expected))<1e-7
oldshape=cq.importers.importStep(str(PROJ/target['baseline_source']['path_from_project_root'])).val()
oldmetric=metrics(oldshape)
assy.save(str(OUT))
print('Exported current engineering STEP; reading back.',flush=True)
back=cq.importers.importStep(str(OUT)).val();solids=back.Solids()
assert len(solids)==313
assert all(s.isValid() for s in solids)
actual=[metrics(s) for s in solids]
A=np.array([np.r_[np.asarray(x['bounds_mm']).ravel(),x['centre_of_mass_mm']] for x in source_metrics])
B=np.array([np.r_[np.asarray(x['bounds_mm']).ravel(),x['centre_of_mass_mm']] for x in actual])
volA=np.array([x['volume_mm3'] for x in source_metrics]);volB=np.array([x['volume_mm3'] for x in actual])
delta=np.max(np.abs(A[:,None,:]-B[None,:,:]),axis=2)
vdelta=np.abs(volA[:,None]-volB[None,:])/np.maximum(1,np.abs(volA[:,None]))
ii,jj=linear_sum_assignment(delta+vdelta)
assert np.max(delta[ii,jj])<1e-6
assert np.max(vdelta[ii,jj])<1e-7
matches=[]
for a,b in zip(ii,jj):
    matches.append({'source_name':parts[a]['name'],'STEP_readback_solid_index':int(b),
        'max_bounds_or_COM_delta_mm':float(delta[a,b]),'relative_volume_delta':float(vdelta[a,b])})
c1_matches=[i for i,x in enumerate(actual) if np.max(np.abs(np.asarray(x['bounds_mm'])-expected))<1e-6 and abs(x['volume_mm3']-target['actual_source_geometry']['volume_mm3'])<1e-6]
old_matches=[i for i,x in enumerate(actual) if np.max(np.abs(np.asarray(x['bounds_mm'])-oldmetric['bounds_mm']))<1e-6 and abs(x['volume_mm3']-oldmetric['volume_mm3'])<1e-6]
assert len(c1_matches)==1 and not old_matches
# Source named assembly insertion plus physical readback uniquely identify the envelope.
steptext=OUT.read_text(encoding='utf-8',errors='strict')
products=re.findall(r"PRODUCT\('([^']*)'",steptext)
named_c1_products=[x for x in products if x==TARGET]
assert len(named_c1_products)==1,(TARGET,named_c1_products)
for r in sources+report_records+[x[k] for x in parts for k in ['baseline_source','current_source']]:
    assert sha(PROJ/r['path_from_project_root'])==r['sha256'],r['path_from_project_root']
assert sha(FROZEN_PREP)==frozen_prep_before
manifest['STEP_readback']={'solid_count':len(solids),'all_solids_valid':True,'one_to_one_geometry_matches':matches,
    'max_bounds_or_COM_delta_mm':float(np.max(delta[ii,jj])),'max_relative_volume_delta':float(np.max(vdelta[ii,jj])),
    'C1_named_PRODUCT_count':len(named_c1_products),'C1_physical_bounds_volume_match_count':len(c1_matches),
    'C1_readback_solid_index':c1_matches[0],'C1_readback_geometry':actual[c1_matches[0]],
    'C1_expected_final_native_bounds_mm':expected.tolist(),'old_C1_bounds_volume_match_count':len(old_matches),
    'old_C1_geometry':oldmetric,'matching_limits_mm':1e-6,'relative_volume_matching_limit':1e-7}
manifest['inputs_unchanged_after_export']=True
manifest['current_files']=[{'path':OUT.name,'sha256':sha(OUT),'bytes':OUT.stat().st_size},
    {'path':Path(__file__).name,'sha256':sha(__file__),'bytes':Path(__file__).stat().st_size}]
MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'STEP':manifest['current_files'][0],'manifest_sha256':sha(MANIFEST),'solids':len(solids),'C1_unique':len(c1_matches)==1,'old_C1_absent':not old_matches,'max_geometry_delta_mm':manifest['STEP_readback']['max_bounds_or_COM_delta_mm']},indent=2))

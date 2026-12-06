"""H8's current313 entities, with exactly E01 replaced; headless and additive output."""
from pathlib import Path
import json,hashlib,copy,re
import numpy as np
import cadquery as cq
from scipy.optimize import linear_sum_assignment
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':Path(p).stat().st_size}
def met(s):
 b=s.BoundingBox();c=s.Center();return {'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'volume_mm3':s.Volume(),'centre_of_mass_mm':[c.x,c.y,c.z]}
basep=PROJ/'mechanical/H8-engineering-assembly/current-assembly-manifest.json'
assert sha(basep)=='eef7fca51263880fd9ede1153d6b5c9e387bdb98297ee7d88e75eaf9a1e1ff3b'
base=json.loads(basep.read_text(encoding='utf-8'))
base_step=PROJ/'mechanical/H8-engineering-assembly/H8_current_engineering_assembly.step'
assert sha(base_step)=='d658deb2b034e1b583c4cbd1b992143759dba893fbac1768ed0b6dc801576d4e'
assert base_step.stat().st_size<100_000_000
candidate=ROOT/'output/H9_E01_slot_terminal_relief_R3_candidate.step'
assert sha(candidate)=='e0e06a556dc80885f460701b3a52a2b44db2ea2ad5927231b148fbc6192bf842'
reviewp=PROJ/'verification/h9/mechanical/R3-local-geometry-review.json'
review=json.loads(reviewp.read_text(encoding='utf-8'));assert review['status'].startswith('LOCAL_NOMINAL_GEOMETRY_PASS')
out=ROOT/'output/H9_current_engineering_assembly.step';manifest=ROOT/'current-assembly-manifest.json'
assert not out.exists() and not manifest.exists(),'Refuse overwrite'
parts=copy.deepcopy(base['parts']);sources=[rec(basep),rec(base_step),rec(reviewp),rec(candidate)]
target='H6_01_carrier_with_leg_keys';count=0
for p in parts:
 src=PROJ/p['current_source']['path_from_project_root'];assert sha(src)==p['current_source']['sha256']
 p['H8_source']=p['current_source'];p['H9_override']=p['name']==target
 if p['H9_override']:p['current_source']=rec(candidate);count+=1
assert count==1 and len(parts)==313
assy=cq.Assembly(name='H9_current_engineering_terminal_relief')
for i,p in enumerate(parts):
 shape=cq.importers.importStep(str(PROJ/p['current_source']['path_from_project_root'])).val()
 assert shape.isValid() and len(shape.Solids())==1
 p['actual_source_geometry']=met(shape);assy.add(shape,name=p['name'],color=cq.Color(*p['color']))
 if i%100==0:print('Imported',i+1,'/313',flush=True)
assy.save(str(out));print('Exported, reading back',flush=True)
back=cq.importers.importStep(str(out)).val();solids=back.Solids();assert len(solids)==313 and all(s.isValid() for s in solids)
actual=[met(s) for s in solids];expected=[p['actual_source_geometry'] for p in parts]
A=np.array([np.r_[np.asarray(x['bounds_mm']).ravel(),x['centre_of_mass_mm']] for x in expected]);B=np.array([np.r_[np.asarray(x['bounds_mm']).ravel(),x['centre_of_mass_mm']] for x in actual])
va=np.array([x['volume_mm3'] for x in expected]);vb=np.array([x['volume_mm3'] for x in actual]);delta=np.max(np.abs(A[:,None]-B[None,:]),axis=2);vd=np.abs(va[:,None]-vb[None,:])/np.maximum(1,np.abs(va[:,None]))
ii,jj=linear_sum_assignment(delta+vd);assert delta[ii,jj].max()<1e-6 and vd[ii,jj].max()<1e-7
matches=[{'name':parts[i]['name'],'readback_solid_index':int(j),'max_geometry_delta_mm':float(delta[i,j]),'relative_volume_delta':float(vd[i,j])} for i,j in zip(ii,jj)]
for p in parts:
 for k in ['current_source','H8_source']:assert sha(PROJ/p[k]['path_from_project_root'])==p[k]['sha256']
for p in sources:assert sha(PROJ/p['path_from_project_root'])==p['sha256']
c1=next(p for p in parts if p['name']=='ENV_MainPower_C1');assert c1['current_source']==c1['H8_source']
productnames=re.findall(r"PRODUCT\('([^']*)'",out.read_text(encoding='utf-8'))
assert productnames.count(target)==1 and productnames.count('ENV_MainPower_C1')==1
r={'status':'CURRENT_ENGINEERING_CANDIDATE_SINGLE_INTERNAL_E01_REPLACEMENT','scope':'313 engineering solids and allocated envelopes only; not vendor3D, not character freeform whole assembly, not manufacturing release.','baseline':sources,'parts':parts,'entity_count':313,'H9_override_count':1,'H8_non_E01_sources_unchanged':312,'H8_final_C1_preserved':c1['current_source'],'engineering_reports':base['engineering_reports'],'excluded_integrated_features':base['excluded_integrated_features'],'STEP_readback':{'solid_count':313,'all_valid':True,'one_to_one_matches':matches,'max_geometry_delta_mm':float(delta[ii,jj].max()),'max_relative_volume_delta':float(vd[ii,jj].max()),'E01_named_product_count':1,'C1_named_product_count':1},'inputs_unchanged_after_export':True,'current_files':[rec(out),rec(__file__)],'limitations':['No frozen H8 file is overwritten.','Only R3 pure subtraction is current. R1/R2 ribs and thermal-pad failure are excluded.','Current preserves nominal assembly; strength, torque, creep and physical printing remain open.']}
manifest.write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps({'STEP':rec(out),'manifest':rec(manifest),'solids':313},indent=2))

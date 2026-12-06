"""Independently re-import delivered STEP and screen physical pair intersections."""
from pathlib import Path
import cadquery as cq,json,hashlib,itertools,numpy as np
ROOT=Path(__file__).resolve().parent
report=json.loads((ROOT/'evidence/structure-report.json').read_text(encoding='utf-8'))
params=json.loads((ROOT/'parameters.json').read_text(encoding='utf-8'))
loaded={};rows=[]
for p in report['parts']:
    path=ROOT/'output'/p['step'];sh=cq.importers.importStep(str(path)).val();loaded[p['name']]=sh
    delta=abs(sh.Volume()-p['volume_mm3'])
    assert sh.isValid() and len(sh.Solids())==1 and delta<max(.01,p['volume_mm3']*1e-6),json.dumps({'part':p['name'],'valid':sh.isValid(),'solids':len(sh.Solids()),'volume_delta':delta,'original_volume':p['volume_mm3']})
    rows.append({'part':p['name'],'valid_after_step_reimport':True,'solids':1,'volume_delta_mm3':delta,'step_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
nonzero=[];tested=0
physical=[p for p in report['parts'] if p['kind'] in ['structure','seal','reference']]
for a,b in itertools.combinations(physical,2):
    if a['kind']=='reference' and b['kind']=='reference':continue
    sh1=loaded[a['name']];sh2=loaded[b['name']];box1=sh1.BoundingBox();box2=sh2.BoundingBox()
    if any(getattr(box1,axis+'max')<getattr(box2,axis+'min') or getattr(box2,axis+'max')<getattr(box1,axis+'min') for axis in 'xyz'):continue
    tested+=1;v=sh1.intersect(sh2).Volume()
    if v>1e-4:
        intentional={a['name'],b['name']}=={'07_USB_compliant_support_pad','REF_J1_USB_C49261571'}
        nonzero.append({'a':a['name'],'b':b['name'],'overlap_mm3':v,'status':'INTENTIONAL_0.5MM_COMPLIANT_PAD_COMPRESSION_MATERIAL_PENDING' if intentional else 'UNRESOLVED_RIGID_INTERFERENCE'})
source=ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend'
assert hashlib.sha256(source.read_bytes()).hexdigest()==params['approved_h1_sha256']
matrices={}
for name in ['main','audio']:
    m=np.array(params[name]['local_to_world']);assert np.allclose(m[:3,:3].T@m[:3,:3],np.eye(3));assert abs(np.linalg.det(m[:3,:3])-1)<1e-8
    matrices[name]={'right_handed_determinant':float(np.linalg.det(m[:3,:3])),'world_mount_holes_front_face':[(m@np.array([u,v,0,1]))[:3].round(6).tolist() for u,v in params[name]['holes_uv']]}
result={'status':'STEP_REIMPORT_VALID_PHYSICAL_INTERSECTION_REVIEW','step_volume_roundtrip_tolerance_mm3':'max(0.01, original_volume*1e-6); checks exchange precision, not manufacturing tolerance','reimported_parts':rows,'physical_aabb_pairs_tested':tested,'nonzero_physical_pairs':nonzero,'transforms':matrices,'approved_H1_unchanged':True,'not_verified':['Decorative skin watertightness/thickness/assembly hatch','Load path from frame to shoe soles','Centre of gravity and tipping','IDC ribbon routing and minimum bend radius','Thermal/RF/acoustic behaviour','Print tolerances and actual fastener/gasket/speaker clamp land']}
(ROOT/'evidence/independent-step-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'parts':len(rows),'tested':tested,'nonzero':nonzero,'transforms':matrices},ensure_ascii=False))

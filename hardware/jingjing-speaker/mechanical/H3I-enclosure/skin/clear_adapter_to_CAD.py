"""Nominal physical CSG clearance for the three independently identified collisions."""
from pathlib import Path
import trimesh,json,hashlib,numpy as np
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output-delivery';EVI=ROOT/'evidence-delivery'
for p in [OUT,EVI]:p.mkdir(exist_ok=True)
base=ROOT/'output-final/SKIN_rear_transition_adapter_USB_open.stl';source=trimesh.load(base,force='mesh');names=['00_integrated_load_carrier','19_speaker_wire_gland','15_rear_perforated_service_cover'];cutters=[trimesh.load(ROOT.parent/'output/stl'/(n+'.stl'),force='mesh') for n in names]
result=trimesh.boolean.difference([source,*cutters],engine='manifold',check_volume=True)
assert len(result.faces)>0 and result.is_volume and result.is_watertight
components=result.split(only_watertight=False);checks=[]
for n,c in zip(names,cutters):
 hit=trimesh.boolean.intersection([result,c],engine='manifold',check_volume=True);checks.append({'part':n,'remaining_overlap_mm3':float(hit.volume)});assert abs(hit.volume)<.01
path=OUT/'SKIN_transition_final_clearanced.stl';result.export(path);r=trimesh.load(path,force='mesh');assert r.is_watertight and r.is_volume
report={'status':'NOMINAL_CSG_CLEARANCE_OF_IDENTIFIED_THREE_PARTS_NOT_TOLERANCE_RELEASE','source_adapter_sha256':hashlib.sha256(base.read_bytes()).hexdigest(),'CAD_report_sha256':hashlib.sha256((ROOT.parent/'cad-report.json').read_bytes()).hexdigest(),'before_volume_mm3':float(source.volume),'after_volume_mm3':float(result.volume),'faces':len(result.faces),'watertight':bool(r.is_watertight),'connected_component_count':len(components),'components':[{'vertices':len(x.vertices),'faces':len(x.faces),'volume_mm3':float(x.volume),'bounds_mm':x.bounds.tolist()} for x in components],'checks':checks,'output_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'limits':['Nominal zero overlap only; no added tolerance clearance.','If resulting disconnected components exist, they are not automatically a retained/assembled part.','Original decorative source skin is not welded to this adapter; whole-housing printability and seam closure remain unverified.']}
(EVI/'adapter-clearance.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)

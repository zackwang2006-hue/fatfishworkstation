"""Resolve failed meter-scale Blender boolean with closed-solid CSG in millimeters."""
from pathlib import Path
import trimesh,json,hashlib,importlib.metadata
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output-final';EVI=ROOT/'evidence-final'
for p in [OUT,EVI]:p.mkdir(exist_ok=True)
path=ROOT/'output/SKIN_rear_transition_adapter_candidate.stl';m=trimesh.load(path,force='mesh');assert m.is_volume and len(m.faces)>0
cutter=trimesh.creation.box(extents=[18,10,45]);cutter.apply_translation([17.5,25,67.5])
intersection=trimesh.boolean.intersection([m,cutter],engine='manifold',check_volume=True)
result=trimesh.boolean.difference([m,cutter],engine='manifold',check_volume=True)
assert len(result.faces)>0 and result.is_volume and result.is_watertight
balance_error=abs(result.volume-(m.volume-intersection.volume))
assert balance_error<max(1.0,m.volume*.001)
remnant=trimesh.boolean.intersection([result,cutter],engine='manifold',check_volume=True)
assert abs(remnant.volume)<1e-5
dest=OUT/'SKIN_rear_transition_adapter_USB_open.stl';result.export(dest)
read=trimesh.load(dest,force='mesh');assert read.is_watertight and read.is_volume and abs(read.volume-result.volume)<.1
report={'status':'NONEMPTY_CLOSED_ADAPTER_USB_CSG_READBACK_PASS_NOT_FULL_SKIN_JOIN_RELEASE','failed_Blender_boolean':'I2 produced zero polygons; retained in output-I2 and failed inspection log.','engine':'manifold3d '+importlib.metadata.version('manifold3d'),'tool_install_scope':'existing workspace .venv; background pip, no UI/system install','source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'units':'mm','original_volume_mm3':float(m.volume),'removed_USB_intersection_mm3':float(intersection.volume),'result_volume_mm3':float(result.volume),'CSG_volume_balance_error_mm3':float(balance_error),'CSG_balance_tolerance_mm3':max(1.0,float(m.volume)*.001),'result_faces':len(result.faces),'result_watertight':bool(read.is_watertight),'result_connected_components':len(read.split(only_watertight=False)),'USB_solid_remaining_intersection_mm3':float(remnant.volume),'output_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'limitations':['Closed adapter does not weld the open author skin.','Upper-waist anchor mismatch and decorative skin DFM remain pending.','USB plug outer envelope and current blocked native connector are not released.']}
(EVI/'adapter-USB-repair.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)

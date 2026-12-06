"""Retain one connected candidate; archive every unsecured subtraction fragment."""
from pathlib import Path
import trimesh,json,hashlib
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output-delivery';EVI=ROOT/'evidence-delivery';ARCH=EVI/'unsecured-fragments';ARCH.mkdir(exist_ok=True)
path=OUT/'SKIN_transition_final_clearanced.stl';mesh=trimesh.load(path,force='mesh');parts=sorted(mesh.split(only_watertight=False),key=lambda m:m.volume,reverse=True);assert len(parts)==15
main=parts[0];assert main.is_volume and main.is_watertight
target=OUT/'SKIN_transition_I3_main_component.stl';main.export(target);rows=[]
for i,p in enumerate(parts[1:],1):
 dst=ARCH/f'loose_fragment_{i:02d}.stl';p.export(dst);rows.append({'file':str(dst.relative_to(ROOT)),'volume_mm3':float(p.volume),'bounds_mm':p.bounds.tolist(),'sha256':hashlib.sha256(dst.read_bytes()).hexdigest()})
report={'status':'I3_MAIN_COMPONENT_ONLY_REVIEW_CANDIDATE_NOT_COMPLETE_HOUSING','main_volume_mm3':float(main.volume),'main_faces':len(main.faces),'main_watertight':bool(main.is_watertight),'main_connected_components':1,'main_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'removed_unsecured_count':14,'removed_unsecured_total_mm3':sum(p.volume for p in parts[1:]),'removed_unsecured_fragments':rows,'gaps':['Bottom-edge/source-skin interface is not closed after removing loose fragments.','No complete printable exterior shell, tolerance-qualified joint, or aesthetic acceptance.','Nominal overlap removal must not be called mechanical strength or assembly clearance validation.']}
(EVI/'I3-main-component-selection.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='removed_unsecured_fragments'}),flush=True)

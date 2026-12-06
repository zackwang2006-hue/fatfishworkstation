from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
ROOT=Path(__file__).resolve().parent;PROJECT=ROOT.parent.parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
frozen=json.loads((ROOT.parent/'H1/artifact-manifest.json').read_text(encoding='utf-8-sig'))
for row in frozen['files']:
    p=ROOT.parent/'H1'/row['path'];assert p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
documents=[]
for relative in ['sources/pdf/speaker-40mm-c50387224.pdf','sources/pdf/usb-vertical-c49261571.pdf','sources/pdf/idc-c9144.pdf','sources/pdf/zts6216-datasheet.pdf','sources/h1-idc-mate/C2803444.pdf','requirements/h1-main-placement-proposal.json','requirements/h2a-idc-harness-proposal.json','verification/h1/microphone-native-footprint-review.json','verification/h1/j1-manufacturing-audit/j1-native-geometry.json']:
    p=PROJECT/relative
    if p.exists():documents.append({'project_relative_path':relative,'bytes':p.stat().st_size,'sha256':sha(p)})
(ROOT/'evidence/component-drawing-evidence.json').write_text(json.dumps({'read_only_borrowed_sources':documents,'drawing_findings':{'speaker':'40±0.2 diameter,6.3±0.2 overall depth,16.3±0.2 magnet diameter; clamp land unspecified','usb':'H13 top-entry,12x5 footprint bounding envelope,13mm extension from board back','idc':'Actual native footprint orientation plus manufacturer dimensions; drawing tolerance is larger than layer48 on one side','mic':'1.85x2.75x1.00 ±0.1; H2A uses native180deg to realize port offset(0,-0.625)'},'not_an_external_source_instruction':'Only technical data was used; source assets/scripts were not executed'},ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for sub in ['output','preview']:
    files.extend(p for p in (ROOT/sub).rglob('*') if p.is_file() and p.suffix!='.blend1')
files.extend(p for p in ROOT.iterdir() if p.is_file() and p.name!='artifact-manifest.json')
files.extend(p for p in (ROOT/'evidence').iterdir() if p.is_file())
manifest={'revision':'MECH-H2A-20261205','status':'INTERNAL_ENGINEERING_PROTOTYPE_NOT_PRINTABLE_CHARACTER_ASSEMBLY','created_utc':datetime.now(timezone.utc).isoformat(),'approved_H1_all_frozen_artifacts_unchanged':True,'load_path_to_ground':'NOT_BUILT; see H2B proposal','mic_native_rotation_required_deg':180,'mic_native_readback':'VERIFIED_A_SIDE_180_DEGREES_PORT_POSITION_ONLY_DFM_NOT_RELEASED','usb_release':'C49261571_NATIVE_LOCATOR_TO_SHELL_COPPER_MANUFACTURING_BLOCKED_H2A_GEOMETRY_CANDIDATE_ONLY','cad_and_mesh_units':'STEP/STL mm; Blender m with millimetre display','critical_open_items':['Decorative shell thickening/splitting/ports','Frame-to-shoes continuous load path and tipping','27x1.2mm actual ribbon route and exact mate fit','J1 connector replacement/approved footprint and revised USB support if required','Mic copper/stencil DFM and final sealed ports','Fasteners/gaskets/speaker clamp land/thermal/acoustic/RF qualification'],'files':[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(set(files))]}
(ROOT/'artifact-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'files':len(manifest['files']),'approved_H1_unchanged':True,'assembly_step_bytes':(ROOT/'output/H2A_internal_engineering_assembly.step').stat().st_size,'blend_bytes':(ROOT/'output/H2A_approved_skin_internal_assembly.blend').stat().st_size},ensure_ascii=False))

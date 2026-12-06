from pathlib import Path
import json,hashlib,trimesh,shutil
R=Path(__file__).resolve().parent;rows=[]
for n in ['H5_skirt_shell_clearance','H5_torso_front_integrated_clearance','H5_torso_rear_clearance','H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel']:
 p=R/'output'/(n+'.stl');m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1;rows.append({'name':n,'path':str(p.relative_to(R)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'closed_components':1})
repairs=['continuous-mic-airways-repair','bonded-relief-local-clearance-repair','rear-torso-service-path-repair','bezel-service-path-repair','mute-nudge-access-repair','lower-service-extension','tray-ear-cover-extension','audio-service-path-repair','extended-closure-joints-repair']
rp=R/'evidence/finished-cover-parts-report.json';d=json.loads(rp.read_text());d.update({'cover_sha256':rows[3]['sha256'],'cover_volume_mm3':rows[3]['volume_mm3'],'bezel_sha256':rows[4]['sha256'],'current_repairs':[n+'.json'for n in repairs]});rp.write_text(json.dumps(d,indent=2))
(R/'evidence/current-shell-parts.json').write_text(json.dumps({'status':'CLOSED_ENGINEERING_PARTS_NOT_WHOLE_CHARACTER_PRINT_RELEASE','physical_print_parts':rows,'ordered_repair_evidence':[{'path':'evidence/'+n+'.json','sha256':hashlib.sha256((R/'evidence'/(n+'.json')).read_bytes()).hexdigest()}for n in repairs],'stage_reports_note':'Earlier interface/clearance reports retain their actual stage hashes. This file identifies the current repaired geometry; do not confuse former stages with frozen outputs.'},indent=2))
# Preserve the old 109-hole assembly and render evidence before the final refresh.
H=R/'evidence/history-109-grille/assembly';H.mkdir(exist_ok=True)
for rel in ['output/Jingjing_H5_closed_body_review_candidate.blend','output/Jingjing_H5_closed_body_review_candidate.glb',*[f'preview/H5_{n}.png'for n in ['front','rear','side','internal']],'evidence/final-H5-readback.json','evidence/H5-source-assembly.json']:
 p=R/rel
 if p.exists() and not (H/p.name).exists():shutil.copy2(p,H/p.name)
print('FINAL_SHELL_METADATA_READY',len(rows))

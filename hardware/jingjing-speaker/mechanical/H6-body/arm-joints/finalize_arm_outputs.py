from pathlib import Path
import trimesh,json,hashlib,shutil,numpy as np
R=Path(__file__).resolve().parent;H=R.parents[2];B=R.parent;V=R/'trial-08';O=R/'output';C=R/'construction/roundtrip-fragments';O.mkdir(exist_ok=True);C.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest(); rows=[]
names={'H6_front_torso_with_arm_seats_trial08':'H6_front_torso_arm_mount','H6_rear_torso_central_service_trial08':'H6_rear_torso_arm_service','H6_Left_arm_two_key_M2_candidate':'H6_Left_arm_two_key_M2','H6_Right_arm_two_key_M2_candidate':'H6_Right_arm_two_key_M2'}
for source,name in names.items():
 p=V/'output'/(source+'.stl');m=trimesh.load_mesh(p,process=True);parts=sorted(m.split(only_watertight=False),key=lambda q:abs(q.volume),reverse=True);main=parts[0];fr=[]
 for i,a in enumerate(parts[1:],1):
  q=C/(name+'_raw_residual_'+str(i)+'.stl');a.export(q);fr.append({'path':q.relative_to(H).as_posix(),'sha256':sha(q),'faces':len(a.faces),'watertight':bool(a.is_watertight),'signed_volume_diagnostic_mm3':float(a.volume),'bounds_mm':a.bounds.tolist()})
 assert all((abs(a.volume)<.001 or (not a.is_watertight and len(a.faces)<=2 and a.area<.02)) for a in parts[1:]),(name,'significant residual')
 assert main.is_watertight and main.is_winding_consistent and main.is_volume,(name,'main not closed',len(parts))
 q=O/(name+'.stl');main.export(q);re=trimesh.load_mesh(q,process=True);cc=re.split(only_watertight=False)
 assert len(cc)==1 and re.is_volume and re.is_watertight,(name,'roundtrip failed')
 rows.append({'name':name,'path':q.relative_to(H).as_posix(),'sha256':sha(q),'source':p.relative_to(H).as_posix(),'source_sha256':sha(p),'closed':True,'components':1,'volume_mm3':float(re.volume),'com_mm':re.center_mass.tolist(),'bounds_mm':re.bounds.tolist(),'removed_disconnected_raw_residuals':fr,'operation':'Retain largest already-watertight source component; explicitly archive disconnected zero-volume STL residual facets. No remesh/vertex relocation/visual smoothing.'})
# Exact nominal hardware built by CAD; shell print solids are not duplicated in hardware assembly.
HW=B/'arm-hardware';HW.mkdir(exist_ok=True);hardware=[]
for side in ['Left','Right']:
 for what in ['M2_nut','M2x6_screw']:
  name='H6_'+side+'_arm_'+what
  for ext in ['stl','step']:shutil.copy2(V/'construction'/(side+'_'+what+'.'+ext),HW/(name+'.'+ext))
  m=trimesh.load_mesh(HW/(name+'.stl'));hardware.append({'name':name,'kind':'steel','material':'A2 stainless candidate','role':'physical','density_g_cm3':7.9,'volume_mm3':float(m.volume),'mass_estimate_g':float(m.volume)*.0079,'com_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'color':[.05,.05,.055],'note':'Nominal M2 AF4x1.6 nut or ISO4762-like M2x6 OD3.8 head2 AF1.5; no helical thread, actual tolerance/torque/procurement pending.','sha256':sha(HW/(name+'.stl')),'step_sha256':sha(HW/(name+'.step'))})
(B/'arm-hardware-report.json').write_text(json.dumps({'revision':'H6-arm-M2-01','parts':hardware,'print_solids_counted_elsewhere':True,'limits':['Thread engagement nominal1.6mm; actual screw length/nut tolerance and resin-compatible torque require qualification.']},indent=2),encoding='utf8')
(R/'evidence/final-STL-roundtrip.json').write_text(json.dumps({'status':'PASS_TRUE_SINGLE_WATERTIGHT_STL_READBACK','parts':rows,'hardware_report_sha256':sha(B/'arm-hardware-report.json')},indent=2),encoding='utf8');print(json.dumps({'parts':[(r['name'],r['sha256'],len(r['removed_disconnected_raw_residuals']))for r in rows]},indent=2))

from pathlib import Path
import trimesh,json,hashlib,shutil
R=Path(__file__).resolve().parent;B=R.parent;H=R.parents[2];O=R/'output';C=R/'construction/final-residuals';O.mkdir(exist_ok=True);C.mkdir(parents=True,exist_ok=True);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();rows=[]
for name in ['H6_face_core_with_rear_hair_lock','H6_rear_hair_keyed_M2']:
 p=R/'trial-05/output'/(name+'.stl');m=trimesh.load_mesh(p,process=True);cs=sorted(m.split(only_watertight=False),key=lambda a:abs(a.volume),reverse=True);fr=[]
 for i,a in enumerate(cs[1:]):
  q=C/(name+'_residual_'+str(i)+'.stl');a.export(q);assert abs(a.volume)<1e-8 and a.area<1e-7;fr.append({'path':q.relative_to(H).as_posix(),'sha256':sha(q),'faces':len(a.faces),'area_mm2':float(a.area),'signed_volume_diagnostic_mm3':float(a.volume)})
 main=cs[0];assert main.is_volume and main.is_watertight and main.is_winding_consistent
 q=O/(name+'.stl');main.export(q);re=trimesh.load_mesh(q,process=True);assert re.is_volume and re.is_watertight and len(re.split(only_watertight=False))==1
 rows.append({'name':name,'path':q.relative_to(H).as_posix(),'sha256':sha(q),'source':p.relative_to(H).as_posix(),'source_sha256':sha(p),'closed':True,'components':1,'volume_mm3':float(re.volume),'com_mm':re.center_mass.tolist(),'bounds_mm':re.bounds.tolist(),'removed_zero_area_STL_residuals':fr})
HW=B/'hair-hardware';HW.mkdir(exist_ok=True);hw=[]
for what in ['hair_M2_nut','hair_M2x10_screw']:
 name='H6_'+what
 for ext in ['stl','step']:shutil.copy2(R/'trial-04/construction'/(what+'.'+ext),HW/(name+'.'+ext))
 m=trimesh.load_mesh(HW/(name+'.stl'));assert m.is_volume
 hw.append({'name':name,'kind':'steel','material':'A2 stainless candidate','role':'physical','density_g_cm3':7.9,'volume_mm3':float(m.volume),'mass_estimate_g':float(m.volume)*.0079,'com_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'color':[.02,.02,.03],'note':'Nominal M2 AF4x1.6 nut/M2x10 socket head OD3.8x2 AF1.5; nonhelical thread, actual purchase tolerance and resin torque unqualified. Recessed black finish candidate.','sha256':sha(HW/(name+'.stl')),'step_sha256':sha(HW/(name+'.step'))})
(B/'hair-hardware-report.json').write_text(json.dumps({'revision':'H6-rear-hair-M2-01','parts':hw,'print_solids_counted_elsewhere':True},indent=2));(R/'evidence/final-STL-roundtrip.json').write_text(json.dumps({'status':'TWO_TRUE_SINGLE_WATERTIGHT_STL','parts':rows,'hardware_report_sha256':sha(B/'hair-hardware-report.json')},indent=2));print([(r['name'],r['sha256'],r['volume_mm3'])for r in rows])

from geometry_core import *
import shutil,datetime
B=R.parent;p=R/'current-print-parts.json';j=json.loads(p.read_text());stamp=datetime.datetime.now().strftime('%Y%m%dT%H%M%S');hist=R/'construction/index-history';hist.mkdir(exist_ok=True);shutil.copy2(p,hist/(stamp+'_current-print-parts.json'))
updates={'torso_front':B/'joints/output/H6_front_dressed_roundtrip.stl','rear_cover':O/'H6_curved_cover_actual_fastener_clearance.stl','left_arm':O/'H6_Left_arm_with_shoulder_fragment.stl','right_arm':O/'H6_Right_arm_with_shoulder_fragment.stl'}
for row in j['print_parts']:
 if row['logical_id']not in updates:continue
 source=updates[row['logical_id']];out=R/row['path'];shutil.copy2(source,out);m=trimesh.load_mesh(out);assert m.is_volume;gs=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy');assert len(gs)==1
 row.update({'sha256':sha(out),'source_path':str(source),'source_sha256':sha(source),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'mass_estimate_g':float(m.volume)*.00115})
j['stage']='P01 final skirt pending root; P02/P04 and sleeves updated after actual interference fixes';p.write_text(json.dumps(j,indent=2));print(sha(p),flush=True)

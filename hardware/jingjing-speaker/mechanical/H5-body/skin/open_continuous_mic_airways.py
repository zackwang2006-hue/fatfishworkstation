"""After all ribs/cradle fusions, subtract the AIR volume independently of the hollow silicone boot solid."""
from pathlib import Path
import trimesh,numpy as np,json,hashlib,shutil,manifold3d as md
R=Path(__file__).resolve().parent;p=R/'output/H5_torso_front_integrated_clearance.stl';H=R/'evidence/history-mic-air-core';H.mkdir(exist_ok=True);backup=H/'front_before_continuous_airway.stl'
if not backup.exists():shutil.copy2(p,backup)
else:shutil.copy2(p,H/'failed_exact_coincident_bore.stl')
shell=trimesh.load_mesh(backup);pose=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text())
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
cuts=[];rows=[]
for q in pose['placements']:
 T=np.array(q['board_local_to_world']);ls=[]
 for radius,w0,w1 in[(.72,1.20,1.67),(1.62,1.63,2.92),(1.02,2.88,10.)]:
  L=np.eye(4);L[:3,3]=[3,5.125,(w0+w1)/2];c=trimesh.creation.cylinder(radius,w1-w0,sections=96,transform=T@L);cuts.append(c);ls.append({'radius':radius,'w0':w0,'w1':w1})
 rows.append({'side':q['side'],'air_segments':ls})
result=md.Manifold.batch_boolean([man(shell),*[man(c)for c in cuts]],md.OpType.Subtract).simplify(.003);m=result.to_mesh64();out=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts,process=False);out.merge_vertices(digits_vertex=10);out.export(p,file_type='stl_ascii');v=trimesh.load_mesh(p,process=True);cc=v.split(only_watertight=False);print('AIRWAY_RELOAD',v.is_volume,len(cc),v.volume);assert v.is_volume and len(cc)==1
overlaps=[max(0.,md.Manifold.batch_boolean([man(v),man(c)],md.OpType.Intersect).volume())for c in cuts]
(R/'evidence/continuous-mic-airways-repair.json').write_text(json.dumps({'status':'CONTINUOUS_AIR_VOLUME_ACTUALLY_SUBTRACTED_FROM_FINAL_FUSED_FRONT','before_sha256':hashlib.sha256((H/'front_before_continuous_airway.stl').read_bytes()).hexdigest(),'front_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'volume_mm3':float(v.volume),'removed_volume_mm3':float(shell.volume-v.volume),'closed_connected_boundaries':1,'placements':rows,'air_volume_intersections_mm3':overlaps,'limits':['Independent axial ray and full interval section checks still required.','Nominal tube and ring contact are not seal pressure or acoustic response validation.']},indent=2));print('AIR_VOLUME_INTERSECTIONS',overlaps)

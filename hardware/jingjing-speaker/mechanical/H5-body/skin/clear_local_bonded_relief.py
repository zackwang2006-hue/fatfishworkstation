"""Remove the diagnosed real glue/skin micro-overlap locally; keep the existing pass/fail threshold."""
from pathlib import Path
import trimesh,numpy as np,manifold3d as md,json,hashlib,shutil
R=Path(__file__).resolve().parent;p=R/'output/H5_torso_front_integrated_clearance.stl';gp=R.parent/'harness/H5_MicLeft_bonded_wire_relief_1.stl';H=R/'evidence/history-left-bonded-relief';H.mkdir(exist_ok=True);backup=H/'front_before_local_glue_clearance.stl'
if not backup.exists():shutil.copy2(p,backup)
front=trimesh.load_mesh(backup);glue=trimesh.load_mesh(gp)
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
fm=man(front);gm=man(glue);before=md.Manifold.batch_boolean([fm,gm],md.OpType.Intersect);copies=[gm]
for k in range(3):
 for sign in[-1,1]:copies.append(gm.translate((np.eye(3)[k]*sign*.02).tolist()))
cutter=md.Manifold.batch_boolean(copies,md.OpType.Add);q=md.Manifold.batch_boolean([fm,cutter],md.OpType.Subtract).to_mesh64();out=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);out.merge_vertices(digits_vertex=10);out.export(p,file_type='stl_ascii');out=trimesh.load_mesh(p,process=True);cc=out.split(only_watertight=False);print('LOCAL_GLUE_RELOAD',out.is_volume,len(cc),out.volume);assert out.is_volume and len(cc)==1;after=md.Manifold.batch_boolean([man(out),gm],md.OpType.Intersect)
(R/'evidence/bonded-relief-local-clearance-repair.json').write_text(json.dumps({'status':'LOCAL_BONDED_RELIEF_OVERLAP_REMOVED_NO_CONTACT_EXEMPTION_ADDED','before_front_sha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'front_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'glue_sha256':hashlib.sha256(gp.read_bytes()).hexdigest(),'initial_overlap_mm3':float(before.volume()),'final_overlap_mm3':float(after.volume()),'axis_shift_clearance_mm':.02,'final_volume_mm3':float(out.volume),'closed_components':1,'no_global_mesh_simplification_in_this_repair':True},indent=2));print('LOCAL_GLUE_CLEARED',before.volume(),after.volume(),hashlib.sha256(p.read_bytes()).hexdigest())

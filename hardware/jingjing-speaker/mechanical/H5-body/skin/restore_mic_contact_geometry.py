"""Restore exact source cradle bearing faces after Boolean surface simplification; archive prior variant."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh,manifold3d as md,shutil
R=Path(__file__).resolve().parent;p=R/'output/H5_torso_front_integrated_clearance.stl';H=R/'evidence/history-cradle-contact-restoration';H.mkdir(exist_ok=True);backup=H/'front_before_unsimplified_union.stl'
if not backup.exists():shutil.copy2(p,backup)
else:shutil.copy2(p,H/'failed_unsimplified_roundtrip.stl')
shell=trimesh.load_mesh(backup)
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
cradles=[trimesh.load_mesh(R.parent/'harness'/f'H5_Mic{s}_MIC_front_cradle.stl')for s in ['Left','Right']];q=md.Manifold.batch_boolean([man(shell),*[man(m)for m in cradles]],md.OpType.Add).simplify(.0001).to_mesh64();m=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);m.merge_vertices(digits_vertex=10);m.export(p,file_type='stl_ascii');m=trimesh.load_mesh(p,process=True);print(m.is_volume,len(m.split(only_watertight=False)),m.volume);assert m.is_volume and len(m.split(only_watertight=False))==1
rows=[]
for c in cradles:
 d=md.Manifold.batch_boolean([man(c),man(m)],md.OpType.Subtract);rows.append(float(d.volume()))
(R/'evidence/cradle-restoration-readback.json').write_text(json.dumps({'front_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'closed':True,'volume_mm3':float(m.volume),'cradle_minus_final_volume_mm3':rows,'method':'64bit union with original world cradle meshes;0.0001mm numerical surface simplification'},indent=2));print(rows)

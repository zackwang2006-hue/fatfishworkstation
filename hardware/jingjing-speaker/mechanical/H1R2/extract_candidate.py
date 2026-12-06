"""Read-only candidate mesh extraction in mm, not a solid shell fit assertion."""
import bpy,numpy as np,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
scene=bpy.data.scenes['R2_A'];arrays={};rows=[]
for index,obj in enumerate(o for o in scene.objects if o.type=='MESH' and 'source_object' in o):
 mesh=obj.data;mesh.calc_loop_triangles();v=np.array([tuple(obj.matrix_world@v.co) for v in mesh.vertices])*1000;f=np.array([tuple(t.vertices) for t in mesh.loop_triangles],dtype=np.int32);key=f'mesh_{index:02d}';arrays[key+'_vertices']=v;arrays[key+'_faces']=f
 rows.append({'key':key,'name':obj.name,'source':obj['source_object'],'vertices':len(v),'triangles':len(f),'bounds_mm':[v.min(0).tolist(),v.max(0).tolist()]})
np.savez_compressed(ROOT/'evidence/A_iteration1_meshes.npz',**arrays)
report={'status':'EXTERIOR_CHARACTER_MESH_NOT_HOLLOWED_NOT_SOLID_SHELL','coordinates':'X right, Y rear, Z up; mm; front -Y','source_blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'meshes':rows}
(ROOT/'evidence/A_iteration1_meshes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('A_MESH_READ_ONLY_EXTRACTION_COMPLETE')

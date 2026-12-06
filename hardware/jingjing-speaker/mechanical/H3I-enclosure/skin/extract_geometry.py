"""Read current R3e in background; export exact world-mm mesh geometry only."""
import bpy,numpy as np,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
for p in [ROOT/'input',ROOT/'evidence',ROOT/'preview'] :p.mkdir(parents=True,exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
path=Path(bpy.data.filepath);sha=hashlib.sha256(path.read_bytes()).hexdigest();assert sha=='eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413'
arrays={};rows=[]
for i,o in enumerate(o for o in bpy.context.scene.objects if o.type=='MESH' and 'source_object' in o):
 o.data.calc_loop_triangles();v=np.array([tuple(o.matrix_world@x.co) for x in o.data.vertices])*1000;f=np.array([tuple(t.vertices) for t in o.data.loop_triangles],dtype=np.int32);k=f'mesh_{i:02d}';arrays[k+'_vertices']=v;arrays[k+'_faces']=f;rows.append({'key':k,'source':o['source_object'],'vertices':len(v),'triangles':len(f),'bounds_mm':[v.min(0).tolist(),v.max(0).tolist()]})
np.savez_compressed(ROOT/'input/R3e_actual_meshes.npz',**arrays)
(ROOT/'input/R3e_actual_meshes.json').write_text(json.dumps({'status':'EXACT_R3E_SURFACES_NOT_HOLLOWED','source_blend':str(path),'source_sha256':sha,'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'coordinates':'X right; Y rear; Z up; mm; front -Y','meshes':rows},indent=2),encoding='utf-8')
print('R3E_EXACT_MESH_EXTRACTION',len(rows),flush=True)

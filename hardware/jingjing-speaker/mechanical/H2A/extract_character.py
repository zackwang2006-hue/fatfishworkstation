"""Read approved H1 without saving it; export actual mesh positions for section checks."""
import bpy, numpy as np, json, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
(ROOT/'input').mkdir(exist_ok=True); (ROOT/'evidence').mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
scene=bpy.data.scenes['H1_SourceDerived_Q_220mm']; arrays={}; rows=[]
for index,obj in enumerate(o for o in scene.objects if o.type=='MESH' and 'source_object' in o):
    mesh=obj.data; mesh.calc_loop_triangles()
    vertices=np.array([tuple(obj.matrix_world@v.co) for v in mesh.vertices],dtype=np.float64)*1000
    faces=np.array([tuple(t.vertices) for t in mesh.loop_triangles],dtype=np.int32)
    key=f'mesh_{index:02d}';arrays[key+'_vertices']=vertices;arrays[key+'_faces']=faces
    rows.append({'key':key,'name':obj.name,'source':obj['source_object'],'vertices':len(vertices),'triangles':len(faces),'bounds_mm':[vertices.min(axis=0).tolist(),vertices.max(axis=0).tolist()]})
np.savez_compressed(ROOT/'input/H1_character_meshes.npz',**arrays)
source=ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend'
report={'status':'READ_ONLY_APPROVED_H1','source_file':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'coordinates':'X right; Y rear; Z up; mm; front -Y','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'meshes':rows}
(ROOT/'input/H1_character_meshes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('H2A_MESH_EXTRACTION '+str(len(rows))+' meshes; source not saved or modified')

import bpy,json,numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent
for name in ['evidence','preview-low','output']:(ROOT/name).mkdir(parents=True,exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data;m.calc_loop_triangles();v=np.array([tuple(o.matrix_world@v.co) for v in m.vertices])*1000;f=np.array([tuple(t.vertices) for t in m.loop_triangles]);parent=list(range(len(v)))
def root(i):
 while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
 return i
for a,b in m.edge_keys:
 a=root(a);b=root(b)
 if a!=b:parent[b]=a
components={}
for i in range(len(v)):components.setdefault(root(i),[]).append(i)
report=[]
for j,inds in enumerate(sorted(components.values(),key=len,reverse=True)):
 pts=v[inds];materials=sorted(set(p.material_index for p in m.polygons if any(i in set(inds) for i in p.vertices)))
 report.append({'id':j,'count':len(inds),'min_mm':pts.min(0).tolist(),'max_mm':pts.max(0).tolist(),'materials':materials,'indices':inds})
(ROOT/'evidence/head-components.json').write_text(json.dumps({'meshes':report,'materials':[x.name for x in m.materials]},indent=2),encoding='utf-8')
np.savez_compressed(ROOT/'evidence/old_head.npz',vertices_mm=v,faces=f)
for view,angle in [('front',0),('threequarter',25)]:
 import math
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low'/('OLD_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
print('HEAD_INSPECT_COMPLETE',[(r['id'],r['count'],r['min_mm'],r['max_mm']) for r in report],flush=True)

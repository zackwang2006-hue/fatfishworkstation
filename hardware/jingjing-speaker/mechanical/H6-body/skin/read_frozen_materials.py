import bpy,json,hashlib,numpy as np
from pathlib import Path
R=Path(__file__).resolve().parent;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute;rows=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH' or not('source_object'in o or 'source_parent'in o):continue
 m=o.data;stats=[]
 for i,mat in enumerate(m.materials):
  faces=[p for p in m.polygons if p.material_index==i];ids=sorted({vi for p in faces for vi in p.vertices});v=np.array([tuple(o.matrix_world@m.vertices[vi].co)for vi in ids])*1000;stats.append({'slot':i,'name':mat.name if mat else None,'faces':len(faces),'vertices':len(ids),'bounds_mm':[v.min(0).tolist(),v.max(0).tolist()]if len(v)else None,'alpha_mode':getattr(mat,'surface_render_method',None)if mat else None})
 rows.append({'object':o.name,'source':o.get('source_object',o.get('source_parent')),'material_groups':stats})
(R/'evidence/frozen-material-groups.json').write_text(json.dumps({'source_blend':bpy.data.filepath,'sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'rows':rows},indent=2));print('MATERIAL_INVENTORY_READY',flush=True)

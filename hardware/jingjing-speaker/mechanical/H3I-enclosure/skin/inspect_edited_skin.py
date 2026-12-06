"""Independent assembled-file skin snapshot and conservative surface overlap screen."""
import bpy,json,numpy as np,hashlib
from pathlib import Path
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
chars=[o for o in bpy.context.scene.objects if o.type=='MESH' and 'source_object' in o];refs=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.get('kind')=='reference'];arrays={};rows=[];bvhs={}
for index,o in enumerate(chars+[bpy.data.objects['SKIN_rear_transition_adapter_candidate']]):
 m=o.data;m.calc_loop_triangles();v=np.array([tuple(o.matrix_world@x.co) for x in m.vertices])*1000;f=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int32);key=f'mesh_{index:02d}';arrays[key+'_vertices']=v;arrays[key+'_faces']=f;name=o.get('source_object',o.name);rows.append({'key':key,'source':name,'vertices':len(v),'triangles':len(f),'bounds_mm':[v.min(0).tolist(),v.max(0).tolist()]});bvhs[name]=BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True,epsilon=.001)
np.savez_compressed(ROOT/'evidence/edited_skin_meshes.npz',**arrays)
overlaps=[]
for o in refs:
 m=o.data;m.calc_loop_triangles();v=np.array([tuple(o.matrix_world@x.co) for x in m.vertices])*1000;f=np.array([tuple(t.vertices) for t in m.loop_triangles]);b=BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True,epsilon=.001)
 for row in rows:
  bounds=np.array(row['bounds_mm'])
  if np.any(np.minimum(bounds[1],v.max(0))-np.maximum(bounds[0],v.min(0))<0):continue
  hits=b.overlap(bvhs[row['source']])
  if hits:overlaps.append({'reference':o.name,'skin':row['source'],'overlapping_surface_triangle_pairs':len(hits),'sample_face_pairs':[list(x) for x in hits[:8]]})
report={'status':'EDITED_SKIN_SURFACE_SCREEN_NOT_SOLID_OR_FULL_PCB_FIT_CERTIFICATION','blend':str(Path(bpy.data.filepath)),'blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'coordinates':'world mm; X right/Y rear/Z up','character_scale':1.2,'CAD_physical_scale':1.0,'meshes':rows,'reference_vs_skin_BVH_overlap_candidates':overlaps,'limitations':['BVH overlap is a surface intersection candidate screen, not measured solid penetration volume.','No overlap cannot prove enclosure containment, wall margin or all PCB component placement.','Original source skins and new joins are not a qualified watertight exterior shell.']}
(ROOT/'evidence/edited_skin_meshes.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('EDITED_SKIN_SNAPSHOT',len(rows),'REF_SKIN_OVERLAPS',overlaps,flush=True)

import bpy,ast,json,hashlib,numpy as np,struct
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'evidence';O=R/'output';s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
defs=ast.parse((R/'derive_tail_scene.py').read_text()).body;exec(compile(ast.Module(body=[n for n in defs if isinstance(n,ast.FunctionDef)and n.name=='identity'],type_ignores=[]),'identity','exec'))
r=json.loads((E/'scene-derivation-R4.json').read_text());p=next(o for o in s.objects if o.get('part_id')=='P04');assert identity(p)==r['target_P04']
for name,expected in r['unchanged_mesh_objects'].items():assert identity(bpy.data.objects[name])==expected,name
w=np.load(E/'P04-vertex-warp-R4.npz');f=np.array([q.vertices[:]for q in p.data.polygons]);lo=np.full(len(p.data.vertices),len(w['target_vertices_mm']),dtype=np.int64);hi=np.full(len(p.data.vertices),-1,dtype=np.int64)
np.minimum.at(lo,f.reshape(-1),w['faces'].reshape(-1));np.maximum.at(hi,f.reshape(-1),w['faces'].reshape(-1));assert np.array_equal(lo,hi)
actual=np.array([v.co[:]for v in p.data.vertices])*1000;err=float(np.linalg.norm(actual-w['target_vertices_mm'][lo],axis=1).max());assert err<.0001
assert p['source_stl_sha256']==sha(O/'H6T_P04_tail_enlarged_R4.stl');assert identity(p)['uv_sha256']==r['source_P04']['uv_sha256']
packed=[]
for im in bpy.data.images:
 if im.source=='FILE'and(im.packed_file or len(im.packed_files)):
  if not im.has_data:assert len(im.pixels)>0;float(im.pixels[0])
  assert im.has_data;packed.append(im.name)
glb=O/'Jingjing_H6T_tail_R4_review_candidate.glb';raw=glb.read_bytes();magic,ver,length=struct.unpack_from('<4sII',raw);assert magic==b'glTF'and ver==2 and length==len(raw);n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);assert all('uri'not in im and'bufferView'in im for im in g.get('images',[]))
mesh_nodes=[x for x in g['nodes']if'mesh'in x];assert set(x['name']for x in mesh_nodes)==set(r['exported_mesh_nodes']);pn=[x for x in mesh_nodes if x.get('extras',{}).get('part_id')=='P04'];assert len(pn)==1 and pn[0]['extras']['source_stl_sha256']==sha(O/'H6T_P04_tail_enlarged_R4.stl')
tri=sum(g['accessors'][q['indices']]['count']//3 for q in g['meshes'][pn[0]['mesh']]['primitives']);assert tri==len(w['faces'])
assert sha(Path(r['baseline_blend']))==r['baseline_sha256']
report={'status':'PASS_LOCAL_SAVED_SCENE_SOURCE_UV_AND_OTHER_MESH_IDENTITY_SCOPE','blend_sha256':sha(Path(bpy.data.filepath)),'glb_sha256':sha(glb),'P04_sha256':sha(O/'H6T_P04_tail_enlarged_R4.stl'),'P04_max_import_quantization_mm':err,'P04_UV_and_materials_preserved':True,'P04_triangle_count_in_GLB':tri,'unchanged_other_mesh_count':len(r['unchanged_mesh_objects']),'packed_image_count':len(packed),'glb_embedded_images':len(g.get('images',[])),'exported_mesh_nodes':len(mesh_nodes),'frozen_H6_baseline_unchanged':True,'limits':['Local geometry and saved-file integrity only; use the separate independent tail clearance/air/service/mass reports. No manufacturing or acoustic release.']}
(E/'H6T-readback.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

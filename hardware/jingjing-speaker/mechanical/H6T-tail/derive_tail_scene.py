"""Headless, exact frozen H6 scene; change only P04 vertex coordinates and binding."""
import bpy,json,hashlib,numpy as np,math
from pathlib import Path
from mathutils import Vector
from mathutils.kdtree import KDTree
R=Path(__file__).resolve().parent;E=R/'evidence';O=R/'output';P=R/'preview';P.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();baseline=Path(bpy.data.filepath)
assert sha(baseline)=='ab09a1fae27045f9faf65965de2eaf215758cff8c439521bff1cd36e8e46e2e5'
s=bpy.context.scene;part=next(o for o in s.objects if o.get('part_id')=='P04');warp=np.load(E/'P04-vertex-warp-R4.npz');source=warp['source_vertices_mm'];target=warp['target_vertices_mm']
def identity(o):
 m=o.data;v=np.empty(len(m.vertices)*3,dtype='<f4');m.vertices.foreach_get('co',v);f=np.empty(len(m.loops),dtype='<i4');m.loops.foreach_get('vertex_index',f);uv=np.empty(len(m.uv_layers.active.data)*2,dtype='<f4')if m.uv_layers.active else np.empty(0,dtype='<f4')
 if m.uv_layers.active:m.uv_layers.active.data.foreach_get('uv',uv)
 return {'geometry_sha256':hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest(),'uv_sha256':hashlib.sha256(uv.tobytes()).hexdigest(),'matrix_world':[[float(x)for x in row]for row in o.matrix_world],'materials':[x.name if x else None for x in m.materials]}
unchanged_before={o.name:identity(o)for o in s.objects if o.type=='MESH'and o!=part};oldpart=identity(part)
actual_faces=np.array([p.vertices[:]for p in part.data.polygons]);assert actual_faces.shape==warp['faces'].shape
# Use exact shared triangle-corner correspondence, not float32 KD nearest ties
# among the original ASCII STL's nearly coincident seam vertices.
lo=np.full(len(part.data.vertices),len(source),dtype=np.int64);hi=np.full(len(part.data.vertices),-1,dtype=np.int64)
np.minimum.at(lo,actual_faces.reshape(-1),warp['faces'].reshape(-1));np.maximum.at(hi,actual_faces.reshape(-1),warp['faces'].reshape(-1));assert np.array_equal(lo,hi)
mapping=lo;errors=np.linalg.norm(np.array([v.co[:]for v in part.data.vertices])*1000-source[mapping],axis=1).tolist();assert max(errors)<.0001,max(errors);assert np.array_equal(mapping[actual_faces],warp['faces'])
cam=s.camera;s.render.resolution_x=750;s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=16;s.render.threads_mode='FIXED';s.render.threads=4;s.render.image_settings.file_format='PNG';cam.data.type='ORTHO';cam.data.ortho_scale=.39;aim=Vector((0,.008,.14))
def render_pair(stage):
 for label,angle,elev in [('rear',180,.03),('threequarter',25,.10)]:
  a=math.radians(angle);cam.location=aim+Vector((math.sin(a),-math.cos(a),elev))*.8;cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(P/(stage+'_'+label+'.png'));bpy.ops.render.render(write_still=True)
assert (P/'H6_before_rear.png').exists() and (P/'H6_before_threequarter.png').exists() # same frozen baseline camera render retained
for j,v in enumerate(part.data.vertices):v.co=target[mapping[j]]/1000
part.data.update();new_stl=O/'H6T_P04_tail_enlarged_R4.stl';part['source_stl_path']=str(new_stl);part['source_stl_sha256']=sha(new_stl);part['tail_revision']='H6T-local-R4';part['tail_deformation_report_sha256']=sha(E/'tail-deformation-R4.json')
assert identity(part)['uv_sha256']==oldpart['uv_sha256'];assert unchanged_before=={o.name:identity(o)for o in s.objects if o.type=='MESH'and o!=part}
render_pair('H6T_R4_after')
blend=O/'Jingjing_H6T_tail_R4_review_candidate.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)
for o in s.objects:o.select_set(False)
export=[o for o in s.objects if(o.get('physical_print_part')or o.get('physical_engineering_or_envelope')or o.get('physical_hardware'))and not o.get('check_envelope_hidden_in_beauty',False)]
for o in export:o.hide_set(False);o.select_set(True)
glb=O/'Jingjing_H6T_tail_R4_review_candidate.glb';bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_yup=True)
assert sha(baseline)=='ab09a1fae27045f9faf65965de2eaf215758cff8c439521bff1cd36e8e46e2e5'
(E/'scene-derivation-R4.json').write_text(json.dumps({'baseline_blend':str(baseline),'baseline_sha256':sha(baseline),'changed_part':'P04 only','source_P04':oldpart,'target_P04':identity(part),'P04_UV_materials_preserved':oldpart['uv_sha256']==identity(part)['uv_sha256']and oldpart['materials']==identity(part)['materials'],'unchanged_mesh_objects':unchanged_before,'unchanged_other_mesh_count':len(unchanged_before),'source_mapping_max_error_mm':max(errors),'vertex_mapping_sha256':hashlib.sha256(mapping.tobytes()).hexdigest(),'exported_mesh_nodes':[o.name for o in export],'blend':{'path':str(blend.relative_to(R)),'sha256':sha(blend)},'glb':{'path':str(glb.relative_to(R)),'sha256':sha(glb)},'source_tail_report_sha256':sha(E/'tail-deformation-R4.json'),'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute},indent=2));print('H6T_SCENE_DERIVATION_DONE',flush=True)

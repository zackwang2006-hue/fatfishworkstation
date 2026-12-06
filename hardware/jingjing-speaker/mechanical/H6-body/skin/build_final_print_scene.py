"""Background-only assembly from the unique physical-part index, never artist skins over solids."""
import bpy,numpy as np,json,hashlib,struct,math,sys
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
R=Path(__file__).resolve().parent;B=R.parent;E=R/'evidence';P=R/'preview';O=R/'output';P.mkdir(exist_ok=True)
lower_review='--lower-review'in sys.argv
preview_only='--preview-only'in sys.argv or lower_review
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();s=bpy.context.scene
source_blend_path=Path(bpy.data.filepath)
assert sha(source_blend_path)=='a288b10496e71054e4a8cb6510d542b95ad86dbb9793214088a5a94be57c5a4e','Use the frozen H5 source blend, not an intermediate H6 scene'
index=json.loads((R/'current-print-parts.json').read_text());arts=[o for o in s.objects if o.type=='MESH'and('source_object'in o or'source_parent'in o)]
assert len(arts)==67,len(arts)
(E/'scene-baseline-binding.json').write_text(json.dumps({'source_blend_path':str(source_blend_path),'source_blend_sha256':sha(source_blend_path),'source_art_mesh_count':67,'physical_index_sha256':sha(R/'current-print-parts.json'),'physical_face_texture_sha256':sha(O/'H6_original_face_paint_opaque.png'),'source_face_paint_sha256':sha(O/'H6_original_visible_face_paint.png')},indent=2))
def art_hash(o):
 m=o.data;v=np.array([x.co[:]for x in m.vertices],dtype='<f4');f=np.array([i for p in m.polygons for i in p.vertices],dtype='<i4');uv=np.array([x.uv[:]for x in m.uv_layers.active.data],dtype='<f4')if m.uv_layers.active else np.empty(0,dtype='<f4');return {'geometry_sha256':hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest(),'uv_sha256':hashlib.sha256(uv.tobytes()).hexdigest(),'matrix_world':[[float(x)for x in row]for row in o.matrix_world]}
source_before={o.name:art_hash(o)for o in arts};trees={}
def build_tree(kind):
 vv=[];ff=[];rows=[]
 for o in arts:
  name=o.get('source_object',o.get('source_parent',''))
  use=(kind=='all')or(kind=='body'and(name=='Body'or'Body_rear'in o.name))or(kind=='skirt'and name=='Spring_59_skirt')or(kind=='cover'and(name=='Spring_59_skirt'or'ribbon'in name or'whale_tail'in name))
  if not use:continue
  m=o.data;m.calc_loop_triangles();world=[o.matrix_world@v.co for v in m.vertices];off=len(vv);vv+=world;uv=m.uv_layers.active;col=m.color_attributes.get('H1R3_FACE_PAINT')
  if not uv:continue
  for t in m.loop_triangles:
   mi=m.polygons[t.polygon_index].material_index
   if name=='Head'and mi in[2,3,7,8,9,10,11,12]:continue
   ff.append(tuple(off+i for i in t.vertices));rows.append({'source_name':name,'points':[world[i]for i in t.vertices],'uv':[Vector((*uv.data[i].uv,0))for i in t.loops],'color':[Vector(col.data[i].color[:3])if col else Vector((1,1,1))for i in t.loops],'material':m.materials[mi]})
 return BVHTree.FromPolygons(vv,ff,all_triangles=True),rows
def material(name,color):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=.65;n.inputs['Metallic'].default_value=.25 if 'steel'in name.lower() else 0;return m
navy=material('H6_painted_deep_navy_support',(.018,.035,.085));materials={}
cover_navy=material('H6_deep_navy_curved_shell_paint',(.010,.012,.055));cover_navy.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.20;paint_records=[]
def import_stl(path,name):
 raw=path.read_bytes()
 if raw[:5].lower()==b'solid':
  coords=np.array([[float(x)for x in line.split()[1:]]for line in raw.decode('ascii').splitlines()if line.strip().startswith('vertex')]);v,ix=np.unique(coords,axis=0,return_inverse=True)
 else:
  n=struct.unpack_from('<I',raw,80)[0];dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=n);v,ix=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True)
 me=bpy.data.meshes.new(name);me.from_pydata((v/1000).tolist(),[],ix.reshape(-1,3).tolist());me.update();obj=bpy.data.objects.new(name,me);s.collection.objects.link(obj);obj['source_stl_path']=str(path);obj['source_stl_sha256']=sha(path);return obj
def paint(obj,kind):
 if kind not in trees:trees[kind]=build_tree(kind)
 tree,rows=trees[kind];me=obj.data;uv=me.uv_layers.new(name='Preserved_author_UV_surface_projection');col=me.color_attributes.new(name='H1R3_FACE_PAINT',type='FLOAT_COLOR',domain='CORNER');mats={};navy_faces=0;navy_area=0
 for p in me.polygons:
  _,_,ii,distance=tree.find_nearest(p.center);a=rows[ii];m=a['material']
  # New engineering rear wall has no authored UV island. Extrapolating tiny
  # white underside triangles onto it caused the rejected white/purple mosaic.
  # Preserve real ribbons/tail and the near-original gold/hem surface; give the
  # structural cover a deliberate continuous deep-navy paint instead.
  flat_navy=kind=='cover'and((a['source_name']=='Spring_59_skirt'and(distance>.00015 or p.center.z>.103))or(a['source_name']!='Spring_59_skirt'and distance>.0011))
  if flat_navy:m=cover_navy;navy_faces+=1;navy_area+=p.area*1e6
  if m.name not in mats:mats[m.name]=len(me.materials);me.materials.append(m)
  p.material_index=mats[m.name];p.use_smooth=True
  if flat_navy:continue
  for li in p.loop_indices:
   q=me.vertices[me.loops[li].vertex_index].co;uv.data[li].uv=barycentric_transform(q,*a['points'],*a['uv']).xy;c=barycentric_transform(q,*a['points'],*a['color']);col.data[li].color=(*[max(0,min(1,z))for z in c],1)
 if kind=='cover':paint_records.append({'object':obj.name,'source_stl_sha256':obj.get('source_stl_sha256'),'deep_navy_faces':navy_faces,'deep_navy_area_mm2':navy_area,'policy':'Rear engineering wall uses uniform navy; near-original gold/hem belowZ103 preserved only within0.15mm source distance. Actual ribbon/tail UV retained within1.1mm. No geometry or original reference UV changed.'})
def facepaint(obj):
 im=bpy.data.images.load(str(O/'H6_original_face_paint_opaque.png'),check_existing=True);im.pack();m=bpy.data.materials.new('H6_visible_original_face_painted_on_actual_solid');m.use_nodes=True;ns=m.node_tree.nodes;ns.clear();ln=m.node_tree.links;t=ns.new('ShaderNodeTexImage');t.image=im;out=ns.new('ShaderNodeOutputMaterial');ln.new(t.outputs['Color'],out.inputs['Surface']);obj.data.materials.append(m);mi=len(obj.data.materials)-1;uv=obj.data.uv_layers.active
 for p in obj.data.polygons:
  c=p.center
  if abs(c.x)<.0225 and .2275<c.z<.268 and c.y<.004 and p.normal.y<-.10:
   p.material_index=mi
   for li in p.loop_indices:
    q=obj.data.vertices[obj.data.loops[li].vertex_index].co;uv.data[li].uv=((q.x+.025)/.05,(q.z-.225)/.05)
# Retain the exact original artwork as an explicitly disabled reference collection.
ref=bpy.data.collections.new('REFERENCE_ONLY_frozen_H5_artwork_NOT_PRINT_PARTS');s.collection.children.link(ref)
for o in list(s.objects):
 if o.type!='MESH':continue
 if o in arts:
  for c in list(o.users_collection):c.objects.unlink(o)
  ref.objects.link(o);o.hide_render=True;o.hide_set(True);o['reference_only_not_printable']=True
 else:bpy.data.objects.remove(o,do_unlink=True)
physical=[]
for row in index['print_parts']:
 path=R/row['path'];assert sha(path)==row['sha256'];o=import_stl(path,row['id']+'_'+row['name']);o['physical_print_part']=True;o['part_id']=row['id'];o['logical_id']=row['logical_id'];o['material_process_candidate']=row['material_process_candidate'];kind='body'if row['logical_id']in['left_arm','right_arm','left_leg_shoe','right_leg_shoe']else'skirt'if row['logical_id']=='skirt'else'cover'if row['logical_id']=='rear_cover'else'all';
 if row['logical_id']=='bezel':o.data.materials.append(navy)
 else:paint(o,kind)
 if row['logical_id']=='head_core':facepaint(o)
 physical.append(o);print('PHYSICAL_PART_READY',row['id'],row['name'],flush=True)
cad=[];bindings=[]
for reportrel,folder in index['engineering_reports']:
 rp=B/reportrel;report=json.loads(rp.read_text());bindings.append({'path':str(rp),'sha256':sha(rp)})
 for row in report['parts']:
  if row.get('role')=='integrated_shell_construction_feature':continue
  path=B/folder/(row['name']+'.stl')
  if not path.exists():raise FileNotFoundError(path)
  obj=import_stl(path,row['name']);obj['cad_source_report']=str(rp);obj['cad_source_report_sha256']=sha(rp);obj['engineering_role']=row.get('role','physical');obj['physical_engineering_or_envelope']=True
  color=row.get('color',[.36,.38,.42]);key=(row.get('kind','engineering'),tuple(color))
  if reportrel=='support/cad-report.json'and row.get('kind')!='rubber':obj.data.materials.append(navy)
  else:
   if key not in materials:materials[key]=material('H6_'+key[0]+'_'+str(len(materials)),color)
   obj.data.materials.append(materials[key])
  obj.hide_render=('_CHECK_'in row['name']);obj['check_envelope_hidden_in_beauty']=obj.hide_render;cad.append(obj)
for row in index['magnet_hardware']:
 path=R/row['path'];obj=import_stl(path,row['name']);obj['physical_hardware']=True;obj['manufacturer_candidate']=row['sku'];obj.data.materials.append(material('H6_NdFeB_Ni',(.35,.37,.4)));cad.append(obj)
assert source_before=={o.name:art_hash(o)for o in arts}
(E/'physical-cover-paint-policy.json').write_text(json.dumps(paint_records,indent=2))
for im in bpy.data.images:
 if im.source=='FILE' and im.has_data:
  try:im.pack()
  except Exception:pass
s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=900;s.render.resolution_y=1200;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=False
if preview_only:s.cycles.samples=8;s.render.resolution_x=600;s.render.resolution_y=800
cam=s.camera;cam.data.type='ORTHO';cam.data.ortho_scale=.39;target=Vector((0,.008,.14))
# Studio floor is new geometry, explicitly excluded from physical export/index.
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0232));floor=bpy.context.object;floor.name='H6_studio_floor_NOT_PART';floor.data.materials.append(material('H6_studio_floor',(.14,.15,.17)));floor['presentation_only']=True
views=[('H6_hero',25,.10),('H6_front',0,0),('H6_rear',180,.03),('H6_side',90,.02),('H6_internal',25,.05)]
if preview_only:views=[('H6_work_front',0,0),('H6_work_rear',180,.03)]
if lower_review:views=[('H6_work_rear_lower_panel',180,.03),('H6_work_lower_rear_detail',180,.16)]
for name,angle,elev in views:
 if name=='H6_work_lower_rear_detail':target=Vector((0,.016,.083));cam.data.ortho_scale=.16
 for obj in physical:obj.hide_render=(name=='H6_internal'and obj['logical_id']not in['left_leg_shoe','right_leg_shoe','left_arm','right_arm','bezel'])
 a=math.radians(angle);cam.location=target+Vector((math.sin(a),-math.cos(a),elev))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(P/(name+'.png'));bpy.ops.render.render(write_still=True);print('FINAL_VIEW_READY',s.render.filepath,flush=True)
for o in physical:o.hide_render=False
if preview_only:
 preview_name='H6_lower_panel_work_preview.blend'if lower_review else'H6_physical_parts_preview.blend'
 bpy.ops.wm.save_as_mainfile(filepath=str(R/'construction'/preview_name),check_existing=False);(E/'physical-preview-binding.json').write_text(json.dumps({'print_index_sha256':sha(R/'current-print-parts.json'),'engineering_bindings':bindings,'source_art_before':source_before,'role':'work-in-progress physical preview, not final delivery'},indent=2));sys.exit(0)
# Save assembled state before presentation-only exploded offsets.
cam.location=target+Vector((.35,-1,.08))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
blend=O/'Jingjing_H6_print_parts_review_candidate.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)
for o in s.objects:o.select_set(False)
export_objects=physical+[o for o in cad if not o.get('check_envelope_hidden_in_beauty',False)]
for o in export_objects:o.hide_set(False);o.select_set(True)
(E/'scene-export-object-selection.json').write_text(json.dumps({'exported_names':[o.name for o in export_objects],'omitted_nonphysical_check_names':[o.name for o in cad if o.get('check_envelope_hidden_in_beauty',False)],'reference_art_exported':False,'reason':'GLB follows visible physical-solid assembly; solder-allocation check boxes stay only in editable Blender.'},indent=2))
glb=O/'Jingjing_H6_print_parts_review_candidate.glb';bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_yup=True)
offsets={'head_core':(0,0,.08),'front_bang_leftlock':(-.035,-.07,.07),'right_frontlock':(.06,-.03,.04),'rear_hair':(.035,.08,.07),'left_arm':(-.075,0,0),'right_arm':(.075,0,0),'left_leg_shoe':(-.025,0,-.015),'right_leg_shoe':(.025,0,-.015),'torso_front':(-.05,-.035,.01),'torso_rear':(.055,.055,.01),'rear_cover':(0,.11,-.025),'bezel':(0,.065,-.025),'skirt':(0,-.065,0)}
for obj in cad:obj.hide_render=True
for o in physical:o.location+=Vector(offsets[o['logical_id']])
cam.data.ortho_scale=.58;target2=Vector((0,.04,.17));cam.location=target2+Vector((.5,-1,.28))*.9;cam.rotation_euler=(target2-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=1400;s.render.resolution_y=1400;s.render.filepath=str(P/'H6_exploded.png');bpy.ops.render.render(write_still=True)
from bpy_extras.object_utils import world_to_camera_view
labels=[]
for o in physical:
 center=sum((o.matrix_world@Vector(v)for v in o.bound_box),Vector())/8;uv=world_to_camera_view(s,cam,center);labels.append({'id':o['part_id'],'name':o.name,'pixel':[float(uv.x*1400),float((1-uv.y)*1400)],'offset_mm':(np.array(offsets[o['logical_id']])*1000).tolist()})
(E/'exploded-parts-labels.json').write_text(json.dumps(labels,indent=2));(E/'final-scene-build.json').write_text(json.dumps({'status':'ACTUAL_PRINT_SOLIDS_PLUS_PAINT_REVIEW_CANDIDATE','print_index_sha256':sha(R/'current-print-parts.json'),'source_art_before':source_before,'source_art_arrays_and_matrices_unchanged':True,'engineering_report_bindings':bindings,'print_parts':len(physical),'engineering_objects':len(cad),'face_texture_sha256':sha(O/'H6_original_visible_face_paint.png'),'blend':{'path':str(blend.relative_to(R)),'sha256':sha(blend)},'glb':{'path':str(glb.relative_to(R)),'sha256':sha(glb)},'source_reference_not_overlaid_in_render':True,'background':bpy.app.background,'autoexec_enabled':bpy.context.preferences.filepaths.use_scripts_auto_execute},indent=2));print('SCENE_EXPORT_COMPLETE',flush=True)

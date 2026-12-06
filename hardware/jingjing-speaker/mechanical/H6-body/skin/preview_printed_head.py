import bpy,numpy as np,json,math,struct,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
R=Path(__file__).resolve().parent;E=R/'evidence';P=R/'preview';P.mkdir(parents=True,exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;arts=[o for o in s.objects if o.type=='MESH'and('source_object'in o or'source_parent'in o)]
# One source BVH carries exact original material/UV. No old art surface is
# overlaid over the physical head, except explicitly projected paint decals.
vv=[];ff=[];rows=[]
for o in arts:
 if o.get('source_object')not in ['Head','Body']and 'hair'not in o.get('source_object','').lower():continue
 m=o.data;m.calc_loop_triangles();offset=len(vv);world=[o.matrix_world@v.co for v in m.vertices];vv+=world;uv=m.uv_layers.active
 for t in m.loop_triangles:
  pi=m.polygons[t.polygon_index];mi=pi.material_index
  if o.get('source_object')=='Head'and mi in[2,3,7,8,9,10,11,12]:continue
  color=m.color_attributes.get('H1R3_FACE_PAINT');ff.append(tuple(offset+i for i in t.vertices));rows.append({'points':[world[i]for i in t.vertices],'uv':[Vector((*uv.data[i].uv,0))for i in t.loops],'color':[Vector(color.data[i].color[:3])if color else Vector((1,1,1))for i in t.loops],'material':m.materials[mi]})
tree=BVHTree.FromPolygons(vv,ff,all_triangles=True)
def stl(path):
 raw=path.read_bytes();n=struct.unpack_from('<I',raw,80)[0];dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=n);v,ix=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True);me=bpy.data.meshes.new(path.stem);me.from_pydata((v/1000).tolist(),[],ix.reshape(-1,3).tolist());me.update();o=bpy.data.objects.new(path.stem,me);s.collection.objects.link(o);layer=me.uv_layers.new(name='Author_surface_projection');paint=me.color_attributes.new(name='H1R3_FACE_PAINT',type='FLOAT_COLOR',domain='CORNER');mats={}
 for poly in me.polygons:
  hit,no,i,dist=tree.find_nearest(poly.center);rr=rows[i];mat=rr['material']
  if mat.name not in mats:mats[mat.name]=len(me.materials);me.materials.append(mat)
  poly.material_index=mats[mat.name];poly.use_smooth=True
  for li in poly.loop_indices:
   q=me.vertices[me.loops[li].vertex_index].co;layer.data[li].uv=barycentric_transform(q,*rr['points'],*rr['uv']).xy;rgb=barycentric_transform(q,*rr['points'],*rr['color']);paint.data[li].color=(*[max(0,min(1,c))for c in rgb],1)
 o['physical_print_part']=True;o['source_stl_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();return o
for o in s.objects:
 if o.type=='MESH':o.hide_render=True
created=[stl(R/'output/parts'/(n+'.stl'))for n in['H6_head_rearhair_print_candidate','H6_bang_leftlock_print_candidate','H6_right_frontlock_print_candidate']]
head=created[0];mesh=head.data;headtree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(p.vertices)for p in mesh.polygons],all_triangles=True)
# Bake only the original *visible* face appearance. Projecting all hidden mouth
# and lash-card polygons would falsely expose the internal mouth and z-fight.
original=next(o for o in arts if o.get('source_object')=='Head');cam=s.camera;old_view=s.view_settings.view_transform;old_look=s.view_settings.look
for o in s.objects:
 if o.type=='MESH':o.hide_render=True
original.hide_render=False;cam.data.type='ORTHO';cam.data.ortho_scale=.05;target=Vector((0,0,.25));cam.location=target+Vector((0,-.5,0));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=1536;s.render.resolution_y=1536;s.render.resolution_percentage=100;s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.cycles.samples=16;s.view_settings.view_transform='Standard';s.view_settings.look='None';paint_path=R/'output/H6_original_visible_face_paint.png';s.render.filepath=str(paint_path);bpy.ops.render.render(write_still=True)
image=bpy.data.images.load(str(paint_path),check_existing=False);image.pack();mat=bpy.data.materials.new('H6_visible_original_face_paint');mat.use_nodes=True;ns=mat.node_tree.nodes;ln=mat.node_tree.links;ns.clear();tex=ns.new('ShaderNodeTexImage');tex.image=image;mix=ns.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.985,.915,.865,1);ln.new(tex.outputs['Alpha'],mix.inputs[0]);ln.new(tex.outputs['Color'],mix.inputs[2]);out=ns.new('ShaderNodeOutputMaterial');ln.new(mix.outputs[0],out.inputs['Surface']);mat['role']='original_visible_face_baked_paint_not_new_geometry'
head.data.materials.append(mat);mi=len(head.data.materials)-1;layer=head.data.uv_layers.active;mapped=0
for poly in head.data.polygons:
 c=poly.center
 if abs(c.x)<.0225 and .2275<c.z<.268 and c.y<.004 and poly.normal.y<-.10:
  poly.material_index=mi;mapped+=1
  for li in poly.loop_indices:
   q=head.data.vertices[head.data.loops[li].vertex_index].co;layer.data[li].uv=((q.x+.025)/.05,(q.z-.225)/.05)
original.hide_render=True
for o in created:o.hide_render=False
s.render.film_transparent=False;s.view_settings.view_transform=old_view;s.view_settings.look=old_look
(E/'visible-face-paint-projection.json').write_text(json.dumps({'source':'Frozen H5 Head original geometry and materials; only visible source surface captured orthographically','face_geometry_warped':False,'physical_triangles_painted':mapped,'projection_bounds_mm':[[-25,225],[25,275]],'texture':str(paint_path.relative_to(R)),'hidden_mouth_and_eye_cards':'not copied to physical shape; occluded source surfaces excluded by raster visibility','failure_evidence':'Previous direct card projection exposed hidden mouth polygons and lacked original vertex-color attributes; archived.'},indent=2))
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=650;s.render.resolution_y=750;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';cam=s.camera;cam.data.type='ORTHO';cam.data.ortho_scale=.115
for name,angle in [('H6_actual_print_head_front',0),('H6_actual_print_head_quarter',25)]:
 a=math.radians(angle);target=Vector((0,0,.25));cam.location=target+Vector((math.sin(a),-math.cos(a),.03))*.5;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(P/(name+'.png'));bpy.ops.render.render(write_still=True);print('HEAD_PRINT_PREVIEW_READY',s.render.filepath,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(R/'construction/H6_actual_print_head_preview.blend'),check_existing=False)

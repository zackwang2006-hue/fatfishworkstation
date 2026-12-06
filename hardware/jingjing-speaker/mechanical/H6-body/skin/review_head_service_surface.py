"""Actual four head STLs, same physical paint; no reference skin overlay."""
import bpy,ast,json,numpy as np,hashlib,struct,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
R=Path(__file__).resolve().parent;B=R.parent;E=R/'evidence';P=R/'preview';O=R/'output';s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
arts=[o for o in s.objects if o.type=='MESH'and('source_object'in o or'source_parent'in o)];trees={};paint_records=[]
defs=ast.parse((R/'build_final_print_scene.py').read_text()).body
exec(compile(ast.Module(body=[n for n in defs if isinstance(n,ast.FunctionDef)and n.name in['build_tree','material','paint','import_stl','facepaint']],type_ignores=[]),'shared_scene_functions','exec'))
cover_navy=material('H6_deep_navy_curved_shell_paint',(.010,.012,.055))
mapping=[('P10','head_core','H6_head_core_hidden_service.stl'),('P11','front_bang_leftlock','H6_front_bang_hidden_service.stl'),('P12','right_frontlock','H6_right_frontlock_hidden_service.stl'),('P13','rear_hair','H6_rear_hair_hidden_service_complete.stl')]
bindings=[]
for pid,logical,filename in mapping:
 old=next(o for o in s.objects if o.get('part_id')==pid)
 name=old.name;bpy.data.objects.remove(old,do_unlink=True)
 path=B/'head-service/revision2'/filename;o=import_stl(path,name);paint(o,'all')
 if logical=='head_core':facepaint(o)
 o['part_id']=pid;o['logical_id']=logical;o['physical_print_part']=True
 bindings.append({'id':pid,'path':str(path),'sha256':sha(path)})
cam=s.camera;s.render.resolution_x=600;s.render.resolution_y=800;s.cycles.samples=12;s.render.threads_mode='FIXED';s.render.threads=4
target=Vector((0,0,.244));cam.data.ortho_scale=.155
for name,angle in [('H6_work_head_service_front',0),('H6_work_head_service_threequarter',35),('H6_work_head_service_side',90),('H6_work_head_service_rear',180)]:
 a=math.radians(angle);cam.location=target+Vector((math.sin(a),-math.cos(a),.03))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(P/(name+'.png'));bpy.ops.render.render(write_still=True)
assert all(sha(Path(r['path']))==r['sha256']for r in bindings)
(E/'head-service-surface-preview-binding.json').write_text(json.dumps({'role':'Actual revised physical solids plus paint; exterior visual review, not manufacturing release. Other torso/lower parts remain work-stage versions.','source_parts':bindings,'original_art_reference_rendered':False,'background':bpy.app.background},indent=2))

import bpy,ast,json,numpy as np,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
R=Path(__file__).resolve().parent;E=R/'evidence';P=R/'preview';s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
arts=[o for o in s.objects if o.type=='MESH'and('source_object'in o or'source_parent'in o)];trees={};paint_records=[]
defs=ast.parse((R/'build_final_print_scene.py').read_text()).body;module=ast.Module(body=[n for n in defs if isinstance(n,ast.FunctionDef)and n.name in['build_tree','material','paint']],type_ignores=[]);exec(compile(module,'shared_paint_functions','exec'))
cover_navy=material('H6_deep_navy_curved_shell_paint',(.010,.012,.055));cover_navy.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.20
o=next(o for o in s.objects if o.get('part_id')=='P04')
def geom(o):return hashlib.sha256(np.array([v.co[:]for v in o.data.vertices],dtype='<f4').tobytes()+np.array([i for p in o.data.polygons for i in p.vertices],dtype='<i4').tobytes()).hexdigest()
before=geom(o);o.data.materials.clear()
for uv in list(o.data.uv_layers):o.data.uv_layers.remove(uv)
for ca in list(o.data.color_attributes):o.data.color_attributes.remove(ca)
paint(o,'cover');assert geom(o)==before
cam=s.camera;s.render.resolution_x=600;s.render.resolution_y=800;s.cycles.samples=8;s.render.threads_mode='FIXED';s.render.threads=4
for name,target,scale,elev in [('H6_work_rear_paint_corrected',Vector((0,.008,.14)),.39,.03),('H6_work_lower_rear_paint_corrected',Vector((0,.016,.083)),.16,.16)]:
 cam.data.ortho_scale=scale;cam.location=target+Vector((0,1,elev))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(P/(name+'.png'));bpy.ops.render.render(write_still=True)
(E/'cover-paint-work-review.json').write_text(json.dumps({'geometry_sha256_before':before,'geometry_sha256_after':geom(o),'geometry_unchanged':True,'paint_policy':paint_records,'role':'Material work preview; current head and remaining inner-seam service fixes are not yet final.'},indent=2));bpy.ops.wm.save_as_mainfile(filepath=str(R/'construction/H6_lower_panel_material_review.blend'),check_existing=False)

"""Render actual STEP-derived STL support with the face study; no UI."""
from pathlib import Path
import bpy,json,math
from mathutils import Vector
R=Path(__file__).resolve().parent;PRE=R/'preview';PRE.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
scene=bpy.context.scene
for o in list(bpy.data.objects):
    if 'source_object' not in o:bpy.data.objects.remove(o,do_unlink=True)
character=[o for o in scene.objects if o.type=='MESH' and 'source_object' in o]
report=json.loads((R/'support-cad-report.json').read_text(encoding='utf-8'));support=[]
for p in report['parts']:
    before=set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=str(R/'output'/(p['name']+'.stl')),global_scale=.001)
    obj=next(o for o in bpy.data.objects if o not in before);obj.name=p['name'];obj['support_concept']=True
    mat=bpy.data.materials.new('S2_'+p['name']);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*p['color'],1);bs.inputs['Roughness'].default_value=.6
    if 'steel' in p['kind'] or 'aluminium' in p['kind']:bs.inputs['Metallic'].default_value=.35
    obj.data.materials.clear();obj.data.materials.append(mat);support.append(obj)
scene.render.engine='CYCLES';scene.cycles.samples=20;scene.cycles.use_denoising=True;scene.cycles.max_bounces=4;scene.cycles.transparent_max_bounces=8;scene.render.threads_mode='FIXED';scene.render.threads=4
scene.render.resolution_x=900;scene.render.resolution_y=1200;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=-.35
scene.world=bpy.data.worlds.new('S2_studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.9,.93,.97,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
bpy.ops.mesh.primitive_plane_add(size=2,location=(0,0,-.0132));floor=bpy.context.object;floor.name='STUDIO_NOT_PRODUCT';mat=bpy.data.materials.new('Studio');mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.82,.87,.93,1);bs.inputs['Roughness'].default_value=1;floor.data.materials.append(mat)
for name,loc,power in [('key',(-.3,-.45,.55),2.8),('fill',(.35,-.2,.4),1.3),('rim',(.2,.4,.5),1.8)]:
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.shape='DISK';data.size=.45;o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,.12))-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('S2_camera',bpy.data.cameras.new('S2_camera_data'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.315
def render(name,angle,elev,target,scale):
    a=math.radians(angle);e=math.radians(elev);t=Vector(target);cam.location=t+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale;scene.render.filepath=str(PRE/(name+'.png'));bpy.ops.render.render(write_still=True);print('READY '+str(PRE/(name+'.png')),flush=True)
render('S2_character_threequarter',28,7,(0,.012,.12),.315)
render('S2_character_rear',155,10,(0,.012,.12),.315)
render('S2_character_side',90,4,(0,.012,.12),.315)
for o in character:o.hide_render=True
render('S2_support_only',30,15,(0,.025,.045),.25)
for o in character:o.hide_render=False
target=Vector((0,.012,.12));a=math.radians(28);e=math.radians(7)
cam.location=target+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=.315
for t in bpy.data.texts:t.use_module=False
bpy.ops.wm.save_as_mainfile(filepath=str(R/'output/S2_character_support_concept.blend'),check_existing=False)
print('S2_RENDER_COMPLETE',flush=True)

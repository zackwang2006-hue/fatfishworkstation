"""Background only: new real S6 base under frozen H5 artwork, for proportion review."""
from pathlib import Path
import bpy,json,numpy as np,struct,math
from mathutils import Vector
R=Path(__file__).resolve().parent;PRE=R/'evidence/support-preview';PRE.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
src=R.parent/'H5-body/skin/output/Jingjing_H5_closed_body_review_candidate.blend'
bpy.ops.wm.open_mainfile(filepath=str(src))
s=bpy.context.scene;old=json.loads((R.parent/'H5-body/support/cad-report.json').read_text())
names={p['name']for p in old['parts']}
for o in list(s.objects):
 if o.get('cad_source') in names:bpy.data.objects.remove(o,do_unlink=True)
for p in json.loads((R/'support/cad-report.json').read_text())['parts']:
 raw=(R/'support/output'/(p['name']+'.stl')).read_bytes();count=struct.unpack_from('<I',raw,80)[0];dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]);arr=np.frombuffer(raw,dtype=dt,offset=84,count=count);v,indices=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True)
 me=bpy.data.meshes.new(p['name']);me.from_pydata((v/1000).tolist(),[],indices.reshape(-1,3).tolist());me.update();o=bpy.data.objects.new(p['name'],me);s.collection.objects.link(o)
 mat=bpy.data.materials.new('S6_'+p['name']);mat.use_nodes=True;bs=mat.node_tree.nodes['Principled BSDF'];col=p['color']
 if p['name']=='S4_04_rear_angle':col=[.018,.035,.085]
 bs.inputs['Base Color'].default_value=(*col,1);bs.inputs['Roughness'].default_value=.6;me.materials.append(mat)
floor=bpy.data.objects.get('STUDIO_NOT_PRODUCT')
if floor:
 for v in floor.data.vertices:v.co.z=-.0235
s.render.resolution_x=500;s.render.resolution_y=700;s.render.resolution_percentage=100;s.cycles.samples=8;s.render.threads_mode='FIXED';s.render.threads=4
cam=s.camera;target=Vector((0,.018,.139));cam.data.ortho_scale=.37
for name,angle in [('front',28),('rear',155)]:
 a=math.radians(angle);cam.location=target+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(PRE/('H6_support_'+name+'.png'));bpy.ops.render.render(write_still=True)
print('S6_BASE_WITH_FROZEN_H5_ARTWORK_PREVIEW_ONLY')

import bpy,json,numpy as np,math,struct,hashlib
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns);chars=ns['chars'];s=bpy.context.scene
for o in list(s.objects):
 if o not in chars:bpy.data.objects.remove(o,do_unlink=True)
interface=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());localreport=R.parent/'harness-report.json';parts=json.loads(localreport.read_text())['parts'];bt=next(t for n,t in ns['trees']if n=='Body');body=next(o for o in chars if o['source_object']=='Body');body.data.calc_loop_triangles();rows=[];viscache={}
def material(name,c):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*c,1);m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.85;return m
for a in [{'side':'world','board_local_to_world':np.eye(4).tolist()}]:
 T=np.array(a['board_local_to_world'])
 for part in parts:
  p=R.parent/'harness'/(part['name']+'.stl');raw=p.read_bytes();count=struct.unpack_from('<I',raw,80)[0];arr=np.frombuffer(raw,dtype=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]),offset=84,count=count);vv,ff=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True);world=vv@T[:3,:3].T+T[:3,3];faces=ff.reshape(-1,3).tolist();me=bpy.data.meshes.new(part['name']);me.from_pydata((world/1000).tolist(),[],faces);me.update();o=bpy.data.objects.new(a['side']+'_'+part['name'],me);s.collection.objects.link(o);me.materials.append(material(o.name,(.55,.55,.55)if part['role']=='physical'else(.1,.3,.1)));tree=BVHTree.FromPolygons([Vector(v/1000)for v in world],faces,all_triangles=True);indices=sorted(set(i for i,j in bt.overlap(tree)));visible=[]
  for i in indices:
   if i not in viscache:
    pp=[body.data.vertices[j].co for j in body.data.loop_triangles[i].vertices];c=sum(pp,Vector())/3;n=(pp[1]-pp[0]).cross(pp[2]-pp[0]).normalized();seen=False
    for sign in[-1,1]:
     hit=bt.ray_cast(c+n*sign*.1,-n*sign,.1001);seen|=hit[0]is not None and(hit[0]-c).length<.0002
    viscache[i]=seen
   if viscache[i]:visible.append(i)
  rows.append({'side':a['side'],'part':part['name'],'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'all_source_Body_crossed_triangles':indices,'potential_external_Body_crossed_triangles':visible})
(R/'evidence/harness-source-intersection-review.json').write_text(json.dumps({'status':'ACTUAL_FULL_PHYSICAL_AND_ALLOCATED_PARTS_SOURCE_CHECK','mic_local_report_sha256':hashlib.sha256(localreport.read_bytes()).hexdigest(),'interface_sha256':hashlib.sha256((R/'evidence/H5-microphone-interface-tight.json').read_bytes()).hexdigest(),'parts':rows,'potential_outer_crossing_count':sum(len(r['potential_external_Body_crossed_triangles'])for r in rows)},indent=2))
for name,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 l=bpy.data.lights.new(name,'AREA');l.energy=power;l.size=.5;o=bpy.data.objects.new(name,l);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.21))-o.location).to_track_quat('-Z','Y').to_euler()
c=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));s.collection.objects.link(c);s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=.14;s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=True;s.render.resolution_x=600;s.render.resolution_y=700;s.render.resolution_percentage=100
for name,angle in[('front',0),('side',90),('threequarter',40)]:
 target=Vector((0,.002,.214));r=math.radians(angle);c.location=target+Vector((math.sin(r),-math.cos(r),.1))*.8;c.rotation_euler=(target-c.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(R/'preview'/('H5_harness_source_'+name+'.png'));bpy.ops.render.render(write_still=True)
print('ACTUAL_MOUNT_PREVIEW_READY',flush=True)

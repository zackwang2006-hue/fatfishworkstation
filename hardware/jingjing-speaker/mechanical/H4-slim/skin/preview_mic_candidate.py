import bpy,json,numpy as np,math,struct
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
d=json.loads((R/'evidence/mic-fullfit-sweep.json').read_text());candidate=next(a for a in d['candidates'] if a['halfspacing']==20 and a['z']==186 and a['angle']==35 and a['board_A_to_surface']==6.5)
old=json.loads((R/'evidence/microphone-front-pair-interface.json').read_text());s=bpy.context.scene;chars=[o for o in s.objects if o.type=='MESH' and 'source_object'in o]
for o in chars:
 M=o.matrix_world.copy()
 for v in o.data.vertices:v.co=(M@v.co)*1.2
 o.matrix_world=Matrix.Identity(4)
for o in list(s.objects):
 if o not in chars:bpy.data.objects.remove(o,do_unlink=True)
body=next(o for o in chars if o['source_object']=='Body');body.data.calc_loop_triangles();tree=BVHTree.FromPolygons([v.co.copy() for v in body.data.vertices],[tuple(t.vertices) for t in body.data.loop_triangles],all_triangles=True);checks=[]
def mat(name,col):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*col[:3],1);m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.8;return m
for row in json.loads((R.parent/'harness-report.json').read_text())['parts']:
 if not any(x in row['name'] for x in ['MicLeft','MicRight']):continue
 side='left' if 'MicLeft'in row['name'] else 'right';a=next(x for x in candidate['placements'] if x['side']==side);b=next(x for x in old['placements'] if x['side']==side);T=np.array(a['board_local_to_world'])@np.linalg.inv(np.array(b['board_local_to_world']))
 raw=(R.parent/'harness'/(row['name']+'.stl')).read_bytes();n=struct.unpack_from('<I',raw,80)[0];arr=np.frombuffer(raw,dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]),offset=84,count=n);v,f=np.unique(arr['v'].reshape(-1,3),axis=0,return_inverse=True);v=v@T[:3,:3].T+T[:3,3];me=bpy.data.meshes.new(row['name']);me.from_pydata((v/1000).tolist(),[],f.reshape(-1,3).tolist());me.update();o=bpy.data.objects.new(row['name'],me);s.collection.objects.link(o);me.materials.append(mat(row['name'],row['color']))
for a in candidate['placements']:
 axis=Vector(a['outward_axis']);P=Vector(a['port_world_mm'])/1000;start=P-axis*.00525;h=tree.ray_cast(start,axis,.03);checks.append({'side':a['side'],'first_outward_hit_distance_mm':h[3]*1000 if h[0] else None,'planned_surface_distance_mm':5.25,'first_hit_world_mm':list(h[0]*1000) if h[0] else None})
(R/'evidence/mic-candidate-preview-raychecks.json').write_text(json.dumps({'candidate':candidate,'actual_Body_first_outward_hits':checks},indent=2))
for name,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 l=bpy.data.lights.new(name,'AREA');l.energy=power;l.size=.5;o=bpy.data.objects.new(name,l);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.19))-o.location).to_track_quat('-Z','Y').to_euler()
c=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));s.collection.objects.link(c);s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=.15;s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=True;s.render.resolution_x=650;s.render.resolution_y=700;s.render.resolution_percentage=100
for label,angle in [('front',0),('side',90),('threequarter',40)]:
 t=Vector((0,-.005,.19));a=math.radians(angle);c.location=t+Vector((math.sin(a),-math.cos(a),.05))*.8;c.rotation_euler=(t-c.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(R/'preview'/('mic_inboard_'+label+'.png'));bpy.ops.render.render(write_still=True)
print('MIC_CANDIDATE_PREVIEW_READY',flush=True)

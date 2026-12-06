import bpy,json,numpy as np,math
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns);chars=ns['chars'];first=ns['first'];s=bpy.context.scene
for o in list(s.objects):
 if o not in chars:bpy.data.objects.remove(o,do_unlink=True)
interface=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());body=next(o for o in chars if o['source_object']=='Body');body.data.calc_loop_triangles();bodytree=next(t for n,t in ns['trees']if n=='Body');rows=[]
def material(name,c):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*c,1);m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.85;return m
for a in interface['placements']:
 T=np.array(a['board_local_to_world']);lo=np.array([-.9,-5.6,-6.3]);hi=np.array([6.9,9.2,1.25]);vv=np.array([[x,y,z]for x in[lo[0],hi[0]]for y in[lo[1],hi[1]]for z in[lo[2],hi[2]]]);faces=[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)];world=vv@T[:3,:3].T+T[:3,3];me=bpy.data.meshes.new(a['side']+'_whole_mount');me.from_pydata((world/1000).tolist(),[],faces);me.update();o=bpy.data.objects.new(a['side']+'_whole_mount_opaque_box',me);s.collection.objects.link(o);me.materials.append(material(a['side']+'_gray',(.6,.6,.6)));tree=BVHTree.FromPolygons([Vector(v/1000)for v in world],faces,all_triangles=False);indices=sorted(set(i for i,j in bodytree.overlap(tree)));cross=[]
 for i in indices:
  tri=body.data.loop_triangles[i];points=[body.data.vertices[j].co for j in tri.vertices];center=sum(points,Vector())/3;normal=(points[1]-points[0]).cross(points[2]-points[0]).normalized();visible=[]
  for sign in[-1,1]:
   n=normal*sign;hit=bodytree.ray_cast(center+n*.1,-n,.1001)
   visible.append(hit[0]is not None and (hit[0]-center).length<.0002)
  cross.append({'triangle':i,'center_world_mm':list(center*1000),'normal_visible_from_outside_Body':any(visible)})
 rows.append({'side':a['side'],'full_bbox_triangle_overlap_with_Body':cross,'potential_outer_surface_crossings':sum(x['normal_visible_from_outside_Body']for x in cross)})
(R/'evidence/tight-mount-actual-triangle-screen.json').write_text(json.dumps({'status':'TRUE_BVH_TRIANGLE_AND_OPAQUE_FULLBOX_PREVIEW','placements':rows,'limits':['Fullsolidboxincludesemptyfixturevoids so intersectionsconservative.','Normalsighttests are geometric visibility not printability;authorBody ismultilayer.']},indent=2))
for name,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 l=bpy.data.lights.new(name,'AREA');l.energy=power;l.size=.5;o=bpy.data.objects.new(name,l);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,.21))-o.location).to_track_quat('-Z','Y').to_euler()
c=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));s.collection.objects.link(c);s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=.14;s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=True;s.render.resolution_x=600;s.render.resolution_y=700;s.render.resolution_percentage=100
for name,angle in[('front',0),('side',90),('threequarter',40)]:
 target=Vector((0,.002,.214));r=math.radians(angle);c.location=target+Vector((math.sin(r),-math.cos(r),.1))*.8;c.rotation_euler=(target-c.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(R/'preview'/('H5_mic_tight_mount_'+name+'.png'));bpy.ops.render.render(write_still=True)
print('FULL_MOUNT_PREVIEW_READY',flush=True)

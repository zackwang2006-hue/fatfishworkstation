"""Low-resolution actual Blender surface preview; original skin not yet cut."""
import bpy,numpy as np,json,hashlib,math
from pathlib import Path
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()=='eb7f20659c340bf0b059ed95bae07159480ed54063d601883b2d9a61d977d413'
s=bpy.context.scene;chars=[o for o in s.objects if o.type=='MESH' and 'source_object' in o]
for o in chars:
 m=o.matrix_world.copy()
 for v in o.data.vertices:v.co=(m@v.co)*1.2
 o.matrix_world=Matrix.Identity(4)
for o in list(s.objects):
 if o not in chars:bpy.data.objects.remove(o,do_unlink=True)
def mat(name,color):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=.75;return m
d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');mesh=bpy.data.meshes.new('Curved_blank');mesh.from_pydata((d['vertices']/1000).tolist(),[],d['faces'].tolist());mesh.update();o=bpy.data.objects.new('CANDIDATE_NOT_YET_CUT_CURVED_COVER',mesh);s.collection.objects.link(o);mesh.materials.append(mat('H4_curved_navy',(.012,.025,.075)))
surface=d['outer_vertices'];nc=61;nr=len(surface)//nc;idx=list(range(nc))+[i*nc+nc-1 for i in range(1,nr)]+list(range(nr*nc-2,nr*nc-nc-1,-1))+[i*nc for i in range(nr-2,0,-1)]
curve=bpy.data.curves.new('boundary_candidate','CURVE');curve.dimensions='3D';curve.bevel_depth=.00022;curve.bevel_resolution=2;sp=curve.splines.new('POLY');sp.points.add(len(idx)-1)
for p,i in zip(sp.points,idx):p.co=(*(surface[i]/1000+np.array([0,.0002,0])),1)
sp.use_cyclic_u=True;o=bpy.data.objects.new('ORANGE_BOUNDARY_REVIEW_HELPER',curve);s.collection.objects.link(o);curve.materials.append(mat('boundary_orange',(1,.35,.025)))
floor=bpy.data.meshes.new('studio');floor.from_pydata([(-1,-1,-.0005),(1,-1,-.0005),(1,1,-.0005),(-1,1,-.0005)],[],[(0,1,2,3)]);o=bpy.data.objects.new('STUDIO_NOT_PRODUCT',floor);s.collection.objects.link(o);floor.materials.append(mat('studio',(.85,.88,.92)))
for label,pos,power in [('Key',(-.35,-.5,.65),3.3),('Fill',(.4,-.25,.4),1.5),('Rim',(.15,.4,.6),2.2)]:
 l=bpy.data.lights.new(label,'AREA');l.energy=power;l.shape='DISK';l.size=.5;o=bpy.data.objects.new(label,l);s.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,.02,.15))-o.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.objects.new('H4_preview_camera',bpy.data.cameras.new('H4_preview_camera'));s.collection.objects.link(cam);s.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.34
t=Vector((0,.015,.15));a=math.radians(150);cam.location=t+Vector((math.sin(a),-math.cos(a),.16))*.8;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler()
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=500;s.render.resolution_y=700;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.filepath=str(ROOT/'preview/H4_curved_blank_rear_3quarter_low.png');bpy.ops.render.render(write_still=True)
print('H4_SOURCE_UNCUT_CURVED_BLANK_PREVIEW_READY',flush=True)

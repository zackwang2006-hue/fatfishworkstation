"""Render actual H2A BRep tessellations beside unchanged approved character meshes."""
from pathlib import Path
import bpy,bmesh,math,json,struct,numpy as np,hashlib
from mathutils import Vector
ROOT=Path(__file__).resolve().parent; PRE=ROOT/'preview';PRE.mkdir(exist_ok=True)
REPORT=json.loads((ROOT/'evidence/structure-report.json').read_text(encoding='utf-8'))
SOURCE=bpy.data.scenes['H1_SourceDerived_Q_220mm']
CHARACTER=[o for o in SOURCE.objects if o.type=='MESH' and 'source_object' in o]
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute

def stl_mesh(path,name):
    data=path.read_bytes();n=struct.unpack_from('<I',data,80)[0]
    if len(data)!=84+50*n:raise ValueError('Expected binary STL: '+str(path))
    dtype=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attribute','<u2')])
    vertices=np.frombuffer(data,dtype=dtype,offset=84,count=n)['vertices'].reshape(-1,3).astype(float)*.001
    unique,index=np.unique(vertices,axis=0,return_inverse=True)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(unique.tolist(),[],index.reshape(-1,3).tolist());mesh.update();return mesh

def material(name,colour):
    m=bpy.data.materials.get(name)
    if m:return m
    m=bpy.data.materials.new(name);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*colour,1);bs.inputs['Roughness'].default_value=.65
    return m

def new_scene(name):
    s=bpy.data.scenes.new(name);s.render.engine='CYCLES';s.cycles.samples=20;s.cycles.use_denoising=True;s.cycles.max_bounces=4;s.cycles.transparent_max_bounces=8
    s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=1000;s.render.resolution_y=1200;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
    s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=-.25
    s.world=bpy.data.worlds.new(name+'_World');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.88,.91,.96,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.5
    s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS';return s

ghost_materials={}
def clone_character(scene,section=False):
    objects=[]
    for original in CHARACTER:
        obj=original.copy();obj.data=original.data.copy();obj.name=scene.name+'_'+original.name;scene.collection.objects.link(obj)
        if section:
            bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.000001,plane_co=(0,0,0),plane_no=(1,0,0),clear_inner=True,clear_outer=False);bm.to_mesh(obj.data);bm.free()
        for i,m in enumerate(list(obj.data.materials)):
            key=(m.name,section)
            if key not in ghost_materials:
                gm=m.copy();gm.name=('CUT_SKIN_' if section else 'GHOST_SKIN_')+m.name
                bs=next(n for n in gm.node_tree.nodes if n.type=='BSDF_PRINCIPLED');socket=bs.inputs['Alpha'];links=list(socket.links)
                strength=.23 if section else .09
                if links:
                    origin=links[0].from_socket;gm.node_tree.links.remove(links[0]);mult=gm.node_tree.nodes.new('ShaderNodeMath');mult.operation='MULTIPLY';mult.inputs[1].default_value=strength;gm.node_tree.links.new(origin,mult.inputs[0]);gm.node_tree.links.new(mult.outputs[0],socket)
                else:socket.default_value=strength
                ghost_materials[key]=gm
            obj.data.materials[i]=ghost_materials[key]
        obj['purpose']='Unchanged approved exterior reference; section copy only; NOT printed shell';objects.append(obj)
    return objects

def add_parts(scene,section=False,clearances=False):
    objects=[]
    for row in REPORT['parts']:
        if row['kind'] in ['keepout','clearance'] and not clearances:continue
        path=ROOT/'output'/row['stl']
        if section:
            path=path.with_name(path.stem+'__section_X0.stl')
            if not path.exists():continue
        mesh=stl_mesh(path,scene.name+'_'+row['name']);obj=bpy.data.objects.new(row['name']+('_CUT' if section else ''),mesh);scene.collection.objects.link(obj)
        obj.data.materials.append(material('CAD_'+row['name'],row['colour']));obj['cad_source_step']=row['step'];obj['engineering_kind']=row['kind'];objects.append(obj)
    return objects

def setup_and_render(scene,objects,filename,azimuth,elevation):
    bpy.context.window.scene=scene
    pts=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    mn=Vector([min(p[i] for p in pts) for i in range(3)]);mx=Vector([max(p[i] for p in pts) for i in range(3)]);center=(mn+mx)/2;h=mx.z-mn.z
    floor_mesh=bpy.data.meshes.new(scene.name+'_Floor');floor_mesh.from_pydata([(-1,-1,-.001),(1,-1,-.001),(1,1,-.001),(-1,1,-.001)],[],[(0,1,2,3)])
    floor=bpy.data.objects.new(scene.name+'_STUDIO_NOT_PRODUCT',floor_mesh);scene.collection.objects.link(floor);floor.data.materials.append(material('H2A_StudioFloor',(.88,.90,.94)))
    for label,position,power in [('Key',(-.35,-.45,.55),3),('Fill',(.35,-.15,.35),1.5),('Rim',(.1,.4,.45),2)]:
        lamp=bpy.data.lights.new(scene.name+label,'AREA');lamp.energy=power;lamp.shape='DISK';lamp.size=.4;ob=bpy.data.objects.new(lamp.name,lamp);scene.collection.objects.link(ob);ob.location=position;ob.rotation_euler=(center-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new(scene.name+'_Camera',bpy.data.cameras.new(scene.name+'_CameraData'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO'
    a=math.radians(azimuth);e=math.radians(elevation);cam.location=center+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*max(h,.12)*3
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.view_layers[0].update()
    inv=cam.matrix_world.inverted();projected=[inv@p for p in pts];xmin=min(p.x for p in projected);xmax=max(p.x for p in projected);ymin=min(p.y for p in projected);ymax=max(p.y for p in projected)
    cam.location+=cam.matrix_world.to_quaternion()@Vector(((xmin+xmax)/2,(ymin+ymax)/2,0));cam.data.ortho_scale=max(ymax-ymin,(xmax-xmin)/(.83333333))*1.12
    scene.render.filepath=str(PRE/filename);bpy.ops.render.render(write_still=True,scene=scene.name)

def main():
    scene=new_scene('H2A_ApprovedSkin_InternalAssembly');objects=clone_character(scene)+add_parts(scene);setup_and_render(scene,objects,'H2A_assembly_under_approved_skin.png',32,10)
    cut=new_scene('H2A_X0_TrueCADSection');objects=clone_character(cut,True)+add_parts(cut,True);setup_and_render(cut,objects,'H2A_section_X0.png',-85,7)
    internal=new_scene('H2A_InternalStructure_RearService');objects=add_parts(internal);setup_and_render(internal,objects,'H2A_internal_rear_service.png',155,15)
    front=new_scene('H2A_InternalStructure_Front');objects=add_parts(front);setup_and_render(front,objects,'H2A_internal_front.png',25,13)
    bpy.context.window.scene=scene
    for text in bpy.data.texts:text.use_module=False
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H2A_approved_skin_internal_assembly.blend'),check_existing=False)
    approved=ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend'
    assert hashlib.sha256(approved.read_bytes()).hexdigest()=='db5d6d8a8aab07e0cf27c5662f43fef9441f88d4ac0ac1276d21c29c2b25bf7b'
    print('H2A_RENDER_COMPLETE background='+str(bpy.app.background)+' approved H1 unchanged')

if __name__=='__main__':main()

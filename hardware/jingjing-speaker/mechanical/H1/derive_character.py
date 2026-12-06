"""Derive H1 from real source meshes. Blender background, autoexec disabled.
Keeps source UVs/textures; poses source armature then bakes evaluated meshes.
"""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
import numpy as np

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output'; PRE=ROOT/'preview'; EVI=ROOT/'evidence'
for d in [OUT,PRE,EVI]: d.mkdir(exist_ok=True)
SOURCE_SCENE=bpy.context.scene
SOURCE_OBJECTS=[o for o in SOURCE_SCENE.objects if o.type=='MESH' and not o.hide_render]
RIG=next(o for o in SOURCE_SCENE.objects if o.type=='ARMATURE')
BASE_Y=-.27459847927093506
CONFIG={'source_file':'../source/tegnike-DeepSeek-chan.blend','source_commit':'3aceb037df7a8b8126efea89d3a75664d1af868d','target_height_m':.22,'source_neck_z':1.392842173576355,'target_neck_z':.137,'source_top_z':1.741,'upper_arm_global_y_degrees':{'L':68,'R':-68},'tail_relative_scale_xyz':[.30,.30,.85],'hair_depth_compression':{'front_threshold_m':-.040,'front_far_scale':.65,'rear_threshold_m':.025,'rear_far_scale':.55,'central_bangs_and_head_cover':'unchanged below thresholds'},'source_hips_y':BASE_Y,'status':'EXTERIOR_MESH_STUDY_NOT_PRINTABLE_ENCLOSURE','licence':'CC BY-NC-SA 4.0','credits':'Original character: 上善无形; maid design: ZipZipPipe; 3D source: ニケ (tegnike); H1 proportion/pose derivative: 鲸鲸工作台'}

def simple_material(source):
    name='H1_Surface_'+source.name
    if name in bpy.data.materials: return bpy.data.materials[name]
    mat=bpy.data.materials.new(name); mat.use_nodes=True
    mat.diffuse_color=source.diffuse_color
    nodes=mat.node_tree.nodes; nodes.clear(); out=nodes.new('ShaderNodeOutputMaterial'); bs=nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Roughness'].default_value=.92; bs.inputs['Specular IOR Level'].default_value=.15
    mat.node_tree.links.new(bs.outputs['BSDF'],out.inputs['Surface'])
    images=[n for n in source.node_tree.nodes if n.type=='TEX_IMAGE' and n.image] if source.use_nodes else []
    texsrc=next((n for n in images if 'BaseColor' in n.name),images[0] if images else None)
    if texsrc:
        tex=nodes.new('ShaderNodeTexImage'); tex.image=texsrc.image; tex.interpolation='Linear'
        mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value=.12
        mat.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    else:
        color=tuple(source.diffuse_color)
        if 'Inner' in source.name: color=(.16,.035,.06,1)
        if 'Teeth' in source.name: color=(.93,.90,.85,1)
        bs.inputs['Base Color'].default_value=color
        bs.inputs['Emission Color'].default_value=color; bs.inputs['Emission Strength'].default_value=.12
    mat['source_material']=source.name
    return mat

MAT_MAP={m.name:simple_material(m) for m in list(bpy.data.materials) if not m.name.startswith('H1_')}

def new_scene(name):
    scene=bpy.data.scenes.new(name); scene.render.engine='CYCLES'; scene.cycles.samples=24; scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4; scene.cycles.transparent_max_bounces=8
    scene.render.threads_mode='FIXED'; scene.render.threads=4
    scene.render.resolution_x=900; scene.render.resolution_y=1200; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'; scene.render.film_transparent=False
    scene.view_settings.view_transform='Standard'; scene.view_settings.look='None'; scene.view_settings.exposure=-.35
    scene.world=bpy.data.worlds.new(name+'_World'); scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.87,.90,.95,1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.5
    scene.unit_settings.system='METRIC'; scene.unit_settings.length_unit='MILLIMETERS'
    return scene

def bake_meshes(scene,prefix,warp=False):
    bpy.context.window.scene=SOURCE_SCENE; SOURCE_SCENE.view_layers[0].update(); deps=bpy.context.evaluated_depsgraph_get()
    result=[]; rows=[]
    for src in SOURCE_OBJECTS:
        evaluated=src.evaluated_get(deps)
        mesh=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=deps)
        obj=bpy.data.objects.new(prefix+src.name,mesh); scene.collection.objects.link(obj)
        mesh.transform(src.matrix_world)
        if warp:
            for vert in mesh.vertices: vert.co=deform(vert.co)
            if 'hair' in src.name.lower():
                for vert in mesh.vertices:
                    if vert.co.y>.025: vert.co.y=.025+(vert.co.y-.025)*.55
                    elif vert.co.y<-.040: vert.co.y=-.040+(vert.co.y+.040)*.65
            if 'whale_tail' in src.name:
                anchor=deform(Vector((0,-.2236,1.02)))
                for vert in mesh.vertices:
                    delta=vert.co-anchor
                    vert.co=anchor+Vector((delta.x*.30,delta.y*.30,delta.z*.85))
        for i,m in enumerate(list(mesh.materials)):
            if m: mesh.materials[i]=MAT_MAP[m.name]
        for poly in mesh.polygons: poly.use_smooth=True
        obj['source_object']=src.name; obj['source_vertex_count']=len(src.data.vertices); obj['derivative_status']=CONFIG['status']; obj['licence']='CC BY-NC-SA 4.0'
        rows.append({'source':src.name,'source_vertices':len(src.data.vertices),'derived_vertices':len(mesh.vertices),'uv_layers':[u.name for u in mesh.uv_layers]})
        result.append(obj)
    return result,rows

def smooth(a,b,z):
    t=max(0,min(1,(z-a)/(b-a))); return t*t*(3-2*t)

def deform(co):
    x,y,z=co
    # Continuous source-space warp: fuller Q torso and skirt, source face remains uniform.
    waist=smooth(.20,1.10,z); neck=smooth(1.20,1.392842,z)
    sx=(.1203+.100*waist)*(1-neck)+.258*neck
    sy=(.127+.170*waist)*(1-neck)+.258*neck
    if z<=1.1: nz=z*(.103/1.1)
    elif z<=CONFIG['source_neck_z']: nz=.103+(z-1.1)*(.034/(CONFIG['source_neck_z']-1.1))
    else: nz=.137+(z-CONFIG['source_neck_z'])*(.083/(CONFIG['source_top_z']-CONFIG['source_neck_z']))
    return Vector((x*sx,(y-BASE_Y)*sy,nz))

def bounds(objects):
    pts=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    mn=Vector(tuple(min(v[i] for v in pts) for i in range(3))); mx=Vector(tuple(max(v[i] for v in pts) for i in range(3)))
    return mn,mx

def studio(scene,objects):
    mn,mx=bounds(objects); centre=(mn+mx)/2; height=mx.z-mn.z
    # Matte studio floor is only a rendering context; it is not a speaker base.
    mesh=bpy.data.meshes.new(scene.name+'_FloorMesh'); s=height*4
    mesh.from_pydata([(-s,-s,mn.z-.002*height),(s,-s,mn.z-.002*height),(s,s,mn.z-.002*height),(-s,s,mn.z-.002*height)],[],[(0,1,2,3)])
    floor=bpy.data.objects.new(scene.name+'_StudioFloor_NOT_PRODUCT',mesh); scene.collection.objects.link(floor)
    material=bpy.data.materials.new(scene.name+'_FloorMat'); material.diffuse_color=(.86,.89,.94,1); material.use_nodes=True
    bs=material.node_tree.nodes.get('Principled BSDF'); bs.inputs['Base Color'].default_value=(.86,.89,.94,1); bs.inputs['Roughness'].default_value=1
    floor.data.materials.append(material)
    for name,pos,power,size in [('Key',(-1.3,-2.0,2.7),40,2),('Fill',(1.6,-.7,1.8),20,2.3),('Rim',(.5,1.5,2.4),30,1.5)]:
        data=bpy.data.lights.new(scene.name+'_'+name,'AREA'); data.energy=power*height*height; data.shape='DISK'; data.size=size*height
        light=bpy.data.objects.new(data.name,data); scene.collection.objects.link(light); light.location=Vector((pos[0]*height+centre.x,pos[1]*height+centre.y,pos[2]*height))
        light.rotation_euler=(centre-light.location).to_track_quat('-Z','Y').to_euler()
    camera=bpy.data.objects.new(scene.name+'_Camera',bpy.data.cameras.new(scene.name+'_CameraData')); scene.collection.objects.link(camera); scene.camera=camera; camera.data.type='ORTHO'; camera.data.lens=50
    return camera,mn,mx

def render(scene,objects,prefix,views):
    camera,mn,mx=studio(scene,objects); centre=(mn+mx)/2; h=mx.z-mn.z
    bpy.context.window.scene=scene
    for name,angle,elev in views:
        a=math.radians(angle); e=math.radians(elev); distance=3*h
        target=Vector((centre.x,centre.y,centre.z))
        camera.location=target+Vector((math.sin(a)*math.cos(e)*distance,-math.cos(a)*math.cos(e)*distance,math.sin(e)*distance))
        camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
        scene.view_layers[0].update()
        aspect=scene.render.resolution_x/scene.render.resolution_y
        # Orthographic framing measured from projected real mesh bounds.
        inv=camera.matrix_world.inverted(); projected=[inv@(o.matrix_world@v.co) for o in objects for v in o.data.vertices]
        width=max(p.x for p in projected)-min(p.x for p in projected); ph=max(p.y for p in projected)-min(p.y for p in projected)
        dx=(max(p.x for p in projected)+min(p.x for p in projected))/2
        dy=(max(p.y for p in projected)+min(p.y for p in projected))/2
        camera.location+=camera.matrix_world.to_quaternion()@Vector((dx,dy,0))
        camera.data.ortho_scale=max(ph,width/aspect)*1.12
        scene.view_layers[0].update()
        if name=='perspective':
            scene['presentation_camera_matrix']=[value for row in camera.matrix_world for value in row]
            scene['presentation_camera_ortho']=camera.data.ortho_scale
        scene.render.filepath=str(PRE/(prefix+'_'+name+'.png'))
        bpy.ops.render.render(write_still=True,scene=scene.name)

def pose_arms():
    for side,angle in CONFIG['upper_arm_global_y_degrees'].items():
        pb=RIG.pose.bones['upper_arm.'+side]; rest=pb.bone.matrix_local.to_quaternion()
        q=Quaternion(Vector((0,1,0)),math.radians(angle)); pb.rotation_mode='QUATERNION'; pb.rotation_quaternion=rest.inverted()@q@rest
    SOURCE_SCENE.view_layers[0].update()

def add_reference_boxes(scene):
    collection=bpy.data.collections.new('ENGINEERING_ENVELOPES_NOT_SHELL'); scene.collection.children.link(collection); collection.hide_render=True
    boxes=[('REF_main_pcb',(65,1.6,55),(0,27.8,62.5)),('REF_audio_pcb',(60,1.6,25),(0,-23.2,112.5)),('REF_acoustic_rear_chamber',(62,48,78),(0,-8,58))]
    for name,size,c in boxes:
        x,y,z=[q*.0005 for q in size]; cx,cy,cz=[q*.001 for q in c]
        verts=[(cx+sx*x,cy+sy*y,cz+sz*z) for sx,sy,sz in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        obj=bpy.data.objects.new(name,mesh); collection.objects.link(obj); obj.display_type='WIRE'; obj.hide_render=True; obj['status']='Constraint envelope only; no shell-fit claim'

def engineering_overlay(derived,main_scene):
    scene=new_scene('H1_Engineering_Overlay_UNVERIFIED'); scene.cycles.samples=32
    ghosts=[]; ghost_mats={}
    for original in derived:
        obj=original.copy(); obj.data=original.data.copy(); obj.name='OVERLAY_'+original.name; scene.collection.objects.link(obj)
        for i,mat in enumerate(list(obj.data.materials)):
            if mat.name not in ghost_mats:
                gm=mat.copy(); gm.name='OVERLAY_Ghost_'+mat.name
                bs=next(n for n in gm.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
                socket=bs.inputs['Alpha']; links=list(socket.links)
                if links:
                    origin=links[0].from_socket; gm.node_tree.links.remove(links[0]); multiply=gm.node_tree.nodes.new('ShaderNodeMath'); multiply.operation='MULTIPLY'; multiply.inputs[1].default_value=.13; gm.node_tree.links.new(origin,multiply.inputs[0]); gm.node_tree.links.new(multiply.outputs[0],socket)
                else: socket.default_value=.13
                ghost_mats[mat.name]=gm
            obj.data.materials[i]=ghost_mats[mat.name]
        ghosts.append(obj)
    colours={'REF_main_pcb':(.02,.65,.35,1),'REF_audio_pcb':(1,.6,.03,1),'REF_acoustic_rear_chamber':(.85,.06,.14,1)}
    refs=[]
    for original in main_scene.objects:
        if original.name not in colours:continue
        obj=original.copy(); obj.data=original.data.copy(); obj.hide_render=False; scene.collection.objects.link(obj); obj.display_type='SOLID'
        mat=bpy.data.materials.new('OVERLAY_'+original.name); mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF'); bs.inputs['Base Color'].default_value=colours[original.name]; bs.inputs['Emission Color'].default_value=colours[original.name]; bs.inputs['Emission Strength'].default_value=.15; bs.inputs['Roughness'].default_value=.8
        obj.data.materials.clear();obj.data.materials.append(mat);refs.append(obj)
    render(scene,ghosts+refs,'H1_ENGINEERING',[('overlay',28,8)])
    return scene

def export(scene,objects):
    bpy.context.window.scene=scene; bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.gltf(filepath=str(OUT/'Jingjing_H1_source_derived_Q.glb'),export_format='GLB',use_selection=True,export_animations=False,export_extras=True,export_yup=True)
    if 'presentation_camera_matrix' in scene:
        matrix_values=list(scene['presentation_camera_matrix'])
        scene.camera.matrix_world=Matrix([matrix_values[i:i+4] for i in range(0,16,4)]); scene.camera.data.ortho_scale=scene['presentation_camera_ortho']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D': area.spaces.active.region_3d.view_perspective='CAMERA'
    for text in bpy.data.texts: text.use_module=False
    # Source .blend stays intact on disk. Derived file keeps baked source comparison,
    # not the unused imported armature, driver datablocks or runnable source scene.
    for obj in list(SOURCE_SCENE.objects): bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.scenes.remove(SOURCE_SCENE)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Jingjing_H1_source_derived_Q.blend'),check_existing=False)

def main():
    assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
    original_scene=new_scene('SOURCE_RestPose_Comparison'); orig,origrows=bake_meshes(original_scene,'SOURCE_')
    pose_arms()
    h1_scene=new_scene('H1_SourceDerived_Q_220mm'); derived,rows=bake_meshes(h1_scene,'H1_',True)
    add_reference_boxes(h1_scene)
    mn,mx=bounds(derived)
    CONFIG['derived_bounds_m']={'min':list(mn),'max':list(mx),'size':list(mx-mn)}
    def measure(group):
        a,b=bounds(group);return {'min':[round(x*1000,3) for x in a],'max':[round(x*1000,3) for x in b],'size':[round(x*1000,3) for x in b-a]}
    CONFIG['measurements_mm']={'overall':measure(derived),'source_skirt':measure([o for o in derived if o['source_object']=='Spring_59_skirt']),'source_head':measure([o for o in derived if o['source_object']=='Head']),'source_tail':measure([o for o in derived if 'whale_tail' in o['source_object']]),'source_hair_combined':measure([o for o in derived if 'hair' in o['source_object'].lower()])}
    CONFIG['engineering_reference_status']={'main_pcb_mm':[65,55,1.6],'audio_pcb_mm':[60,25,1.6],'rear_chamber_mm':[62,48,78],'status':'Old H0 envelopes overlaid at old coordinates only. H1 exterior has NOT been hollowed; no no-interference or acoustic/thermal claim. Shape approval pending.'}
    CONFIG['mesh_provenance']=rows; CONFIG['source_meshes']=len(orig); CONFIG['derived_meshes']=len(derived)
    CONFIG['source_vertices']=sum(len(o.data.vertices) for o in SOURCE_OBJECTS); CONFIG['derived_vertices']=sum(len(o.data.vertices) for o in derived)
    CONFIG['preserved_features']=['source Head facial mesh and UV eyes/mouth','source per-strand long blue hair meshes','source whale-ear/headband accessories','source maid bodice, skirt, apron and whale motif texture','source whale tail and ribbons']
    (EVI/'derivation-report.json').write_text(json.dumps(CONFIG,ensure_ascii=False,indent=2),encoding='utf-8')
    render(h1_scene,derived,'H1',[('perspective',28,8),('front',0,0),('side',90,0),('back',180,0)])
    # The source comparison uses the same 3D rendering pipeline and original rest geometry.
    original_scene.render.resolution_x=700; original_scene.render.resolution_y=1000; original_scene.cycles.samples=16
    render(original_scene,orig,'SOURCE',[('front',0,0),('side',90,0),('back',180,0)])
    engineering_overlay(derived,h1_scene)
    bpy.context.window.scene=h1_scene
    export(h1_scene,derived)
    print('H1_COMPLETE '+json.dumps({'meshes':len(derived),'vertices':CONFIG['derived_vertices'],'bounds':CONFIG['derived_bounds_m'],'file':str(OUT/'Jingjing_H1_source_derived_Q.blend')},ensure_ascii=False))

if __name__=='__main__': main()

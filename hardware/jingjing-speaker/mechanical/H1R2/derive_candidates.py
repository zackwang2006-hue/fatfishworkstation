"""Appearance-first R2 candidates, freshly baked from original author .blend."""
import bpy,math,json,hashlib,struct
from pathlib import Path
from mathutils import Vector,Quaternion
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview-low';OUT=ROOT/'output';EVI=ROOT/'evidence'
for p in [PRE,OUT,EVI]:p.mkdir(parents=True,exist_ok=True)
SOURCE=bpy.context.scene;OBJECTS=[o for o in SOURCE.objects if o.type=='MESH' and not o.hide_render];RIG=next(o for o in SOURCE.objects if o.type=='ARMATURE')
NECK=1.392842173576355;TOP=1.741;BASE_Y=-.27459847927093506
CONFIGS=[
 {'id':'A','label':'Refined elongated Q','target_height_m':.250,'nominal_neck_to_crown_units':3.8,'waist_z_m':.137,'skirt_hem_z_m':.057,'body_xy_lower':.135,'body_xy_upper':.158,'skirt_xy_lower':.093,'hair_lower_x_factor':.72,'hair_lower_y_factor':.56},
 {'id':'B','label':'Closer to original girl proportions','target_height_m':.260,'nominal_neck_to_crown_units':4.5,'waist_z_m':.153,'skirt_hem_z_m':.064,'body_xy_lower':.143,'body_xy_upper':.161,'skirt_xy_lower':.092,'hair_lower_x_factor':.75,'hair_lower_y_factor':.60},
]
for cfg in CONFIGS:
 cfg['head_uniform_scale']=(cfg['target_height_m']/cfg['nominal_neck_to_crown_units'])/(TOP-NECK)
 cfg['neck_z_m']=cfg['target_height_m']-cfg['target_height_m']/cfg['nominal_neck_to_crown_units']
 cfg['upper_arm_global_y_degrees']={'L':64,'R':-64};cfg['tail_uniform_relative_scale']=.5

def smooth(a,b,z):
 t=max(0.,min(1.,(z-a)/(b-a)));return t*t*(3-2*t)
def body(co,c):
 x,y,z=co
 if z>=NECK:return Vector((x*c['head_uniform_scale'],(y-BASE_Y)*c['head_uniform_scale'],c['neck_z_m']+(z-NECK)*c['head_uniform_scale']))
 if z<=1.10:nz=z*c['waist_z_m']/1.10
 else:nz=c['waist_z_m']+(z-1.10)*(c['neck_z_m']-c['waist_z_m'])/(NECK-1.10)
 t=smooth(.9,1.2,z);scale=c['body_xy_lower']*(1-t)+c['body_xy_upper']*t
 n=smooth(1.24,NECK,z);scale=scale*(1-n)+c['head_uniform_scale']*n
 return Vector((x*scale,(y-BASE_Y)*scale,nz))
def transform(co,name,c):
 x,y,z=co
 if name=='Head':return Vector((x*c['head_uniform_scale'],(y-BASE_Y)*c['head_uniform_scale'],c['neck_z_m']+(z-NECK)*c['head_uniform_scale']))
 if 'hair' in name.lower():
  # Every strand uses the head's uniform transform; the low strands are gathered,
  # never subjected to the old body's drastic vertical squash.
  p=Vector((x*c['head_uniform_scale'],(y-BASE_Y)*c['head_uniform_scale'],c['neck_z_m']+(z-NECK)*c['head_uniform_scale']))
  lower=1-smooth(1.02,1.43,z)
  p.x*=1-lower*(1-c['hair_lower_x_factor']);p.y*=1-lower*(1-c['hair_lower_y_factor'])
  return p
 if name=='Spring_59_skirt':
  t=max(0.,min(1.,(z-.1742987483739853)/(1.1006625890731812-.1742987483739853)))
  waist_scale=body(Vector((1,BASE_Y,1.1006625890731812)),c).x
  scale=c['skirt_xy_lower']*(1-smooth(.45,1.,t))+waist_scale*smooth(.45,1.,t)
  nz=c['skirt_hem_z_m']+(c['waist_z_m']-c['skirt_hem_z_m'])*t
  return Vector((x*scale,(y-BASE_Y)*scale,nz))
 p=body(co,c)
 if 'whale_tail' in name:
  anchor=body(Vector((0,-.2236,1.02)),c);p=anchor+(p-anchor)*.5
 return p

def simple_material(source):
 name='R2_Surface_'+source.name
 if name in bpy.data.materials:return bpy.data.materials[name]
 m=bpy.data.materials.new(name);m.use_nodes=True;nodes=m.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');bs=nodes.new('ShaderNodeBsdfPrincipled');m.node_tree.links.new(bs.outputs['BSDF'],out.inputs['Surface'])
 bs.inputs['Roughness'].default_value=.9;bs.inputs['Specular IOR Level'].default_value=.1
 images=[n for n in source.node_tree.nodes if n.type=='TEX_IMAGE' and n.image] if source.use_nodes else []
 source_tex=next((n for n in images if 'BaseColor' in n.name),images[0] if images else None)
 if source_tex:
  tex=nodes.new('ShaderNodeTexImage');tex.image=source_tex.image;m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color']);m.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
 else:
  col=tuple(source.diffuse_color)
  if 'Inner' in source.name:col=(.16,.035,.06,1)
  if 'Teeth' in source.name:col=(.93,.90,.85,1)
  bs.inputs['Base Color'].default_value=col
 m['source_material']=source.name;return m
MATS={m.name:simple_material(m) for m in list(bpy.data.materials) if not m.name.startswith('R2_')}

def fingerprints(mesh):
 t=hashlib.sha256();u=hashlib.sha256()
 for p in mesh.polygons:t.update(struct.pack('<I',len(p.vertices)));t.update(struct.pack('<'+'I'*len(p.vertices),*p.vertices))
 for layer in mesh.uv_layers:
  for p in layer.data:u.update(struct.pack('<ff',*p.uv))
 return {'topology':t.hexdigest(),'uv':u.hexdigest()}
def bounds(objects):
 points=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
 mn=Vector([min(p[i] for p in points) for i in range(3)]);mx=Vector([max(p[i] for p in points) for i in range(3)])
 return {'min_mm':[round(v*1000,3) for v in mn],'max_mm':[round(v*1000,3) for v in mx],'size_mm':[round(v*1000,3) for v in mx-mn]}
def scene_new(name):
 s=bpy.data.scenes.new(name);s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=True;s.cycles.max_bounces=4;s.cycles.transparent_max_bounces=8
 s.render.threads_mode='FIXED';s.render.threads=4;s.render.resolution_x=500;s.render.resolution_y=700;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
 s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=-.45
 s.world=bpy.data.worlds.new(name+'_World');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.9,.91,.94,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.55
 s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS';return s
def studio(scene):
 plane=bpy.data.meshes.new(scene.name+'_StudioFloor');plane.from_pydata([(-1,-1,-.0004),(1,-1,-.0004),(1,1,-.0004),(-1,1,-.0004)],[],[(0,1,2,3)])
 ob=bpy.data.objects.new(scene.name+'_STUDIO_NOT_PRODUCT',plane);scene.collection.objects.link(ob)
 mat=bpy.data.materials.new(scene.name+'_Floor');mat.diffuse_color=(.87,.89,.93,1);mat.use_nodes=True;mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.87,.89,.93,1);mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=1;ob.data.materials.append(mat)
 for label,pos,power in [('Key',(-.32,-.48,.58),2.2),('Fill',(.35,-.2,.38),1.0),('Rim',(.1,.35,.5),1.5)]:
  data=bpy.data.lights.new(scene.name+label,'AREA');data.energy=power;data.shape='DISK';data.size=.45;ob=bpy.data.objects.new(data.name,data);scene.collection.objects.link(ob);ob.location=pos;ob.rotation_euler=(Vector((0,0,.13))-ob.location).to_track_quat('-Z','Y').to_euler()
 camera=bpy.data.objects.new(scene.name+'_Camera',bpy.data.cameras.new(scene.name+'_CameraData'));scene.collection.objects.link(camera);camera.data.type='ORTHO';camera.data.ortho_scale=.300;scene.camera=camera
 return camera
def render(scene,camera,prefix,view):
 angle,elevation={'front':(0,0),'side':(90,0),'threequarter':(28,6)}[view]
 a=math.radians(angle);e=math.radians(elevation);target=Vector((0,.015,.130))
 camera.location=target+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8;camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
 bpy.context.window.scene=scene;scene.view_layers[0].update();scene.render.filepath=str(PRE/(prefix+'_'+view+'.png'));bpy.ops.render.render(write_still=True,scene=scene.name)
 print('R2_PREVIEW_READY '+str(PRE/(prefix+'_'+view+'.png')),flush=True)

def build_candidate(c):
 s=scene_new('R2_'+c['id']);bpy.context.window.scene=SOURCE;SOURCE.view_layers[0].update();deps=bpy.context.evaluated_depsgraph_get();result=[];rows=[]
 for original in OBJECTS:
  mesh=bpy.data.meshes.new_from_object(original.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps);before=fingerprints(mesh);mesh.transform(original.matrix_world)
  for v in mesh.vertices:v.co=transform(v.co,original.name,c)
  for i,m in enumerate(list(mesh.materials)):
   if m:mesh.materials[i]=MATS[m.name]
  for poly in mesh.polygons:poly.use_smooth=True
  obj=bpy.data.objects.new('R2_'+c['id']+'_'+original.name,mesh);s.collection.objects.link(obj);obj['source_object']=original.name;obj['license']='CC BY-NC-SA4.0';obj['candidate_status']='APPEARANCE_CANDIDATE_NO_FIT_OR_PRINT_CLAIM';result.append(obj)
  after=fingerprints(mesh);assert before==after
  rows.append({'source':original.name,'source_vertices':len(original.data.vertices),'derived_vertices':len(mesh.vertices),'topology_and_uv_preserved':True,**after})
 c['measurements']={'overall':bounds(result),'skirt':bounds([o for o in result if o['source_object']=='Spring_59_skirt']),'head':bounds([o for o in result if o['source_object']=='Head']),'hair':bounds([o for o in result if 'hair' in o['source_object'].lower()])};c['meshes']=len(result);c['vertices']=sum(len(o.data.vertices) for o in result);c['mesh_provenance']=rows
 return s,result,studio(s)

def main():
 assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
 for side,angle in [('L',64),('R',-64)]:
  b=RIG.pose.bones['upper_arm.'+side];q=b.bone.matrix_local.to_quaternion();b.rotation_mode='QUATERNION';b.rotation_quaternion=q.inverted()@Quaternion(Vector((0,1,0)),math.radians(angle))@q
 SOURCE.view_layers[0].update();candidates=[]
 for c in CONFIGS:
  s,objects,cam=build_candidate(c);candidates.append((c,s,objects,cam))
  (EVI/('candidate_'+c['id']+'.json')).write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
  render(s,cam,c['id'],'front');render(s,cam,c['id'],'side')
 for c,s,objects,cam in candidates:render(s,cam,c['id'],'threequarter')
 # Read previous H1 only to render a physical same-scale comparison. No editing/saving it.
 old_path=ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend'
 with bpy.data.libraries.load(str(old_path),link=False) as (available,chosen):chosen.scenes=['H1_SourceDerived_Q_220mm']
 old_scene=chosen.scenes[0];old=scene_new('R2_COMPARISON_OLD_H1')
 for source in old_scene.objects:
  if source.type=='MESH' and 'source_object' in source:
   obj=source.copy();obj.data=source.data.copy();old.collection.objects.link(obj)
   # Standardize shader lighting response while retaining old source textures.
   for i,m in enumerate(list(obj.data.materials)):
    if m and 'source_material' in m and m['source_material'] in MATS:obj.data.materials[i]=MATS[m['source_material']]
 cam=studio(old)
 for view in ['front','side','threequarter']:render(old,cam,'OLD_H1',view)
 for text in bpy.data.texts:text.use_module=False
 bpy.context.window.scene=candidates[0][1]
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'H1R2_low_preview_candidates.blend'),check_existing=False)
 report={'status':'LOW_RES_APPEARANCE_COMPARISON_NO_FIT_OR_MANUFACTURE_CLAIM','source_file':'../source/tegnike-DeepSeek-chan.blend','source_commit':'3aceb037df7a8b8126efea89d3a75664d1af868d','source_sha256':hashlib.sha256((ROOT.parent/'source/tegnike-DeepSeek-chan.blend').read_bytes()).hexdigest(),'old_H1_sha256':hashlib.sha256(old_path.read_bytes()).hexdigest(),'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'matched_camera':{'orthographic_height_mm':300,'resolution':[500,700],'samples':8,'target_world_mm':[0,15,130]},'head_ratio_qualification':'Neck-to-crown source interval is a reproducible proxy, not an anatomical skull measurement. Visual head-count is provisional.','candidates':CONFIGS}
 (EVI/'candidate-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');(ROOT/'parameters.json').write_text(json.dumps(CONFIGS,ensure_ascii=False,indent=2),encoding='utf-8')
 print('R2_LOW_PREVIEWS_COMPLETE',flush=True)
if __name__=='__main__':main()

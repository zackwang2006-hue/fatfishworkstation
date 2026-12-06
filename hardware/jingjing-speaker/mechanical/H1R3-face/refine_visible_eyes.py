"""Iteration3: change actual visible eye cards, retaining authored alpha/UV.
The color adjustment is baked by Blender into a material texture for GLB parity.
"""
import bpy,math,json
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;(ROOT/'textures').mkdir(exist_ok=True)
s=bpy.context.scene;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data
source_mat=m.materials[0];source_image=next(n.image for n in source_mat.node_tree.nodes if n.type=='TEX_IMAGE')
# Temporary copy uses a single emit shader to bake an edited material atlas.
temp=o.copy();temp.data=o.data.copy();s.collection.objects.link(temp);temp.name='TEMP_EYE_MATERIAL_BAKE_ONLY';temp.data.materials.clear()
mat=bpy.data.materials.new('H1R3_Eye_Color_Bake_Shader');mat.use_nodes=True;ns=mat.node_tree.nodes;ns.clear();ln=mat.node_tree.links
out=ns.new('ShaderNodeOutputMaterial');emit=ns.new('ShaderNodeEmission');ln.new(emit.outputs[0],out.inputs['Surface']);tex=ns.new('ShaderNodeTexImage');tex.image=source_image
hsv=ns.new('ShaderNodeHueSaturation');hsv.inputs['Saturation'].default_value=.62;hsv.inputs['Value'].default_value=.84;ln.new(tex.outputs['Color'],hsv.inputs['Color'])
sep=ns.new('ShaderNodeSeparateColor');ln.new(tex.outputs['Color'],sep.inputs[0])
def mathnode(op,a,b):
 n=ns.new('ShaderNodeMath');n.operation=op
 for idx,value in enumerate([a,b]):
  if isinstance(value,(int,float)):n.inputs[idx].default_value=value
  else:ln.new(value,n.inputs[idx])
 return n.outputs[0]
red=mathnode('MULTIPLY',mathnode('GREATER_THAN',sep.outputs['Red'],mathnode('MULTIPLY',sep.outputs['Green'],1.35)),mathnode('GREATER_THAN',sep.outputs['Red'],mathnode('MULTIPLY',sep.outputs['Blue'],1.15)))
mix=ns.new('ShaderNodeMixRGB');mix.blend_type='MIX';ln.new(red,mix.inputs[0]);ln.new(hsv.outputs[0],mix.inputs[1]);mix.inputs[2].default_value=(.025,.035,.065,1);ln.new(mix.outputs[0],emit.inputs['Color'])
atlas=bpy.data.images.new('H1R3_Matte_Eye_Atlas',width=2048,height=2048,alpha=True);atlas.colorspace_settings.name='sRGB';dest=ns.new('ShaderNodeTexImage');dest.image=atlas;ns.active=dest
temp.data.materials.append(mat)
for p in temp.data.polygons:p.material_index=0
bpy.ops.object.select_all(action='DESELECT');temp.select_set(True);bpy.context.view_layer.objects.active=temp
s.render.bake.use_clear=True;s.render.bake.margin=4;s.cycles.samples=1;bpy.ops.object.bake(type='EMIT')
atlas.filepath_raw=str(ROOT/'textures/H1R3_matte_eye_atlas.png');atlas.file_format='PNG';atlas.save();atlas.pack()
bpy.data.objects.remove(temp,do_unlink=True)
paint=bpy.data.materials.new('H1R3_Visible_Matte_Eye_Cards');paint.use_nodes=True;bs=paint.node_tree.nodes['Principled BSDF'];bs.inputs['Roughness'].default_value=1;bs.inputs['Specular IOR Level'].default_value=0;bs.inputs['Emission Color'].default_value=(.018,.024,.04,1);bs.inputs['Emission Strength'].default_value=1
t=paint.node_tree.nodes.new('ShaderNodeTexImage');t.image=atlas;paint.node_tree.links.new(t.outputs['Color'],bs.inputs['Base Color']);a=paint.node_tree.nodes.new('ShaderNodeTexImage');a.image=source_image;paint.node_tree.links.new(a.outputs['Alpha'],bs.inputs['Alpha'])
m.materials.append(paint);index=len(m.materials)-1
# Surviving material0 on low front eye surfaces corresponds to the alpha-cutout eye cards.
count=0
for p in m.polygons:
 center=sum((m.vertices[i].co for i in p.vertices),Vector())/len(p.vertices)
 if p.material_index==0 and 0.002<abs(center.x)<.016 and .202<center.z<.210 and center.y<-.005:p.material_index=index;count+=1
for view,angle in [('front',0),('threequarter',25)]:
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low'/('R3c_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R3c_face_preview.blend'),check_existing=False)
(ROOT/'evidence/material-iteration3.json').write_text(json.dumps({'status':'FACE_CANDIDATE_PENDING_REVIEW','actual_visible_eye_card_polygons_updated':count,'baked_material_texture':'textures/H1R3_matte_eye_atlas.png','bake_method':'Blender EMIT bake of source UV texture with saturation0.62/value0.84; red-dominant eye outline mapped to dark blue-gray. Original alpha preserved in separate texture input.','geometry_changed_from_R3b':False,'notes':['Image is a real 3D material asset, not a replacement for geometry or a photo render filter.','Subjective face acceptance remains pending.']},indent=2),encoding='utf-8')
print('R3C_FACE_READY',count,flush=True)

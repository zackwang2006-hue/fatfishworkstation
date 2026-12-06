"""Iteration2: retain eye alpha cutouts and authored iris drawing; soften tint."""
import bpy,math,json
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data
old=m.materials[0];old_tex=next(n for n in old.node_tree.nodes if n.type=='TEX_IMAGE');paint=m.color_attributes['H1R3_FACE_PAINT']
for value in paint.data:value.color=(1,1,1,1)
for p in m.polygons:
 if m.materials[p.material_index].name=='H1R3_Soft_Sclera':p.material_index=0
 if m.materials[p.material_index].name=='H1R3_Painted_Blue_Iris':
  for i in p.loop_indices:paint.data[i].color=(.58,.64,.82,1)
# Alpha masks remain significant on the author's thin lash cards.
for mat in m.materials:
 if mat.name in ['H1R3_Ink_Upper_Lash','H1R3_Soft_Brow','H1R3_Painted_Skin']:
  tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=old_tex.image;mat.node_tree.links.new(tex.outputs['Alpha'],mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'])
iris=bpy.data.materials['H1R3_Painted_Blue_Iris'];nodes=iris.node_tree.nodes;bs=nodes['Principled BSDF'];tex=nodes.new('ShaderNodeTexImage');tex.image=old_tex.image;vcol=next(n for n in nodes if n.type=='VERTEX_COLOR');mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;iris.node_tree.links.new(tex.outputs['Color'],mix.inputs[1]);iris.node_tree.links.new(vcol.outputs['Color'],mix.inputs[2]);iris.node_tree.links.new(mix.outputs['Color'],bs.inputs['Base Color']);iris.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha']);bs.inputs['Specular IOR Level'].default_value=0;bs.inputs['Roughness'].default_value=1
for view,angle in [('front',0),('threequarter',25)]:
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low'/('R3b_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R3b_face_preview.blend'),check_existing=False)
(ROOT/'evidence/material-iteration2.json').write_text(json.dumps({'status':'CANDIDATE_NOT_APPROVED','failed_iteration1':'Opaque replacement of alpha-masked eyelash cards produced white blocks; retained as failure evidence.','changes':['Restored original cutout eye-region cards and alpha for changed eyelid/skin materials.','Retained author iris drawing with matte shader and vertex-color factor [0.58,0.64,0.82].','Preserved local face geometry changes; no body edits.']},indent=2),encoding='utf-8')
print('R3B_FACE_READY',flush=True)

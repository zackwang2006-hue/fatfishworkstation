"""Explicit painted-anime face candidate; geometry edits are retained from R3."""
import bpy,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data;colors=m.color_attributes['H1R3_FACE_PAINT']
for p in m.polygons:
 name=m.materials[p.material_index].name
 if name not in ['H1R3_Painted_Skin','H1R3_Painted_Blue_Iris']:continue
 for li in p.loop_indices:
  x,y,z=np.array(m.vertices[m.loops[li].vertex_index].co)*1000
  if name=='H1R3_Painted_Skin':
   col=np.array([.72,.55,.49]);blush=.18*(math.exp(-((x-10)/4.0)**2-((z-199.4)/2.6)**2)+math.exp(-((x+10)/4.0)**2-((z-199.4)/2.6)**2));col=col*(1-blush)+np.array([.79,.44,.42])*blush
   nose=.09*math.exp(-((x-.4)/.72)**2-((z-199.5)/.50)**2);col*=1-nose
  else:
   cx=-7.78 if x<0 else 7.75;t=max(0,min(1,(z-201.5)/6.4));col=np.array([.12,.30,.62])*(1-t)+np.array([.025,.05,.16])*t
   pupil=((x-cx)/1.0)**2+((z-204.8)/1.95)**2;mix=max(0,min(1,(1.25-pupil)/.42));col=col*(1-mix)+np.array([.014,.028,.070])*mix
  colors.data[li].color=tuple(col)+(1,)
for name in ['H1R3_Painted_Skin','H1R3_Painted_Blue_Iris']:
 mat=bpy.data.materials[name];ns=mat.node_tree.nodes;ln=mat.node_tree.links;out=next(n for n in ns if n.type=='OUTPUT_MATERIAL');color=ns.new('ShaderNodeVertexColor');color.layer_name=colors.name
 # Color-to-surface is Blender's explicit shadeless path, recognized as KHR_materials_unlit.
 ln.new(color.outputs['Color'],out.inputs['Surface']);mat['appearance']='Flat painted vertex colors; export KHR_materials_unlit required'
o['face_candidate']='H1R3d painted-anime direction, pending user review'
for view,angle in [('front',0),('threequarter',25)]:
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low'/('R3d_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R3d_face_preview.blend'),check_existing=False)
(ROOT/'evidence/material-iteration4.json').write_text(json.dumps({'status':'ANIME_FACE_CANDIDATE_NOT_APPROVED','skin_iris_material':'Explicit shadeless vertex-color material; no actual lamp/camera change versus earlier close-ups.','geometry':'All initial local nose/lip/cheek/chin/eye surface edits retained. No other character mesh changed.','iris':'Blue vertical gradient with elongated pupil and two small retained painted-dot meshes. No original neon iris image used for visible iris.','source_alpha_note':'Original alpha cutouts retained on eyelash/eye cards.','export_requirement':'KHR_materials_unlit for skin and iris; vertex COLOR_0 on corresponding primitives must be verified.'},indent=2),encoding='utf-8')
print('R3D_ANIME_FACE_READY',flush=True)

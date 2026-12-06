"""R3e: fine authored iris atlas replaces failed vertex-interpolated pupils."""
import bpy,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
o=next(o for o in s.objects if o.type=='MESH' and o.get('source_object')=='Head');m=o.data;colors=m.color_attributes['H1R3_FACE_PAINT']
for p in m.polygons:
 if m.materials[p.material_index].name!='H1R3_Painted_Skin':continue
 for li in p.loop_indices:
  x,y,z=np.array(m.vertices[m.loops[li].vertex_index].co)*1000
  shade=1-.035*min(1,max(0,(abs(x)-9)/7))-.025*max(0,min(1,(194-z)/5));col=np.array([.985,.915,.865])*shade
  blush=.14*(math.exp(-((x-10)/4.0)**2-((z-199.4)/2.6)**2)+math.exp(-((x+10)/4.0)**2-((z-199.4)/2.6)**2));col=col*(1-blush)+np.array([.98,.68,.68])*blush
  col*=1-.045*math.exp(-((x-.4)/.72)**2-((z-199.5)/.5)**2);colors.data[li].color=tuple(col)+(1,)
oldmat=m.materials[0];source=next(n.image for n in oldmat.node_tree.nodes if n.type=='TEX_IMAGE')
iris=bpy.data.materials['H1R3_Painted_Blue_Iris'];ns=iris.node_tree.nodes;ln=iris.node_tree.links;ns.clear();out=ns.new('ShaderNodeOutputMaterial');tex=ns.new('ShaderNodeTexImage');tex.image=bpy.data.images['H1R3_Matte_Eye_Atlas'];alpha=ns.new('ShaderNodeTexImage');alpha.image=source;transparent=ns.new('ShaderNodeBsdfTransparent');mix=ns.new('ShaderNodeMixShader');ln.new(alpha.outputs['Alpha'],mix.inputs[0]);ln.new(transparent.outputs[0],mix.inputs[1]);ln.new(tex.outputs['Color'],mix.inputs[2]);ln.new(mix.outputs[0],out.inputs['Surface']);iris['appearance']='Fine original UV iris, color-adjusted baked atlas; explicit unlit; no vertex-interpolated pupil'
target=Vector((0,-.002,.216));cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((0,-.65,0));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=650;s.render.resolution_y=650;s.cycles.samples=16;s.render.filepath=str(ROOT/'preview-low/R3e_face_front.png');bpy.ops.render.render(write_still=True)
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R3e_face_preview.blend'),check_existing=False)
(ROOT/'evidence/material-iteration5.json').write_text(json.dumps({'status':'FACE_CANDIDATE_PENDING_VISUAL_REVIEW','R3d_status':'FAILED: dark flat face, blurry hourglass pupils; not recommended','R3e_changes':['Fine source UV iris atlas restored; tinted atlas is unlit and alpha retained.','Skin raised to pale warm white with subtle painted cheek/edge shades.','Nose/lip/cheek geometry edits retained; body unchanged.'],'old_and_new_camera_lighting':'Same fixed exposure, studio and87mm ortho close-up.'},indent=2),encoding='utf-8')
print('R3E_FRONT_READY',flush=True)

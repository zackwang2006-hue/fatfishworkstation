"""Render and export the chosen appearance candidate; no manufacturing claim."""
import bpy,math,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview-final';PRE.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
scene=bpy.data.scenes['R2_A2'];bpy.context.window.scene=scene
character=[o for o in scene.objects if o.type=='MESH' and 'source_object' in o]
scene['status']='APPEARANCE_CANDIDATE_PENDING_USER_REVIEW_NOT_PRINTABLE_SHELL'
scene['source_commit']='3aceb037df7a8b8126efea89d3a75664d1af868d'
scene['source_credit']='Original character: Shang Shan Wu Xing; maid design: ZipZipPipe; 3D: Nike / tegnike'
scene['license']='CC BY-NC-SA 4.0; retain credit, noncommercial and same license for derivatives'
scene['coordinates']='Blender scene meters; X right, Y rear, Z up. Nominal height250mm.'
def render(s,prefix,view):
 s.render.resolution_x=900;s.render.resolution_y=1200;s.render.resolution_percentage=100;s.cycles.samples=24
 a,e={'front':(0,0),'side':(90,0),'rear':(180,0),'threequarter':(28,6)}[view];a=math.radians(a);e=math.radians(e);target=Vector((0,.015,.130));camera=s.camera;camera.data.ortho_scale=.300
 camera.location=target+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8;camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler();bpy.context.window.scene=s;s.view_layers[0].update();s.render.filepath=str(PRE/(prefix+'_'+view+'.png'));bpy.ops.render.render(write_still=True,scene=s.name);print('FINAL_PREVIEW_READY '+s.render.filepath,flush=True)
for view in ['front','threequarter','side','rear']:render(scene,'H1R2_A2',view)
# Re-render frozen H1 in the identical studio/camera for a physical-scale comparison.
with bpy.data.libraries.load(str(ROOT/'output/H1R2_low_preview_candidates.blend'),link=False) as (available,chosen):chosen.scenes=['R2_COMPARISON_OLD_H1']
render(chosen.scenes[0],'OLD_H1','front')
# Final editable file contains only the chosen scene and its real source-derived meshes.
bpy.context.window.scene=scene
keep=set(scene.objects)
for obj in list(bpy.data.objects):
 if obj not in keep:bpy.data.objects.remove(obj,do_unlink=True)
for other in list(bpy.data.scenes):
 if other!=scene:bpy.data.scenes.remove(other)
for txt in bpy.data.texts:txt.use_module=False
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.object.select_all(action='DESELECT')
for obj in character:obj.select_set(True)
bpy.context.view_layer.objects.active=character[0]
bpy.ops.file.pack_all()
scene.camera.location=Vector((.38,-.7,.214));scene.camera.rotation_euler=(Vector((0,.015,.130))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
blend=ROOT/'output/Jingjing_H1R2_A2_appearance_candidate.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)
glb=ROOT/'output/Jingjing_H1R2_A2_appearance_candidate.glb'
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_apply=False,export_yup=True,export_animations=False)
report={'status':scene['status'],'blender_version':bpy.app.version_string,'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'source_unchanged_sha256':hashlib.sha256((ROOT.parent/'source/tegnike-DeepSeek-chan.blend').read_bytes()).hexdigest(),'old_H1_unchanged_sha256':hashlib.sha256((ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend').read_bytes()).hexdigest(),'selected_meshes':len(character),'vertices':sum(len(o.data.vertices) for o in character),'packed_images':[{'name':i.name,'size':list(i.size),'packed':bool(i.packed_file)} for i in bpy.data.images if i.type=='IMAGE' and i.size[0]>1],'outputs':[{ 'file':str(p.relative_to(ROOT)), 'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [blend,glb]],'render':{'resolution':[900,1200],'samples':24,'orthographic_height_mm':300,'target_mm':[0,15,130]},'notes':['No internal hardware overlay in appearance renders.','All character meshes are source-derived; no primitive substitution.','No solid shell, wall thickness, clearances, acoustics, thermal or manufacture release.']}
(ROOT/'evidence/final-render-export.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FINAL_APPEARANCE_EXPORT_COMPLETE',flush=True)

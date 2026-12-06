"""Correct the stand-only framing and saved view; no geometry edits."""
from pathlib import Path
import bpy,math
from mathutils import Vector
R=Path(__file__).resolve().parent;s=bpy.context.scene;c=s.camera
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
people=[o for o in s.objects if 'source_object' in o]
for o in people:o.hide_render=True
t=Vector((0,.025,.045));a=math.radians(30);e=math.radians(15);c.location=t+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8;c.rotation_euler=(t-c.location).to_track_quat('-Z','Y').to_euler();c.data.ortho_scale=.25
s.render.filepath=str(R/'preview/S2_support_only.png');bpy.ops.render.render(write_still=True)
for o in people:o.hide_render=False
t=Vector((0,.012,.12));a=math.radians(28);e=math.radians(7);c.location=t+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*.8;c.rotation_euler=(t-c.location).to_track_quat('-Z','Y').to_euler();c.data.ortho_scale=.315
bpy.ops.wm.save_as_mainfile(filepath=str(R/'output/S2_character_support_concept.blend'),check_existing=False)
print('FRAMING_ONLY_CORRECTED',flush=True)

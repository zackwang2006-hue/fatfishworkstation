"""Fresh-source A iteration 2: only lower six front strands, body unchanged."""
import sys,json,copy,math,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
import derive_candidates as d
import bpy
from mathutils import Vector,Quaternion
d.PRE=ROOT/'preview-A2';d.PRE.mkdir(exist_ok=True)
BASE_TRANSFORM=d.transform
FRONT={'Spring_04_hair_00008','Spring_03_hair_00007','Spring_46_hair_00063','Spring_52_hair_00069','Spring_49_hair_00066','Spring_50_hair_00067'}
def revised_transform(co,name,c):
 p=BASE_TRANSFORM(co,name,c)
 if name in FRONT:
  old_z=p.z
  if old_z<.175:
   p.z=.175+(old_z-.175)*.55
   p.x+=(1 if p.x>0 else -1)*.010*(1-d.smooth(.140,.175,old_z))
 return p
d.transform=revised_transform
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
for side,angle in [('L',64),('R',-64)]:
 b=d.RIG.pose.bones['upper_arm.'+side];q=b.bone.matrix_local.to_quaternion();b.rotation_mode='QUATERNION';b.rotation_quaternion=q.inverted()@Quaternion(Vector((0,1,0)),math.radians(angle))@q
d.SOURCE.view_layers[0].update();c=copy.deepcopy(d.CONFIGS[0]);c['id']='A2';c['front_hair_revision']={'objects':sorted(FRONT),'operation':'For already mapped z<175mm, z=175+0.55*(z-175); x shift outward up to10mm with smooth transition 140..175mm; y unchanged','body_skirt_head_unchanged_from_A':True}
s,objects,cam=d.build_candidate(c)
for view in ['front','threequarter','side']:d.render(s,cam,'A2',view)
for t in bpy.data.texts:t.use_module=False
bpy.context.window.scene=s
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'output/H1R2_A2_preview.blend'),check_existing=False)
(ROOT/'evidence/candidate_A2.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
print('A2_FRONT_HAIR_REFINEMENT_COMPLETE',flush=True)

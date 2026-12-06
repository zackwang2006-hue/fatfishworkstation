"""Presentation-only spaced layout of the same thirteen saved print solids."""
import bpy,json,hashlib,math,shutil
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
R=Path(__file__).resolve().parent;P=R/'preview';E=R/'evidence';s=bpy.context.scene
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
index=json.loads((R/'current-print-parts.json').read_text())
for o in s.objects:
 if o.type=='MESH':o.hide_render=not o.get('physical_print_part',False)
layout=[('P11',0,0),('P10',1,0),('P12',2,0),('P13',3,0),('P02',0,1),('P03',1,1),('P06',2,1),('P07',3,1),('P01',0,2),('P04',1,2),('P05',2,2),('P08',1,3),('P09',2,3)]
labels=[];placements=[]
for pid,col,row in layout:
 o=next(o for o in s.objects if o.get('part_id')==pid);source=next(p for p in index['print_parts']if p['id']==pid);assert o['source_stl_sha256']==source['sha256']
 center=sum((Vector(v)for v in o.bound_box),Vector())/8
 rotation=Matrix.Rotation(math.pi,4,'Z')if pid in['P03','P04','P13']else Matrix.Identity(4)
 cell=Vector((-.225+.15*col,0,.44-.14*row));o.matrix_world=Matrix.Translation(cell)@rotation@Matrix.Translation(-center)
 placements.append({'id':pid,'source_sha256':source['sha256'],'presentation_matrix':[[float(v)for v in r]for r in o.matrix_world],'assembly_model_modified':False})
 labels.append({'id':pid,'name':o.name,'label_world':list(cell+Vector((-.052,0,.061)))})
cam=s.camera;cam.data.type='ORTHO';cam.data.ortho_scale=.65;target=Vector((0,0,.24));cam.location=target+Vector((0,-1,0));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
s.render.resolution_x=1400;s.render.resolution_y=1400;s.render.resolution_percentage=100;s.cycles.samples=24;s.render.threads_mode='FIXED';s.render.threads=4
old=P/'H6_exploded.png';hist=R/'construction/exploded-layout-history';hist.mkdir(parents=True,exist_ok=True)
if old.exists():shutil.copy2(old,hist/(sha(old)+'.png'))
s.render.filepath=str(old);bpy.ops.render.render(write_still=True)
for a in labels:
 uv=world_to_camera_view(s,cam,Vector(a.pop('label_world')));a['pixel']=[float(uv.x*1400),float((1-uv.y)*1400)]
(E/'exploded-parts-labels.json').write_text(json.dumps(labels,indent=2))
(E/'exploded-layout-source-binding.json').write_text(json.dumps({'role':'Spaced disassembly diagram, not an assembly-path simulation. Same saved physical print meshes; only display transforms change. This script does not save or modify the assembled blend/GLB.','index_sha256':sha(R/'current-print-parts.json'),'blend_sha256':sha(Path(bpy.data.filepath)),'placements':placements},indent=2))

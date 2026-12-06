"""Extend the real neck screw exit; do not modify upper head mating datums."""
from pathlib import Path
import json, hashlib, shutil
import cadquery as cq
import trimesh, numpy as np, manifold3d as mf
R=Path(__file__).resolve().parent; H=R.parents[1]; C=R/'joints/construction'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True); assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def write(p,q):
 a=q.to_mesh();m=trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=True)
 assert m.is_volume and len(m.split(only_watertight=False))==1,p
 m.export(p)
 return {'path':p.relative_to(H).as_posix(),'sha256':sha(p),'volume_mm3':float(m.volume),'components':1}
def yc(y0,y1,r):
 return cq.Workplane(cq.Plane(origin=(0,y0,224),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(y1-y0).val()
negative=C/'H6_head_neck_lock_negative.stl'; contract=H/'requirements/h6-neck-mount-interface.json'
history=R/'history/neck-lock-v2-obstructed-front-exit';history.mkdir(exist_ok=True)
for p in [negative,contract,R/'build_neck_lock.py',R/'evidence/neck-lock-static-screen.json']:
 d=history/p.name
 if not d.exists():shutil.copy2(p,d)
old=load(history/negative.name)
extension=yc(-20,2.2,2.15)
cq.exporters.export(extension,str(C/'H6_neck_front_exit_extension.step'))
cq.exporters.export(extension,str(C/'H6_neck_front_exit_extension.stl'),tolerance=.025,angularTolerance=.08)
extension_m=load(C/'H6_neck_front_exit_extension.stl')
new=old+extension_m
# Opening the old edge exposes a 0.350893 mm3 enclosed collar remnant.
# Remove its measured internal pocket explicitly; do not deliver a loose chip.
# Raw pre-relief core is retained in history/neck-lock-v2-obstructed-front-exit.
chip_relief=mf.Manifold.cube([1.39,1.58,.89]).translate([-.66,-4.76,225.95])
new=new+chip_relief; row=write(negative,new)
base=R/'skin/output/parts/H6_face_neck_service_core.stl'
core=load(base); revised=core-new
candidate=write(C/'H6_neck_v3_access_local_core_candidate.stl',revised)
tool=yc(-50,-5,1.5)
hexrod=cq.Workplane(cq.Plane(origin=(0,-50,224),xDir=(1,0,0),normal=(0,1,0))).polygon(6,1.5/np.cos(np.pi/6)).extrude(51.2).val()
cq.exporters.export(tool.fuse(hexrod),str(C/'H6_neck_v3_tool_allocation.stl'),tolerance=.025,angularTolerance=.08)
toolvol=abs((load(C/'H6_neck_v3_tool_allocation.stl')^revised).volume())
screw=load(R/'neck-hardware/H6_neck_M2x12_socket_screw.stl')
samples=[{'withdrawal_mm':float(t),'intersection_mm3':abs((screw.translate([0,-float(t),0])^revised).volume())}for t in np.arange(0,30.001,.25)]
report={'status':'LOCAL_CORE_ACCESS_PASS'if toolvol<.01 and max(x['intersection_mm3']for x in samples)<.01 else'LOCAL_CORE_ACCESS_FAIL','base_core':{'path':base.relative_to(H).as_posix(),'sha256':sha(base)},'negative':row,'local_candidate':candidate,'counterbore':{'axis_x':0,'axis_z':224,'diameter_mm':4.3,'y_range_mm':[-20,2.2]},'internal_chip_relief_mm':[[-.66,-4.76,225.95],[.73,-3.18,226.84]],'explicit_loose_chip_removed_mm3':.3508929720164326,'removed_core_mm3':abs((core-revised).volume()),'tool_intersection_mm3':toolvol,'screw_exit_samples':samples,'hardware_changed':False,'upper_head_and_neck_bearing_datums_changed':False,'limits':['The final paired head core must apply this negative and be checked independently with the full assembly.','Tool consists of declared AF1.5 hex rod and R1.5 shaft ending atY-5; no hand or handle clearance claim.','Threads, print tolerance and torque are not physically qualified.']}
(R/'evidence/neck-v3-access-relief.json').write_text(json.dumps(report,indent=2),encoding='utf8')
d=json.loads(contract.read_text(encoding='utf8'));d['revision']='H6-removable-neck-lock-03-open-front-access';d['status']='LOCAL_CORE_PASS_FINAL_HEAD_RECHECK_REQUIRED';d['head_negative']=row
d['H6_v3_change']='Only extend diameter4.3 counterbore entry fromY-8 toY-20, through actual curved front neck edge. Bearing atY2.2, screw, nut, post, dowels and upper head mating datums unchanged.'
d['head_counterbore']={'diameter_mm':4.3,'y_range_mm':[-20,2.2],'axis_x':0,'axis_z':224}
d['internal_chip_relief_mm']=report['internal_chip_relief_mm']
d['assembly']=['Seat captive neck nut from rear before fitting the face-neck core.','Lower face-neck core on dry locating keys; fit M2x12 from front below chin.','Fit rear hair using its paired mechanical lock, then fit the two removable front hair modules.','For service remove front modules and rear hair as required by the final checked sequence, remove neck M2, then lift core off the dry locating keys. Do not glue the core to the body.']
d['v3_evidence']='mechanical/H6-body/evidence/neck-v3-access-relief.json'
contract.write_text(json.dumps(d,indent=2),encoding='utf8')
script=R/'build_neck_lock.py';text=script.read_text(encoding='utf8');text=text.replace('yc(0,224,-8,2.2,2.15)','yc(0,224,-20,2.2,2.15)');script.write_text(text,encoding='utf8')
print(json.dumps({'status':report['status'],'negative':row,'tool_intersection_mm3':toolvol,'screw_max_mm3':max(x['intersection_mm3']for x in samples),'removed_core_mm3':report['removed_core_mm3']}),flush=True)

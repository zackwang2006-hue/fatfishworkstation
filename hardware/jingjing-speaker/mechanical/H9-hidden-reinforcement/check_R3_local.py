from pathlib import Path
import json,hashlib
import numpy as np
import cadquery as cq
from scipy.spatial import ConvexHull
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
V=PROJ/'verification/h9/mechanical'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p)}
def box(size,pos):return cq.Workplane('XY').box(*size).translate(pos).val()
oldp=PROJ/'mechanical/H6-body/internals/H6_01_carrier_with_leg_keys.step'
newp=ROOT/'output/H9_E01_slot_terminal_relief_R3_candidate.step'
old=cq.importers.importStep(str(oldp)).val();new=cq.importers.importStep(str(newp)).val()
removed=old.cut(new);added=new.cut(old)
assert added.Volume()<1e-8
engpath=PROJ/'mechanical/H8-engineering-assembly/current-assembly-manifest.json';eng=read(engpath)
rows=[];sources=[rec(oldp),rec(newp),rec(engpath)]
for x in [-8,8]:
 p=next(p for p in eng['parts'] if p['name']==f'H5_16_torso_M2nut_{x}')
 path=PROJ/p['current_source']['path_from_project_root'];assert sha(path)==p['current_source']['sha256'];sources.append(rec(path))
 nut=cq.importers.importStep(str(path)).val();verts=np.array([[v.X,v.Y,v.Z] for v in nut.Vertices()])
 cloud=np.vstack([verts[:,:2],verts[:,:2]+[0,12]])
 h=cloud[ConvexHull(cloud).vertices]
 sweep=cq.Workplane('XY').polyline(h.tolist()).close().extrude(float(verts[:,2].max()-verts[:,2].min())).translate((0,0,float(verts[:,2].min()))).val()
 sp=ROOT/'construction'/f'R3_actual_nut_{x}_continuous_entry.step';cq.exporters.export(sweep,str(sp))
 val=new.intersect(sweep).Volume();assert val<1e-8
 local=box((8,8,2),(x,-6,163));ol=old.intersect(local);nl=new.intersect(local)
 angles=[]
 for angle in [0,5,10,15,30]:
  n=nut.rotate((x,-6,0),(x,-6,1),angle)
  a=ol.intersect(n).Volume();b=nl.intersect(n).Volume()
  assert abs(a-b)<1e-7
  angles.append({'angle_deg':angle,'source_collision_mm3':a,'candidate_collision_mm3':b})
 nut_r=float(np.max(np.linalg.norm(verts[:,:2]-[x,-6],axis=1)))
 protected_all_angles=cq.Workplane('XY').center(x,-6).circle(nut_r).extrude(2).translate((0,0,162)).val()
 assert removed.intersect(protected_all_angles).Volume()<1e-8
 rows.append({'post_X_mm':x,'actual_nut_source':rec(path),'continuous_entry_sweep':rec(sp),'entry_axis':[0,1,0],'entry_distance_mm':12,'conservative_outer_convex_sweep_intersection_mm3':val,'all_angle_nut_outer_radius_mm':nut_r,'removed_in_all_angle_nut_envelope_mm3':removed.intersect(protected_all_angles).Volume(),'anti_rotation_samples':angles})
planpath=PROJ/'mechanical/H8-print-prep/part-inspection-plan.json';plan=read(planpath);arts=[]
for p in plan['parts']:
 if not p['id'].startswith('P'):continue
 path=PROJ/p['source']['path_from_project_root'];assert sha(path)==p['source']['sha256'];arts.append({'id':p['id'],**rec(path)})
assert len(arts)==13
r={'status':'LOCAL_NOMINAL_GEOMETRY_PASS_NOT_MANUFACTURING_OR_STRENGTH_RELEASE','candidate':rec(newp),'candidate_STL':rec(newp.with_suffix('.stl')),'sources':sources,'material_monotonicity':{'added_mm3':added.Volume(),'removed_mm3':removed.Volume(),'meaning':'Exact BRep candidate is a subset of inherited E01. It cannot introduce a new material intersection against fixed or moving obstacles; this is not proof of retained strength.'},'actual_nut_entry_and_rotation':rows,'visible_13_sources_unchanged':arts,'formal_visible_geometry_changed':False,'source_P04_voice_thermal_tail_unchanged':True,'protected_interfaces':['Z164..166 bearing roof','M2 axis / Ø2.4 bore','actual nut full-rotation circumscribed envelope','rear half nut pocket','speaker cup and all leg keys'],'limits':['No claim that the0.819mm section width is a global minimum, supplier-approved wall or load result.','No actual SLA print, torque, creep, repeated insertion or thermal/voice experiment has occurred.','No new R1/R2 rib is retained. All old failed candidates stay explicitly rejected.']}
for p in arts+sources:assert sha(PROJ/p['path_from_project_root'])==p['sha256']
(V/'R3-local-geometry-review.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps({'status':r['status'],'removed':removed.Volume(),'nut_checks':rows},indent=2))

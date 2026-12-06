from pathlib import Path
import trimesh,manifold3d as mf,cadquery as cq,numpy as np,json,hashlib,math
R=Path(__file__).resolve().parent;B=R.parent;H=R.parents[2];V=R/'trial-04';C=R/'construction/final-tools';C.mkdir(parents=True,exist_ok=True);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ld(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume and m.is_watertight,p
 return mf.Manifold(mf.Mesh(np.array(m.vertices,np.float32),np.array(m.faces,np.uint32))),m
sources=[];objs={}
def add(n,p):
 q,m=ld(p);objs[n]=(q,m.bounds);sources.append({'name':n,'path':p.relative_to(H).as_posix(),'sha256':sha(p)});return q
core=add('core',R/'output/H6_face_core_with_rear_hair_lock.stl');hair=add('rear_hair',R/'output/H6_rear_hair_keyed_M2.stl');nut=add('hair_nut',B/'hair-hardware/H6_hair_M2_nut.stl');screw=add('hair_screw',B/'hair-hardware/H6_hair_M2x10_screw.stl')
for n in ['H6_bang_leftlock_pair_ready','H6_right_frontlock_pair_ready','H6_bang_magnet','H6_head_bang_magnet','H6_rightlock_magnet','H6_head_rightlock_magnet']:
 p=B/'skin/output/parts'/(n+'.stl')
 if p.exists():add(n,p)
for p in(B/'arm-joints/output').glob('*.stl'):add(p.stem,p)
p=B/'joints/output/H6_skirt_hand_service_clearance.stl'
if p.exists():add(p.stem,p)
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('neck-hardware-report.json','neck-hardware'),('arm-hardware-report.json','arm-hardware'),('torso-hardware-report.json','torso-hardware')]:
 p=B/report;sources.append({'report':p.relative_to(H).as_posix(),'sha256':sha(p)})
 for row in json.loads(p.read_text())['parts']:
  q=B/folder/(row['name']+'.stl')
  if not q.exists()or row.get('role')=='integrated_shell_construction_feature':continue
  m=trimesh.load_mesh(q)
  if m.bounds[1,2]<142:continue
  add(row['name'],q)
static=[]
for n in ['core','rear_hair','hair_nut','hair_screw']:
 a,ab=objs[n]
 for nn,(b,bb)in objs.items():
  if n==nn or (n in ['hair_nut','hair_screw']and nn in ['core','rear_hair']):continue
  if np.any(ab[0]>bb[1])or np.any(bb[0]>ab[1]):continue
  v=abs((a^b).volume())
  if v>.001:static.append({'a':n,'b':nn,'volume_mm3':v})
# Straight AF1.5 bit via explicitly modeled rear counterbore.
toolshape=cq.Workplane(cq.Plane(origin=(0,36.8,252),xDir=(1,0,0),normal=(0,1,0))).polygon(6,1.5/math.cos(math.pi/6)).extrude(53.2).val();cq.exporters.export(toolshape,str(C/'hair_AF1p5_straight_tool.step'));cq.exporters.export(toolshape,str(C/'hair_AF1p5_straight_tool.stl'),tolerance=.02,angularTolerance=.08);tool,tt=ld(C/'hair_AF1p5_straight_tool.stl')
paths=[]
for kind,q,bb,ds in [('hair_withdraw',hair,objs['rear_hair'][1],np.r_[np.arange(0,12.01,.25),np.arange(12.5,45.01,.5)]),('screw_withdraw',screw,objs['hair_screw'][1],np.arange(0,50.01,.5)),('tool_insert',tool,tt.bounds,np.arange(0,50.01,.5)),('nut_side_load',nut,objs['hair_nut'][1],np.arange(0,20.01,.25))]:
 maxv=0.;hits=[]
 for d in ds:
  vec=[-float(d),0,0]if kind=='nut_side_load'else[0,float(d),0];aa=q.translate(vec);ab=bb+vec
  for n,(o,ob)in objs.items():
   if kind=='hair_withdraw'and n in ['rear_hair','hair_screw','H6_bang_leftlock_pair_ready','H6_right_frontlock_pair_ready','H6_bang_magnet','H6_rightlock_magnet']:continue
   if kind=='screw_withdraw'and n=='hair_screw':continue
   if kind=='nut_side_load'and n not in ['core']:continue
   if np.any(ab[0]>ob[1])or np.any(ob[0]>ab[1]):continue
   v=abs((aa^o).volume());maxv=max(maxv,v)
   if v>.001:hits.append({'offset_mm':float(d),'object':n,'intersection_mm3':v})
 paths.append({'kind':kind,'steps':len(ds),'range_mm':[float(ds.min()),float(ds.max())],'max_intersection_mm3':maxv,'hits_over0p001':hits})
rep={'sources':sources,'object_count':len(objs),'static_hits_over0p001':static,'paths':paths,'tool_file':{'path':(C/'hair_AF1p5_straight_tool.stl').relative_to(H).as_posix(),'sha256':sha(C/'hair_AF1p5_straight_tool.stl')},'limits':['Sampled nominal paths, no physical tolerance/hand grip/torque check.','Remove both front cosmetic modules and their bonded magnets before rear hair withdrawal; core-side magnets remain. This is a required sequence, not optional. Original assembled-head/body service order separately validated.']};(R/'evidence/final-assembly-screen.json').write_text(json.dumps(rep,indent=2));print(json.dumps({'object_count':len(objs),'static':static,'paths':[{'kind':p['kind'],'max':p['max_intersection_mm3'],'fail_count':len(p['hits_over0p001']),'first':p['hits_over0p001'][:2]}for p in paths]},indent=2))

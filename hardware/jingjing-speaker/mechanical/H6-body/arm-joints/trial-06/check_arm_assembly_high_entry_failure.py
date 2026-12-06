from pathlib import Path
import cadquery as cq,trimesh,manifold3d as mf,numpy as np,json,hashlib,math
R=Path(__file__).resolve().parent; B=R.parent; H=R.parents[2];V=R/'trial-06';C=V/'construction';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ld(p):
 t=trimesh.load_mesh(p,process=True);return mf.Manifold(mf.Mesh(np.array(t.vertices,np.float32),np.array(t.faces,np.uint32)))
def feat(n,s):
 cq.exporters.export(s,str(C/(n+'.step')));cq.exporters.export(s,str(C/(n+'.stl')),tolerance=.015,angularTolerance=.08);return ld(C/(n+'.stl'))
def hx(x0,x1,y,z,af,sign):return cq.Workplane(cq.Plane(origin=(sign*x0,y,z),xDir=(0,1,0),normal=(sign,0,0))).polygon(6,af/math.cos(math.pi/6)).extrude(x1-x0).val()
def hy(x,y0,y1,z,af):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(y1-y0).val()
frontp=V/'output/H6_front_torso_with_arm_seats_trial06.stl';rearp=V/'output/H6_rear_torso_central_service_trial06.stl'
front=ld(frontp);rear=ld(rearp);arms={s:ld(V/f'output/H6_{s}_arm_two_key_M2_candidate.stl')for s in ['Left','Right']};obs={'front':front,**arms}
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('neck-hardware-report.json','neck-hardware')]:
 j=json.loads((B/report).read_text())
 for row in j['parts']:
  p=B/folder/(row['name']+'.stl')
  if not p.exists():continue
  t=trimesh.load_mesh(p,process=True)
  if t.bounds[1,2]<185 or t.bounds[0,2]>200:continue
  if row.get('role')=='integrated_shell_construction_feature':continue
  obs[row['name']]=ld(p)
rearrows=[];armrows=[];toolrows=[]
for s,a in arms.items():
 sign=-1 if s=='Left'else 1
 for y in np.arange(0,30.01,.5):
  q=rear.translate([0,float(y),0]);v=abs((q^a).volume());rearrows.append({'side':s,'rear_translation_Y':float(y),'intersection_mm3':v})
 for x in np.arange(0,16.01,.1):
  q=a.translate([sign*float(x),0,0]);v=abs((q^front).volume());armrows.append({'side':s,'outward_X_mm':float(x),'intersection_mm3':v})
 tool=feat(s+'_AF1p5_L_key',hx(0,15.4,-10.5,193.5,1.5,sign).fuse(hy(0,-10.5,30,193.5,1.5)))
 # Insert L tool 6mm above final Z, with work tip retracted3mm in X; move forward, lower6mm, engage sideways3mm.
 poses=[[-sign*3,float(y),6]for y in np.arange(40,-.01,-.5)]+[[-sign*3,0,float(z)]for z in np.arange(6,-.001,-.1)]+[[-sign*float(x),0,0]for x in np.arange(3,-.001,-.1)]
 for i,d in enumerate(poses):
  q=tool.translate(d)
  for n,o in obs.items():
   v=abs((q^o).volume())
   if v>.001:toolrows.append({'side':s,'step':i,'translation':d,'obstacle':n,'intersection_mm3':v})
rep={'source_files':[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in [frontp,rearp,*[V/f'output/H6_{s}_arm_two_key_M2_candidate.stl'for s in arms]]],'arm_steps':armrows,'rear_steps':rearrows,'tool_collisions_over0p001_mm3':toolrows,'tool_obstacle_count':len(obs),'limits':['Discrete geometric check, not physical force/tolerance/hand ergonomics qualification.','Head and rear torso removed for arm lock access; head removal itself remains separate global check.','L key is nominal AF1.5 with sharp bend; exact purchased bend radius/short-leg length must be confirmed.']}
(V/'assembly-path-screen.json').write_text(json.dumps(rep,indent=2));print(json.dumps({'arm_max':max(r['intersection_mm3']for r in armrows),'rear_max':max(r['intersection_mm3']for r in rearrows),'tool_hits':toolrows},indent=2))

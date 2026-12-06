"""Author-side bounded shoulder exit channels; original mechanical base protected locally."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];C=D/'joints/construction';sources=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
 m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1
 s=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert s.status()==mf.Error.NoError
 return m,s
def export(s,p):
 z=s.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False);m.export(p,file_type='stl_ascii');return trimesh.load_mesh(p,process=True)
fm,front=load(D/'joints/output/H6_front_dressed_roundtrip.stl');assert sha(D/'joints/output/H6_front_dressed_roundtrip.stl')=='376f4de02859c3b006b624657c0db80a8e32278050da37ca0bc8c952b1769a5f'
_,base=load(D/'arm-joints/output/H6_front_torso_arm_mount.stl')
diagnosis=B/'verification/h6/reassigned-arm-motion-localization.json';sources.append({'path':diagnosis.relative_to(B).as_posix(),'sha256':sha(diagnosis)})
checks=[];out=front
for side,sgn in [('Left',-1),('Right',1)]:
 features=[('constant_tab',[20,-12.9,187.3],[40,-8.1,199.7]),('sleeve_edge',[25.25,-2.0,190.2],[40,.05,193.5])]
 if sgn<0:features += [('left_outer_shoulder',[28.65,8.6,203.75],[40,9.4,204.5])]
 else:features += [('right_back_shoulder',[25.3,15.65,204.4],[40,16.4,205.0]),('right_outer_shoulder',[29.65,7.7,205.0],[40,10.5,205.4])]
 for label,lo,hi in features:
  lo=np.array(lo,float);hi=np.array(hi,float)
  if sgn<0:lo[0],hi[0]=-hi[0],-lo[0]
  box=mf.Manifold.cube((hi-lo).tolist()).translate(lo.tolist())
  # Only directly clear bounded negatives are accepted; do not create coplanar base/art interfaces.
  cutter=box
  if label=='right_back_shoulder':
   _,arm=load(D/'skin/output/parts/H6_Right_arm_with_shoulder_fragment.stl')
   clip=mf.Manifold.cube([.8,.75,.6]).translate([25.3,15.65,204.4])
   tiny=[arm.translate([float(t),0,0])^clip for t in np.linspace(0,4,41)]
   cutter=mf.Manifold.batch_boolean(tiny,mf.OpType.Add)
  assert abs((base^cutter).volume())<1e-7,(side,label,"Direct cutter violates original base")
  removal=abs((out^cutter).volume());protection=abs((base^cutter).volume());out=out-cutter
  checks.append({'side':side,'feature':label,'bbox_mm':[lo.tolist(),hi.tolist()],'removed_mm3':removal,'cutter_hits_base_mm3':protection})
  print(checks[-1],flush=True)
p=C/'H6_front_arm_exit_direct_trial.stl';m=export(out,p);parts=m.split(only_watertight=False)
r={'status':'AUTHOR_LOCAL_CHANNEL_CANDIDATE_NOT_INDEPENDENT_SERVICE_APPROVAL','sources':sources,'operations':checks,'output':{'path':p.relative_to(B).as_posix(),'sha256':sha(p),'faces':len(m.faces),'volume_mm3':float(m.volume),'closed':bool(m.is_volume),'components':len(parts),'component_data':[{'volume_mm3':float(q.volume),'faces':len(q.faces),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist()}for q in parts]},'base_missing_before_mm3':abs((base-front).volume()),'base_missing_after_mm3':abs((base-out).volume()),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'limits':['Constant-section tongue exit is conservatively represented by a finite rectangular channel; sleeve/shoulder channels derive from actual collision bounds.','Each direct cutter independently has zero intersection with the original mechanical base; no coplanar base difference or union is performed.','Independent actual-STL/interface/path checks and whole-body static checks remain required.','Clearance is geometric only, not resin shrinkage/tolerance/strength acceptance.']}
(D/'evidence/front-arm-exit-direct-author-trial.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in r['output'].items()if k!='component_data'}),flush=True)

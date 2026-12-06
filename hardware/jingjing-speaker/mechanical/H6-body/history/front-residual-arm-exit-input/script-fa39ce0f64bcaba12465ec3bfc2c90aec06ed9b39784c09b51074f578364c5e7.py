"""Author local negative cutters derived from every independently detected failing pose.
No whole-arm swept union and no whole-base coplanar reconstruction.
"""
from pathlib import Path
import json,hashlib,datetime,shutil
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];C=D/'joints/construction';sources=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source(p):sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
def load(p):
 source(p);m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
rp=B/'verification/h6/reassigned-arm-interface-independent.json';h=D/'history/front-residual-arm-exit-input';h.mkdir(exist_ok=True)
snapshot=h/('interface-'+sha(rp)+'.json')
if not snapshot.exists():shutil.copyfile(rp,snapshot)
source(snapshot);doc=json.loads(snapshot.read_text('utf8'))
fp=D/'joints/output/H6_front_dressed_arm_service.stl';assert sha(fp)=='29ef3db9fbc856f0652d2f58fabf227f6c73906f2130d4dda43263504f5d6b03'
front=load(fp);base=load(D/'arm-joints/output/H6_front_torso_arm_mount.stl');cutters=[];rows=[]
for row in doc['arms']:
 side=row['side'];sgn=-1 if side=='Left'else 1;arm=load(B/row['new']['path'])
 for failure in row['against_fixed_front_withdrawal']['hits_over0p001']:
  t=failure['offset_mm'];moving=arm.translate([sgn*t,0,0]);hit=moving^front
  for island in hit.decompose():
   if abs(island.volume())<1e-7:continue
   bb=np.array(island.bounding_box()).reshape(2,3);lo=bb[0]-.05;hi=bb[1]+.05
   box=mf.Manifold.cube((hi-lo).tolist()).translate(lo.tolist());intrude=abs((box^base).volume())
   cutter=box if intrude<1e-7 else moving^box
   protected=abs((cutter^base).volume());assert protected<1e-6,(side,t,protected)
   cutters.append(cutter);rows.append({'side':side,'offset_mm':t,'actual_intersection_mm3':abs(island.volume()),'bounded_negative_mm':[lo.tolist(),hi.tolist()],'mode':'bounded_box'if intrude<1e-7 else'actual_moved_arm_clipped_to_bounded_box','cutter_base_intersection_mm3':protected})
 print(side,'cutters accumulated',len(cutters),flush=True)
negative=mf.Manifold.batch_boolean(cutters,mf.OpType.Add);removed=abs((negative^front).volume());out=front-negative
z=out.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False)
p=C/'H6_front_residual_arm_exit_trial.stl';m.export(p,file_type='stl_ascii');rd=trimesh.load_mesh(p,process=True);parts=rd.split(only_watertight=False)
r={'status':'AUTHOR_ALL_REPORTED_FAILING_POSES_LOCAL_CLEARANCE_TRIAL','sources':sources,'local_cutters':rows,'removed_mm3':removed,'base_missing_before_mm3':abs((base-front).volume()),'base_missing_after_mm3':abs((base-out).volume()),'output':{'path':p.relative_to(B).as_posix(),'sha256':sha(p),'volume_mm3':float(rd.volume),'faces':len(rd.faces),'closed':bool(rd.is_volume),'components':len(parts),'component_data':[{'faces':len(q.faces),'volume_mm3':float(q.volume),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist()}for q in parts]},'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in sources),'limits':['Negative geometry derives from all23 independently failing sampled poses, not an assumed full-arm sweep.','All negative regions independently checked against the original mechanical base.','Independent full0..16mm withdrawal and functional interface checks still required.'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(D/'evidence/front-residual-arm-exit-author-trial.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps({'output':{k:v for k,v in r['output'].items()if k!='component_data'},'removed':removed,'cutter_count':len(cutters),'base_before':r['base_missing_before_mm3'],'base_after':r['base_missing_after_mm3']}),flush=True)

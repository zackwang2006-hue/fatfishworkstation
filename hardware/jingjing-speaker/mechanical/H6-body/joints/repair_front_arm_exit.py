"""Author-side local service clearance trial; independent review follows separately."""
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
_,base=load(D/'arm-joints/output/H6_front_torso_arm_mount.stl');steps=np.linspace(0,16,161);checks=[];cutters=[]
for side,sgn in [('Left',-1),('Right',1)]:
 _,arm=load(D/'skin/output/parts'/f'H6_{side}_arm_with_shoulder_fragment.stl')
 # Complete collision-localized upper-arm zone, including all reported shoulder/tab hits.
 lo=np.array([-35 if sgn<0 else 15,-16,185]);hi=np.array([-15 if sgn<0 else 35,19,220]);box=mf.Manifold.cube((hi-lo).tolist()).translate(lo.tolist());local=arm^box
 print(side,'local triangles',local.num_tri(),flush=True)
 sweep=mf.Manifold.batch_boolean([local.translate([sgn*float(t),0,0])for t in steps],mf.OpType.Add)
 print(side,'sweep built',sweep.num_tri(),flush=True)
 lost=abs((sweep^base).volume());hit=abs((sweep^front).volume());sp=C/f'H6_{side}_arm_exit_sampled_cutter.stl';export(sweep,sp)
 checks.append({'side':side,'sampled_translation_mm':[0,16],'step_mm':.1,'crop_bbox_mm':[lo.tolist(),hi.tolist()],'cutter_triangles':sweep.num_tri(),'cutter_hits_original_mechanical_base_mm3':lost,'removed_from_current_front_mm3':hit,'path':sp.relative_to(B).as_posix(),'sha256':sha(sp)})
 assert lost<.01,('Cutter enters original mechanical base; stop before changing candidate',checks[-1])
 cutters.append(sweep)
 print(checks[-1],flush=True)
out=front
for c in cutters:out=out-c
p=C/'H6_front_arm_exit_clearance_trial.stl';m=export(out,p);parts=m.split(only_watertight=False)
r={'status':'AUTHOR_SAMPLED_ARM_EXIT_CANDIDATE_NOT_INDEPENDENT_SERVICE_APPROVAL','sources':sources,'operations':checks,'output':{'path':p.relative_to(B).as_posix(),'sha256':sha(p),'faces':len(m.faces),'volume_mm3':float(m.volume),'closed':bool(m.is_volume),'components':len(parts),'component_data':[{'volume_mm3':float(q.volume),'faces':len(q.faces),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist()}for q in parts]},'base_missing_before_mm3':abs((base-front).volume()),'base_missing_after_mm3':abs((base-out).volume()),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'limits':['Only sampled rigid upper-arm withdrawal is used to construct hidden local clearance; it is not a continuous sweep or resin tolerance approval.','No whole-base coplanar split/reunion; original base cutter overlap explicitly measured.','Independent actual-STL/interface/service review and whole-body static checks remain required.']}
(D/'evidence/front-arm-exit-author-trial.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in r['output'].items()if k!='component_data'}),flush=True)

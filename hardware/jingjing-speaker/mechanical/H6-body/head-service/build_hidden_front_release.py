"""One bounded hidden-interface release candidate. Never edits frozen sources."""
from pathlib import Path
import hashlib,json,time
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent
P=O/'output';C=O/'construction';P.mkdir(exist_ok=True);C.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sources=[];ops=[]
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True)
 assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 return q
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def save(q,p):
 z=q.to_mesh64();trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False).export(p,file_type='stl_ascii')
 m=trimesh.load_mesh(p,process=True);cs=m.split(only_watertight=False,repair=False)
 _,counts=np.unique(np.sort(m.edges,axis=1),axis=0,return_counts=True)
 return {'path':p.relative_to(B).as_posix(),'sha256':sha(p),'faces':len(m.faces),'volume_mm3':float(m.volume),'closed':bool(m.is_volume),'components':len(cs),'edges_not_two':int(np.count_nonzero(counts!=2)),'bounds_mm':m.bounds.tolist()}
def sub(label,target,negative,roi):
 cut=negative^roi;v=abs(float((target^cut).volume()));out=target-cut
 rec={'operation':label,'removed_mm3':v,'cutter_bounds_mm':list(cut.bounding_box())};ops.append(rec);print(rec,flush=True)
 save(cut,C/(label+'_negative.stl'));return out
skin=D/'skin/output/parts'
left=load(skin/'H6_bang_leftlock_pair_ready.stl');right=load(skin/'H6_right_frontlock_pair_ready.stl')
core=load(D/'hair-joints/output/H6_face_core_with_rear_hair_lock.stl');rear=load(D/'hair-joints/output/H6_rear_hair_keyed_M2.stl')
front=load(D/'joints/output/H6_front_dressed_service_final.stl')
lm=load(skin/'H6_bang_magnet.stl');rm=load(skin/'H6_rightlock_magnet.stl')
# Correct Y-axis locating pins require an axial first motion. Clear only the
# hidden high hair-root band, excluding the face, neck and rear lock hardware.
core_roi=box([-25.5,-2.5,247],[25.5,9,261])
for label,moving in [('left_root',left+lm),('right_root',right+rm)]:
 seed=moving^box([-25.55,-2.55,246.95],[25.55,44.05,261.05])
 print('sweep',label,'triangles',seed.num_tri(),flush=True)
 neg=seed.minkowski_sum(box([-.03,-35.03,-.03],[.03,.03,.03]))
 core=sub(label,core,neg,core_roi)
# The two front-lock inner surfaces touch the fixed garment near Z191 during
# withdrawal. This bounded inner relief changes neither P02 nor outside tips.
for side in ['Left','Right']:
 sign=-1 if side=='Left'else 1
 lo=[-9.65,-30.0,190.15]if sign<0 else[7.65,-30.,190.15]
 hi=[-7.65,-24.,192.1]if sign<0 else[9.65,-24.,192.1]
 roi=box(lo,hi);seed=front^box([lo[0]-.03,-30.03,lo[2]-.03],[hi[0]+.03,-24.+.03,hi[2]+.03])
 print('sweep',side,'torso triangles',seed.num_tri(),flush=True)
 neg=seed.minkowski_sum(box([-.03,-.03,-.03],[.03,35.03,.03]))
 if sign<0:left=sub('left_inner_lock',left,neg,roi)
 else:right=sub('right_inner_lock',right,neg,roi)
# Left cap's hidden root touches the stationary back-hair mating edge. Keep the
# rear lock and exterior rear-hair shape fixed; release only the cap inner band.
roi=box([-27,-3,252],[28,10,261])
seed=rear^box([-27.03,-38.03,251.97],[28.03,10.03,261.03])
print('sweep left vs rear',seed.num_tri(),flush=True)
neg=seed.minkowski_sum(box([-.03,-.03,-.03],[.03,35.03,.03]))
left=sub('left_root_rear_edge',left,neg,roi)
rows=[]
for name,q in [('H6_head_core_front_release_candidate',core),('H6_bang_front_release_candidate',left),('H6_rightlock_front_release_candidate',right)]:
 row=save(q,P/(name+'.stl'));rows.append(row);print(row,flush=True)
assert all(sha(B/r['path'])==r['sha256']for r in sources)
r={'status':'BOUNDED_HIDDEN_INTERFACE_AUTHOR_CANDIDATE_NOT_RELEASE','sources':sources,'operations':ops,'parts':rows,'proposed_order':['Withdraw right front lock along-Y with its magnet.','Withdraw left bang/lock along-Y with its magnet.','Release rear-hair M2; test Y3.2 then small-Z stage before remainder Y.'],
 'limits':['Outer-source vertices are not displaced, but subtraction can expose hidden cut surfaces; actual face/exterior preservation, printed wall thickness and bridge robustness require explicit checks.','Core cut is restricted to X+-25.5/Y-2.5..9/Z247..261, excluding neck and rear M2 interface.','Nominal0.03mm sweep allowance is an engineering candidate, not printing tolerance validation.','No whole-product pass is claimed until actual solids are read back and service paths independently verified.']}
(O/'hidden-front-release-author.json').write_text(json.dumps(r,indent=2)+'\n','utf8')

"""Single evidence-based revision of the bounded hidden-interface candidate."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent
P=O/'revision2';P.mkdir(exist_ok=True);C=P/'construction';C.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sources=[];ops=[]
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True)
 assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def mesh(q):
 z=q.to_mesh64();return trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False)
def cut(label,target,negative,roi):
 negative=negative^roi;hit=target^negative;ops.append({'id':label,'removed_mm3':abs(float(hit.volume())),'removed_bounds_mm':list(hit.bounding_box())});mesh(negative).export(C/(label+'_negative.stl'),file_type='stl_ascii');print(ops[-1],flush=True);return target-negative
skin=D/'skin/output/parts';core=load(O/'output/H6_head_core_front_release_closed.stl');left=load(O/'output/H6_bang_front_release_candidate.stl');right=load(O/'output/H6_rightlock_front_release_candidate.stl');rear=load(D/'hair-joints/output/H6_rear_hair_keyed_M2.stl')
oldleft=load(skin/'H6_bang_leftlock_pair_ready.stl');oldright=load(skin/'H6_right_frontlock_pair_ready.stl');lm=load(skin/'H6_bang_magnet.stl');rm=load(skin/'H6_rightlock_magnet.stl')
# First candidate stopped at Y-2.5. Actual line intersections show the hidden
# front lip at Y-7.0046; open that bounded mouth, leaving all lower face/neck.
roi=box([-25.5,-9,247],[25.5,9,261])
for label,moving in [('left_core_mouth',oldleft+lm),('right_core_mouth',oldright+rm)]:
 seed=moving^box([-25.53,-9.03,246.97],[25.53,44.03,261.03]);negative=seed.minkowski_sum(box([-.03,-35.03,-.03],[.03,.03,.03]));core=cut(label,core,negative,roi)
# Restore original left-first order. Its internal root must pass the still-fixed
# right cosmetic module; the latter's pegs and magnet are not altered.
roi=box([15.5,-4,252],[23,12,262]);seed=(oldright+rm)^box([15.47,-39.03,251.97],[23.03,12.03,262.03]);negative=seed.minkowski_sum(box([-.03,-.03,-.03],[.03,35.03,.03]));left=cut('left_vs_fixed_right_inner_root',left,negative,roi)
# Failed staged Z lift is not adopted. Clear only the exact posterior-cover
# contact return on the inner left rear curl; no wholesale haircut/cap remake.
cover=load(skin/'H6_curved_cover_lower_panel_service.stl');roi=box([-32.1,13.8,146.2],[-31.1,14.9,147.7]);seed=cover^box([-32.13,0,146.17],[-31.07,80,147.73]);negative=seed.minkowski_sum(box([-.03,-45.03,-.03],[.03,.03,.03]));rear=cut('rear_curl_inner_cover_return',rear,negative,roi)
parts=[];residue=[]
for name,q in [('H6_head_core_hidden_service',core),('H6_front_bang_hidden_service',left),('H6_right_frontlock_hidden_service',right),('H6_rear_hair_hidden_service',rear)]:
 raw=C/(name+'_raw.stl');mesh(q).export(raw,file_type='stl_ascii');m=trimesh.load_mesh(raw,process=True);ss=sorted(m.split(only_watertight=False,repair=False),key=lambda a:len(a.faces),reverse=True)
 for i,a in enumerate(ss[1:],1):
  p=C/(name+f'_residue{i:02}.stl');a.export(p,file_type='stl_ascii');rr={'path':p.relative_to(B).as_posix(),'sha256':sha(p),'area_mm2':float(a.area),'signed_volume_diagnostic_mm3':float(a.volume),'faces':len(a.faces),'bounds_mm':a.bounds.tolist()};residue.append(rr)
  assert a.area==0 and a.volume==0,('Nonzero residual cannot be discarded',rr)
 assert ss[0].is_volume;out=P/(name+'.stl');ss[0].export(out,file_type='stl_ascii');m=trimesh.load_mesh(out,process=True);_,counts=np.unique(np.sort(m.edges,axis=1),axis=0,return_counts=True);assert m.is_volume and np.all(counts==2) and len(m.split(only_watertight=False,repair=False))==1
 row={'name':name,'path':out.relative_to(B).as_posix(),'sha256':sha(out),'volume_mm3':float(m.volume),'faces':len(m.faces),'closed_single_all_edges_two':True};parts.append(row);print(row,flush=True)
assert all(sha(B/r['path'])==r['sha256']for r in sources)
r={'status':'SINGLE_BOUNDED_REVISION_AUTHOR_CANDIDATE_REQUIRES_PATH_AND_VISUAL_REVIEW','sources':sources,'operations':ops,'parts':parts,'zero_area_archived_boundaries':residue,'proposed_sequence':['Left module minusY35 with its magnet; right remains installed.','Right module minusY35 with its magnet.','Remove rear M2, then rear module plusY45 with no Z lift.'],'limits':['Rejected first candidate and staged-Z-lift reports retained. This revision is not declared service or print qualified.','Changes bounded to hidden high roots/mouth and exact inner rear curl return; exterior/face preservation and interfaces require actual independent checking.','No P01/P02/P04, PCB, microphone, arm, neck or rear fastener hardware source changed.']};(P/'author-report.json').write_text(json.dumps(r,indent=2)+'\n','utf8')

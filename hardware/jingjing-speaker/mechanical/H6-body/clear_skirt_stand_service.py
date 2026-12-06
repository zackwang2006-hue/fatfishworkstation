"""Actual fork swept rearward; bounded rear underside cut, not a box envelope."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;B=R.parents[1]
C=R/'joints/construction/skirt-stand-service';C.mkdir(parents=True,exist_ok=True)
src=R/'joints/output/H6_skirt_direct_print_candidate.stl'
fork=R/'support/output/S4_05_hidden_upper_fork.stl'
base=R/'skin/output/parts/H6_skirt_leg_installation_clearance.stl'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)=='f96e7e15c870dd39406ccfcadd2800acb5f0f8879447e24f28a4998a5313abeb'
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 return q,m
def save(q,p):
 t=q.to_mesh64();m=trimesh.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
 p.write_text(trimesh.exchange.stl.export_stl_ascii(m),encoding='ascii')
 return trimesh.load_mesh(p,process=True)
q,m=load(src);f,fm=load(fork);old,_=load(base)
print('Building exact fork + 0.15mm XYZ allowance +60mm Y sweep',flush=True)
# Simplification is limited to the cutter, never the visible character mesh.
# The original actual fork is retained for a separate finite-pose verification.
f_simple=f.simplify(.005)
sweep=f_simple.minkowski_sum(mf.Manifold.cube([.30,60.30,.30]).translate([-.15,-.15,-.15]))
print('Sweep built',flush=True)
save(sweep,C/'actual_fork_rearward_60mm_negative.stl')
loss=q^sweep;out=q-sweep
save(loss,C/'removed_rear_skirt_material.stl')
dest=R/'joints/output/H6_skirt_stand_service_candidate.stl';assert not dest.exists()
saved=save(out,dest)
groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
parts=[]
for i,ids in enumerate(groups):
 p=saved.submesh([ids],append=True,repair=False)
 parts.append({'id':i,'faces':len(p.faces),'is_volume':bool(p.is_volume),'volume_mm3':float(p.volume),'bounds_mm':p.bounds.tolist()})
 if len(groups)>1:(C/f'raw_component_{i:03d}.stl').write_text(trimesh.exchange.stl.export_stl_ascii(p),encoding='ascii')
report={'status':'ACTUAL_FORK_REARWARD_CLEARANCE_CANDIDATE_REQUIRES_VISUAL_AND_SERVICE_REVIEW',
 'sources':[{'path':p.relative_to(B).as_posix(),'sha256':sha(p)}for p in [src,fork,base]],
 'output':{'path':dest.relative_to(R).as_posix(),'sha256':sha(dest),'closed':bool(saved.is_volume),'components':parts,'volume_mm3':float(saved.volume)},
 'removed_volume_mm3':float(loss.volume()),'removed_bounds_mm':list(loss.bounding_box()),
 'original_engineering_skirt_loss_mm3':float((old^sweep).volume()),
 'bounds_change_mm':(saved.bounds-m.bounds).tolist(),
 'sweep':{'translation_mm':[0,60,0],'symmetric_clearance_mm':.15,'cutter_only_simplification_mm':.005},
 'limits':['Original character/face/hair are not remeshed. Any removed original engineering material is explicitly reported rather than called new artwork only.',
 'Final actual fork, retained fasteners, legs, pins, board assembly and entire base still need sampled motion and static checks.',
 'Appearance and thin edge disposition require a separate model review; do not discard detached components silently.']}
(R/'evidence/skirt-stand-service-clearance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
print(json.dumps(report,indent=2),flush=True)

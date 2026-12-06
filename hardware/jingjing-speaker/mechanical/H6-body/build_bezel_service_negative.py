"""Generate a bounded actual-bezel withdrawal negative for the decorated skirt."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;B=R.parents[1]
C=R/'joints/construction/bezel-service';C.mkdir(parents=True,exist_ok=True)
p=B/'mechanical/H5-body/skin/output/H5_removable_curved_bezel.stl'
b=R/'skin/output/parts/H6_skirt_leg_installation_clearance.stl'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p);assert m.is_volume
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
q=load(p);old=load(b)
print('Bezel',q.num_tri(),'faces; sweep +Y50 with0.05 symmetric allowance',flush=True)
cut=q.simplify(.002).minkowski_sum(mf.Manifold.cube([.10,50.10,.10]).translate([-.05,-.05,-.05]))
t=cut.to_mesh64();m=trimesh.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
out=C/'actual_bezel_plusY50_negative.npz'
np.savez_compressed(out,vert_properties=t.vert_properties,tri_verts=t.tri_verts,
    merge_from_vert=np.asarray(t.merge_from_vert,np.uint64),merge_to_vert=np.asarray(t.merge_to_vert,np.uint64))
roundtrip=np.load(out)
reopened=mf.Manifold(mf.Mesh64(roundtrip['vert_properties'],roundtrip['tri_verts'],
    merge_from_vert=roundtrip['merge_from_vert'],merge_to_vert=roundtrip['merge_to_vert']))
assert reopened.status()==mf.Error.NoError and abs(reopened.volume()-cut.volume())<1e-7
r={'status':'ACTUAL_BEZEL_SERVICE_NEGATIVE_NOT_APPLIED_BY_THIS_SCRIPT',
 'sources':[{'path':x.relative_to(B).as_posix(),'sha256':sha(x)}for x in [p,b]],
 'output':{'path':out.relative_to(R).as_posix(),'sha256':sha(out)},
 'format':'Lossless Mesh64 NPZ construction negative, preserving topology/merge records. STL diagnostic failed default Trimesh welding and remains separately retained; do not use that failed STL as the cutter.',
 'translation_mm':[0,50,0],'symmetric_allowance_mm':.05,'cutter_simplification_mm':.002,
 'original_skirt_intersection_mm3':float((old^cut).volume()),
 'limits':['Final skirt must remain one closed physical piece with visible changes and removed fragments documented.',
 'Final actual-bezel finite motion is checked independently from the simplified negative; no automatic pass.']}
(R/'evidence/bezel-service-negative.json').write_text(json.dumps(r,indent=2)+'\n','utf8')
print(json.dumps(r,indent=2),flush=True)

"""Author numerical STL roundtrip repair after local arm clearance.
No voxelization or global shape smoothing. Preserve every discarded boundary.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=D/'joints/construction/H6_front_residual_arm_exit_trial.stl'
raw=trimesh.load_mesh(p,process=False)
mesh=mf.Mesh64(np.asarray(raw.vertices,np.float64),np.asarray(raw.faces,np.uint64));merged=mesh.merge();solid=mf.Manifold(mesh)
assert solid.status()==mf.Error.NoError
components=sorted(solid.decompose(),key=lambda x:abs(x.volume()),reverse=True)
archive=D/'history/front-residual-export-boundaries';archive.mkdir(exist_ok=True)
rows=[]
def tm(s):
 z=s.to_mesh64();return trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False)
for i,s in enumerate(components):
 q=archive/('boundary%04d.stl'%i);tm(s).export(q,file_type='stl_ascii')
 rows.append({'path':q.relative_to(B).as_posix(),'sha256':sha(q),'signed_volume_mm3':s.volume(),'faces':s.num_tri(),'bounds_mm':list(s.bounding_box())})
assert all(abs(s.volume())<1e-5 for s in components[1:])
attempts=[];winner=None
for tolerance in [0,1e-6,1e-5,1e-4]:
 s=components[0] if not tolerance else components[0].set_tolerance(tolerance)
 q=D/'joints/construction'/('H6_front_residual_roundtrip_%s.stl'%str(tolerance).replace('.','p'))
 tm(s).export(q,file_type='stl_ascii');rd=trimesh.load_mesh(q,process=True);pieces=rd.split(only_watertight=False)
 row={'path':q.relative_to(B).as_posix(),'sha256':sha(q),'tolerance_mm':tolerance,'volume_mm3':float(rd.volume),'faces':len(rd.faces),'closed':bool(rd.is_volume),'components':len(pieces),'edges_not_two':int(np.count_nonzero(np.bincount(rd.edges_unique_inverse)!=2)),'volume_delta_from_main_mm3':float(rd.volume-components[0].volume())}
 attempts.append(row);print(row,flush=True)
 if rd.is_volume and len(pieces)==1 and row['edges_not_two']==0:
  winner=row;break
report={'source':{'path':p.relative_to(B).as_posix(),'sha256':sha(p)},'mesh64_exact_merge_used':merged,'preserved_boundaries':rows,'attempts':attempts,'selected':winner,'limits':['Author repair; separate hardware independent geometry/motion review required.','All seven recovered boundaries preserved. Only the main is a printing candidate; other signed boundary volumes are below0.00001mm3 and remain explicit, not hidden.','Tolerance setting, if used, is numerical local simplification of existing faces, not voxel remeshing or aesthetics smoothing.'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(D/'evidence/front-residual-roundtrip-author.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
raise SystemExit(0 if winner else 1)

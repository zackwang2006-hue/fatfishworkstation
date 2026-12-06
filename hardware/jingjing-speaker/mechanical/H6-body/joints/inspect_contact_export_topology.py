"""Author numeric STL weld diagnostics, no physical repair implied until readback.
Coordinate weld is bounded and measured; no smoothing or voxel conversion.
"""
from pathlib import Path
import json,hashlib,datetime
import numpy as np,trimesh
D=Path(__file__).resolve().parents[1];B=D.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=D/'joints/construction/H6_front_contact_hulls_trial.stl';raw=trimesh.load_mesh(p,process=False);rows=[]
for digits in [8,7,6,5]:
 m=raw.copy();m.merge_vertices(digits_vertex=digits);m.update_faces(m.nondegenerate_faces(height=10**(-digits)));m.update_faces(m.unique_faces());m.remove_unreferenced_vertices()
 parts=sorted(m.split(only_watertight=False),key=lambda x:abs(x.volume),reverse=True);main=parts[0]
 row={'digits':digits,'main_closed':bool(main.is_volume),'components':len(parts),'main_faces':len(main.faces),'main_volume_mm3':float(main.volume),'bad_edge_counts':dict(zip(*[x.tolist()for x in np.unique(np.bincount(main.edges_unique_inverse),return_counts=True)])),'other_components':[{'volume_mm3':float(q.volume),'faces':len(q.faces),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist()}for q in parts[1:]]}
 print({k:v for k,v in row.items()if k!='other_components'},flush=True)
 if main.is_volume:
  q=D/'joints/construction'/('H6_front_numeric_weld_%s.stl'%digits);main.export(q,file_type='stl_ascii');rd=trimesh.load_mesh(q,process=True)
  row['output']={'path':q.relative_to(B).as_posix(),'sha256':sha(q),'readback_closed':bool(rd.is_volume),'components':len(rd.split(only_watertight=False))}
 rows.append(row)
(D/'evidence/front-contact-topology-diagnostics.json').write_text(json.dumps({'source':{'path':p.relative_to(B).as_posix(),'sha256':sha(p)},'attempts':rows,'status':'NUMERIC_WELD_AUTHOR_DIAGNOSTIC_NOT_RELEASE','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n','utf8')

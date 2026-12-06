from pathlib import Path
import json,hashlib
import numpy as np
import trimesh,manifold3d as mf
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True)
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
 assert q.status()==mf.Error.NoError
 return m,q
def mesh(q):
 d=q.to_mesh64();return trimesh.Trimesh(d.vert_properties[:,:3],d.tri_verts,process=True)
a=ROOT/'construction/H9_E01_R2_added_material.stl'
plan=json.loads((PROJ/'mechanical/H8-print-prep/part-inspection-plan.json').read_text(encoding='utf-8'))
p=next(p for p in plan['parts'] if p['id']=='P02');s=PROJ/p['source']['path_from_project_root']
assert sha(s)==p['source']['sha256']
am,aq=load(a);sm,sq=load(s);hit=aq^sq;hm=mesh(hit)
out=ROOT/'construction/H9_R2_P02_actual_contact.stl';hm.export(out)
pieces=[]
for n,q in enumerate(hit.decompose()):
 m=mesh(q);v=float(q.volume())
 if v<1e-7:continue
 op=ROOT/'construction'/f'H9_R2_P02_contact_{n:02d}.stl';m.export(op)
 pieces.append({'volume_mm3':v,'bounds_mm':m.bounds.tolist(),'file':op.name,'sha256':sha(op)})
critical=np.array([5.5114396413,-3.5401318075,164.0])
near=trimesh.proximity.closest_point(hm,critical.reshape(1,3))
sections=[]
for z in [163.9,163.99,164,164.05,164.1,164.25,164.4]:
 seg=trimesh.intersections.mesh_plane(hm,[0,0,1],[0,0,z])
 sections.append({'Z_mm':z,'intersection_segments_world_mm':seg.tolist()})
r={'sources':[{'path':str(x),'sha256':sha(x)} for x in [a,s]],'volume_mm3':float(hit.volume()),'bounds_mm':hm.bounds.tolist(),'pieces':pieces,'critical_old_ray_entry_mm':critical.tolist(),'critical_to_contact_distance_mm':float(near[1][0]),'closest_contact_point_mm':near[0][0].tolist(),'sections':sections,'interpretation':'Contact starts at Z164, at the torso-bottom boundary. The old short chord is on the Z164 slot termination, so an upper rib cap is blocked here; material strictly below Z164 can be checked separately.'}
(ROOT/'evidence/post-R2-contact-location.json').write_text(json.dumps(r,indent=2))
print(json.dumps({k:v for k,v in r.items() if k not in ['sections','sources']},indent=2))

"""Close hidden leg/shoe openings and explicitly return inner surfaces. No voxel remesh or exterior vertex displacement."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh,manifold3d as mf
from collections import defaultdict
R=Path(__file__).resolve().parent;H=R.parents[1]/'H5-body/skin';E=R/'evidence';O=R/'output/parts';C=R/'construction/preserved-surface';O.mkdir(parents=True,exist_ok=True);C.mkdir(parents=True,exist_ok=True)
j=json.loads((H/'evidence/final-H5-readback.json').read_text());d=np.load(H/'evidence/final_H5_source_meshes_mm.npz');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def clean(v,f):
 m=trimesh.Trimesh(v.copy(),f.copy(),process=True);m.merge_vertices(digits_vertex=6);m.update_faces(m.unique_faces());m.update_faces(m.nondegenerate_faces(height=1e-8));m.remove_unreferenced_vertices();trimesh.repair.fix_winding(m);return m
def component_meshes(name):
 r=next(r for r in j['meshes']if r['source']==name);m=clean(d[r['key']+'_vertices'],d[r['key']+'_faces']);return sorted(m.split(only_watertight=False),key=lambda q:q.area,reverse=True)
def boundary(m):
 edges=m.edges;se=np.sort(edges,axis=1);_,inv,c=np.unique(se,axis=0,return_inverse=True,return_counts=True);return edges[c[inv]==1],int((c>2).sum())
def cap_hidden(m):
 be,nm=boundary(m);assert nm==0;links=defaultdict(list)
 for a,b in be:links[int(a)].append(int(b))
 assert all(len(v)==1 for v in links.values()),'branched boundary'
 loops=[];left=set(links)
 while left:
  first=min(left);ring=[first];cur=first
  while True:
   nxt=links[cur][0]
   if nxt==first:break
   assert nxt not in ring;ring.append(nxt);cur=nxt
  for z in ring:left.remove(z)
  loops.append(ring)
 v=m.vertices.tolist();f=m.faces.tolist();records=[]
 for ring in loops:
  pts=m.vertices[ring];center=pts.mean(0);cid=len(v);v.append(center.tolist())
  for a,b in zip(ring,ring[1:]+ring[:1]):f.append([b,a,cid])
  records.append({'vertices':len(ring),'bounds_mm':[pts.min(0).tolist(),pts.max(0).tolist()],'centroid_mm':center.tolist()})
 q=trimesh.Trimesh(v,f,process=True);trimesh.repair.fix_normals(q,multibody=True);assert q.is_volume
 return q,records
def mm(m):
 q=mf.Manifold(mf.Mesh(np.asarray(m.vertices,dtype=np.float32),np.asarray(m.faces,dtype=np.uint32)));assert q.status()==mf.Error.NoError;return q
def tm(q):
 a=q.to_mesh();m=trimesh.Trimesh(np.asarray(a.vert_properties)[:,:3],np.asarray(a.tri_verts),process=True);assert m.is_volume;return m
def inward(m,t):
 be,nm=boundary(m)
 if nm:raise ValueError(f'nonmanifold {nm}')
 if m.is_volume:return m.copy(),{'method':'original_closed_component','thickness_mm':None}
 n=len(m.vertices);v=np.vstack([m.vertices,m.vertices-m.vertex_normals*t]);f=[m.faces,m.faces[:,::-1]+n,np.array([[int(b),int(a),int(a+n)]for a,b in be]),np.array([[int(b),int(a+n),int(b+n)]for a,b in be])];q=trimesh.Trimesh(v,np.vstack([x for x in f if len(x)]),process=False);trimesh.repair.fix_normals(q,multibody=True)
 return q,{'method':'exact_original_outer_vertices_plus_inner_normal_offset_and_edge_returns','nominal_thickness_mm':t,'source_vertices':n,'all_original_vertices_retained_exactly':bool(np.array_equal(q.vertices[:n],m.vertices))}

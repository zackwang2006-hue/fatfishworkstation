"""Exact exterior triangles with inward finite wedges, boolean united; no voxel operation."""
from pathlib import Path
import json,time,sys
import numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1]/'H5-body/skin';D=np.load(H/'evidence/final_H5_source_meshes_mm.npz');J=json.loads((H/'evidence/final-H5-readback.json').read_text());O=R/'construction/triangle-prisms';O.mkdir(parents=True,exist_ok=True)
def source(name):
 row=next(x for x in J['meshes']if x['source']==name);m=trimesh.Trimesh(D[row['key']+'_vertices'],D[row['key']+'_faces'],process=True);m.merge_vertices(digits_vertex=6);m.update_faces(m.unique_faces());m.update_faces(m.nondegenerate_faces(height=1e-7));m.remove_unreferenced_vertices();trimesh.repair.fix_winding(m);return m
def mman(m):
 q=mf.Manifold(mf.Mesh(np.asarray(m.vertices,dtype=np.float32),np.asarray(m.faces,dtype=np.uint32)));return q
def tr(q):
 a=q.to_mesh64();m=trimesh.Trimesh(np.asarray(a.vert_properties)[:,:3],np.asarray(a.tri_verts),process=False)
 # Tangentially coincident but topologically distinct vertices can weld into
 # non-manifold four-face edges in binary STL. Separate these by 0.005 mm
 # toward their own material side; record that finite manufacturing change.
 for attempt in range(3):
  _,inv,c=np.unique(np.asarray(m.vertices,dtype=np.float32),axis=0,return_inverse=True,return_counts=True)
  mask=c[inv]>1
  if not mask.any():break
  v=m.vertices.copy();v[mask]-=m.vertex_normals[mask]*.005;m.vertices=v
 return m
def make(name,t):
 return make_mesh(source(name),name,t)
def make_mesh(m,name,t):
 n=m.vertex_normals;solids=[];chunks=[];bad=[];t0=time.time()
 for k,f in enumerate(m.faces):
  outer=m.vertices[f];inner=outer-n[f]*t;points=np.vstack([outer,inner])
  try:
   q=mf.Manifold.hull_points(points)
   if q.status()!=mf.Error.NoError or q.volume()<1e-10:bad.append(k);continue
   solids.append(q)
  except Exception:bad.append(k)
  if len(solids)>=200:
   chunks.append(mf.Manifold.batch_boolean(solids,mf.OpType.Add));solids=[]
 if solids:chunks.append(mf.Manifold.batch_boolean(solids,mf.OpType.Add))
 q=mf.Manifold.batch_boolean(chunks,mf.OpType.Add).simplify(.005);out=tr(q);out.export(O/(name+'.stl'))
 rec={'source':name,'thickness_candidate_mm':t,'input_faces':len(m.faces),'bad_faces':bad,'faces':len(out.faces),'volume_mm3':float(out.volume),'closed':bool(out.is_volume),'components':len(out.split(only_watertight=False)),'seconds':time.time()-t0,'method':'Union of exact-outer-triangle inward convex wedges; not voxelized; inward normal field intersections need independent outside-deviation review'};(O/(name+'.json')).write_text(json.dumps(rec,indent=2));print(json.dumps(rec),flush=True)
if __name__=='__main__':
 if len(sys.argv)>1 and sys.argv[1]=='--failed':
  for r in json.loads((R/'evidence/preserved-surface-construction-report.json').read_text())['failures']:
   name=r['source'];make(name,1.2 if name=='Hair' or 'hair'not in name.lower() else .9)
 else:make(sys.argv[1] if len(sys.argv)>1 else 'Hair',float(sys.argv[2]) if len(sys.argv)>2 else 1.2)

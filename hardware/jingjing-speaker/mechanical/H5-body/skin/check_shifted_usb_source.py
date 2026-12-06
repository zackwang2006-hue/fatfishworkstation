from pathlib import Path
import numpy as np,json
R=Path(__file__).resolve().parent;P=R.parents[1]/'H4-slim/skin/input/R3e_actual_meshes.json';meta=json.loads(P.read_text());data=np.load(P.with_suffix('.npz'));rows=[]
def hitids(tr,lo,hi):
 c=(lo+hi)/2;r=(hi-lo)/2;t=tr-c;ids=np.flatnonzero(np.all(t.max(axis=1)>=-r,axis=1)&np.all(t.min(axis=1)<=r,axis=1));t=t[ids]
 if not len(t):return[]
 es=[t[:,1]-t[:,0],t[:,2]-t[:,1],t[:,0]-t[:,2]];axes=[np.cross(es[0],es[1])]+[np.cross(e,a)for e in es for a in np.eye(3)];good=np.ones(len(t),bool)
 for a in axes:
  p=np.einsum('nij,nj->ni',t,a);bound=np.abs(a)@r;good&=(p.min(axis=1)<=bound+1e-8)&(p.max(axis=1)>=-bound-1e-8)
 return ids[good].tolist()
for dy,dz in[(-4,.5),(-3,1),(-3.5,.5)]:
 lo=np.array([3.68,17.6+dy,45+dz]);hi=np.array([21.68,27.6+dy,76+dz]);hits=[]
 for m in meta['meshes']:
  tri=data[m['key']+'_vertices'][data[m['key']+'_faces']]*1.2;ids=hitids(tri,lo,hi)
  if ids:hits.append({'source':m['source'],'count':len(ids),'triangle_ids':ids,'bounds':tri[ids].reshape(-1,3).min(0).tolist()+tri[ids].reshape(-1,3).max(0).tolist()})
 rows.append({'deltaY':dy,'deltaZ':dz,'plug_box':[lo.tolist(),hi.tolist()],'surface_hits':hits})
(R/'evidence/shifted-USB-source-triangle-screen.json').write_text(json.dumps({'status':'REAL_SOURCE_TRIANGLE_BOX_NECESSARY_SCREEN','rows':rows},indent=2));print(json.dumps(rows))

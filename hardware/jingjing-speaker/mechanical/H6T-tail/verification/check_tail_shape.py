"""Independent R3 actual STL/warp consistency and affected-face crossing screen."""
from pathlib import Path
import json,hashlib,datetime,argparse
import numpy as np,trimesh,manifold3d as mf
B=Path(__file__).resolve().parents[3];R=Path(__file__).resolve().parents[1];O=R/'verification';O.mkdir(exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('--revision',default='R3');ap.add_argument('--sha',default='e8651a873f695132b6832d728b39f3f87c666f40f895f979c2d7e883d82a7db9');args=ap.parse_args();rev=args.revision
P=R/('output/H6T_P04_tail_enlarged_'+rev+'.stl');W=R/('evidence/P04-vertex-warp-'+rev+'.npz');A=R/('evidence/tail-deformation-'+rev+'.json');oldp=B/'mechanical/H6-body/skin/output/parts/H6_rear_cover_final.stl'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(P)==args.sha;assert sha(oldp)=='c5bfeca4404abdbf187cd4eb52c498ea9664f0e2c5c2c748016d67e387f0279c'
src=[{'path':p.relative_to(B).as_posix(),'sha256':sha(p)}for p in [P,W,A,oldp]]
d=np.load(W);v=d['source_vertices_mm'];w=d['target_vertices_mm'];f=d['faces'];delta=w-v;changed=np.linalg.norm(delta,axis=1)>1e-10
m=trimesh.load_mesh(P,process=True);old=trimesh.load_mesh(oldp,process=True)
assert np.max(abs(m.triangles-w[f]))<1e-9 and np.max(abs(old.triangles-v[f]))<1e-9
parts=m.split(only_watertight=False);q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
edges=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
boundary=edges[changed[edges].any(1)&~changed[edges].all(1)];oldlen=np.linalg.norm(v[boundary[:,1]]-v[boundary[:,0]],axis=1);newlen=np.linalg.norm(w[boundary[:,1]]-w[boundary[:,0]],axis=1);move=np.linalg.norm(delta[boundary[:,1]]-delta[boundary[:,0]],axis=1)
affected=np.flatnonzero(changed[f].any(1));tri=w[f];otr=v[f];tree=m.triangles_tree;pairs=set()
for i in affected:
 for j in tree.intersection(np.r_[tri[i].min(0)-1e-9,tri[i].max(0)+1e-9]):
  if j==i or np.intersect1d(f[i],f[j]).size:continue
  pairs.add((min(int(i),int(j)),max(int(i),int(j))))
pairs=np.array(sorted(pairs),dtype=int).reshape(-1,2)
def crossing(t,pair):
 a=t[pair[:,0]];b=t[pair[:,1]];hit=np.zeros(len(pair),bool)
 for src,dst in [(a,b),(b,a)]:
  e1=dst[:,1]-dst[:,0];e2=dst[:,2]-dst[:,0]
  for i,j in [(0,1),(1,2),(2,0)]:
   p0=src[:,i];dr=src[:,j]-p0;h=np.cross(dr,e2);det=np.einsum('ij,ij->i',e1,h);safe=np.abs(det)>1e-12;inv=np.divide(1.,det,out=np.zeros_like(det),where=safe);s=p0-dst[:,0];u=np.einsum('ij,ij->i',s,h)*inv;qq=np.cross(s,e1);vv=np.einsum('ij,ij->i',dr,qq)*inv;tt=np.einsum('ij,ij->i',e2,qq)*inv
   hit|=safe&(u>1e-7)&(vv>1e-7)&(u+vv<1-1e-7)&(tt>1e-7)&(tt<1-1e-7)
 return hit
hits=[];baseline=[]
for k in range(0,len(pairs),20000):
 pp=pairs[k:k+20000];hh=crossing(tri,pp);oo=crossing(otr,pp)
 for ij,new,prior in zip(pp,hh,oo):
  if new:hits.append({'faces':ij.tolist(),'already_in_baseline':bool(prior),'bounds_mm':[tri[ij].min((0,1)).tolist(),tri[ij].max((0,1)).tolist()]})
  if prior:baseline.append(ij.tolist())
newhits=[x for x in hits if not x['already_in_baseline']]
area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2;oa=np.linalg.norm(np.cross(otr[:,1]-otr[:,0],otr[:,2]-otr[:,0]),axis=1)/2
nc=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);oc=np.cross(otr[:,1]-otr[:,0],otr[:,2]-otr[:,0]);nl=np.linalg.norm(nc,axis=1);ol=np.linalg.norm(oc,axis=1)
norm=np.divide(nc,nl[:,None],out=np.zeros_like(nc),where=nl[:,None]>1e-15);onorm=np.divide(oc,ol[:,None],out=np.zeros_like(oc),where=ol[:,None]>1e-15);turn=np.einsum('ij,ij->i',norm,onorm)
top=np.argsort(move)[-12:][::-1]
result={'scope':'R3 actual STL and changed-region geometric diagnostic; no printer or stress certification','source_bindings':src,'npz_keys':d.files,'actual_npz_triangles_equal':True,'faces':len(m.faces),'single_closed_volume':bool(m.is_volume and len(parts)==1),'manifold64_status':str(q.status()),'actual_volume_mm3':float(m.volume),'actual_COM_mm':m.center_mass.tolist(),'actual_bounds_mm':m.bounds.tolist(),'volume_change_mm3':float(m.volume-old.volume),'changed_vertices':int(changed.sum()),'affected_faces':len(affected),'boundary_edges':len(boundary),'max_boundary_displacement_difference_mm':float(move.max()),'boundary_examples':[{'vertex_ids':boundary[i].tolist(),'old_positions_mm':v[boundary[i]].tolist(),'new_positions_mm':w[boundary[i]].tolist(),'old_edge_mm':float(oldlen[i]),'new_edge_mm':float(newlen[i]),'endpoint_displacement_difference_mm':float(move[i])}for i in top],'changed_face_min_area_mm2':float(area[affected].min()),'changed_face_min_area_ratio':float(np.min(area[affected]/np.maximum(oa[affected],1e-25))),'normal_turn_over90_faces':int(np.count_nonzero(turn[affected]<0)),'nonadjacent_bbox_candidate_pairs':len(pairs),'proper_intersections':hits,'new_proper_intersection_count':len(newhits),'old_proper_intersections_among_pairs':baseline,'passed_limited_shape_screen':bool(m.is_volume and len(parts)==1 and q.status()==mf.Error.NoError and not newhits),'limitations':['Proper edge-through-triangle crossings of affected nonvertex-sharing faces only; shared-vertex overlaps, exact coplanar overlaps and arbitrarily near contacts are not a complete mesh self-intersection proof.','Large boundary stretch, local thickness and tail-root print strength remain design/process checks; watertightness alone is insufficient.','Unmoved actual faces match frozen P04 through explicit NPZ correspondence; no whole cover scaling.'],'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in src),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
p=O/(rev+'-shape-independent.json');assert not p.exists();p.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['single_closed_volume','changed_vertices','affected_faces','max_boundary_displacement_difference_mm','normal_turn_over90_faces','nonadjacent_bbox_candidate_pairs','new_proper_intersection_count','passed_limited_shape_screen']}),flush=True)

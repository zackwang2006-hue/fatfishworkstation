"""Separate collapsed coincident vertex fans at binary-STL four-face edges.
No smoothing/remesh: fan connectivity uses oriented edge + closest normals.
Only ambiguous contact vertices move 0.005 mm toward their own material.
"""
import numpy as np,trimesh,json,sys
from pathlib import Path
def fix_contact_fans(mesh,epsilon=.005):
 m=mesh.copy();edges=m.edges_sorted;ue,inv,c=np.unique(edges,axis=0,return_inverse=True,return_counts=True);bad=np.flatnonzero(c>2);pairmap={};evidence=[]
 for ei in bad:
  a,b=ue[ei];fs=np.unique(m.edges_face[inv==ei]);forward=[];back=[]
  for fi in fs:
   f=list(m.faces[fi]);ia=f.index(a);(forward if f[(ia+1)%3]==b else back).append(int(fi))
  assert len(forward)==len(back)==2,(a,b,fs)
  permutations=[back,back[::-1]];scores=[sum(1-np.dot(m.face_normals[f],m.face_normals[g])for f,g in zip(forward,p))for p in permutations];pairs=list(zip(forward,permutations[int(np.argmin(scores))]));pairmap[tuple([int(a),int(b)])]=pairs;evidence.append({'edge_vertices':m.vertices[[a,b]].tolist(),'paired_faces':pairs,'normal_pair_cost':min(scores)})
 v=m.vertices.tolist();f=m.faces.copy();moves=[]
 for vi in np.unique(ue[bad]):
  faces=[int(x)for x in m.vertex_faces[vi]if x>=0];links={x:set()for x in faces};byother={}
  for fi in faces:
   for other in m.faces[fi]:
    if other!=vi:byother.setdefault(int(other),[]).append(fi)
  for other,fs in byother.items():
   if len(fs)==2:pairs=[fs]
   elif len(fs)==4:pairs=pairmap[tuple(sorted([int(vi),other]))]
   else:continue
   for aa,bb in pairs:links[aa].add(bb);links[bb].add(aa)
  groups=[];left=set(faces)
  while left:
   todo=[left.pop()];group=[]
   while todo:
    x=todo.pop();group.append(x)
    for y in links[x]&left:left.remove(y);todo.append(y)
   groups.append(group)
  if len(groups)==1:continue
  for k,group in enumerate(groups):
   norm=(m.face_normals[group]*m.area_faces[group,None]).sum(axis=0);norm/=max(np.linalg.norm(norm),1e-12);point=m.vertices[vi]-epsilon*norm
   ni=int(vi)if k==0 else len(v)
   if k==0:v[ni]=point.tolist()
   else:v.append(point.tolist())
   for fi in group:f[fi][f[fi]==vi]=ni
   moves.append({'original_vertex':int(vi),'new_vertex':ni,'original_point_mm':m.vertices[vi].tolist(),'new_point_mm':point.tolist(),'incident_faces':group,'offset_mm':epsilon})
 q=trimesh.Trimesh(v,f,process=False);return q,{'original_four_face_edges':len(bad),'edge_pairing':evidence,'fan_vertex_moves':moves,'watertight_before_STL':bool(q.is_watertight),'winding':bool(q.is_winding_consistent)}
if __name__=='__main__':
 p=Path(sys.argv[1]);out=Path(sys.argv[2]);m=trimesh.load_mesh(p);q,r=fix_contact_fans(m);q.export(out);rd=trimesh.load_mesh(out);r.update({'source':str(p),'output':str(out),'readback_watertight':bool(rd.is_watertight),'readback_is_volume':bool(rd.is_volume),'volume_delta_mm3':float(rd.volume-m.volume)});out.with_suffix('.json').write_text(json.dumps(r,indent=2));print({k:v for k,v in r.items()if k not in['edge_pairing','fan_vertex_moves']})

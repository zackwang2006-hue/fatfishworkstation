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
parts=[];failures=[];body=component_meshes('Body')
for side,legidx,shoeidx in [('Right',4,10),('Left',5,11)]:
 try:
  leg,lc=cap_hidden(body[legidx]);shoe,sc=cap_hidden(body[shoeidx]);leg.export(C/f'{side}_leg_hidden_caps.stl');shoe.export(C/f'{side}_shoe_hidden_caps.stl');inter=mm(leg)^mm(shoe);joined=mm(leg)+mm(shoe);q=tm(joined);pieces=q.split(only_watertight=False);name='H6_'+side+'_leg_shoe_core';p=O/(name+'.stl');q.export(p);parts.append({'name':name,'source':'Body','source_component_indices':[legidx,shoeidx],'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(q.volume),'bounds_mm':q.bounds.tolist(),'components':len(pieces),'joined_leg_shoe_overlap_mm3':float(inter.volume()),'hidden_cap_boundaries':lc+sc,'role':'closed_print_geometry_candidate_pending_dowels_and_accessory_union','material_candidate':'tough SLA resin','unchanged_outer_source_vertices_before_union':True})
 except Exception as ex:failures.append({'source':'Body','side':side,'operation':'leg_shoe_core','error':repr(ex)})
for row in j['meshes']:
 name=row['source']
 if not('hair'in name.lower()or'ribbon'in name or'whale_tail'in name):continue
 try:
  comps=component_meshes(name);solids=[];r=[]
  for i,c in enumerate(comps):
   q,rec=inward(c,1.2 if name=='Hair'else .9 if 'hair'in name.lower()else 1.2);q.export(C/(name+f'_component{i:02d}.stl'));rec['component_index']=i;rec['closed']=q.is_volume;rec['signed_volume_mm3']=float(q.volume);r.append(rec)
   if not q.is_volume:raise ValueError(f'offset component {i} not positive closed volume')
   solids.append(mm(q))
  union=mf.Manifold.batch_boolean(solids,mf.OpType.Add)if len(solids)>1 else solids[0];q=tm(union);p=C/(name+'_union.stl');q.export(p);parts.append({'name':'H6_'+name,'source':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(q.volume),'bounds_mm':q.bounds.tolist(),'components':len(q.split(only_watertight=False)),'component_construction':r,'role':'closed_geometry_trial_pending_self_intersection_thickness_and_attachment','material_candidate':'tough SLA resin'})
 except Exception as ex:failures.append({'source':name,'operation':'preserved_surface_inward_wall','error':repr(ex)})
report={'status':'EXACT_OUTER_SURFACE_CONSTRUCTION_SUBSET_NOT_PRINT_RELEASE','source_NPZ_sha256':sha(H/'evidence/final_H5_source_meshes_mm.npz'),'parts':parts,'failures':failures,'limits':['Boolean topology validity does not certify wall thickness, cured resin toughness, supports or attachment.','Small original components are explicitly retained in construction files and inventory; no failed component is silently discarded.','Face and artwork UV not changed; print color/eye details remain paint/decal design separately.']};(E/'preserved-surface-construction-report.json').write_text(json.dumps(report,indent=2));print(json.dumps({'parts':len(parts),'failures':failures,'leg_shoe':[p for p in parts if p['source']=='Body']},indent=2),flush=True)

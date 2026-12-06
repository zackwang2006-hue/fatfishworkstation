"""Localized vertex warp of frozen physical P04. No remesh, no other part edits."""
from pathlib import Path
import json,hashlib,numpy as np,trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra,connected_components
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parent;B=R.parent;E=R/'evidence';O=R/'output';E.mkdir(exist_ok=True);O.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
base=B/'H6-body/skin/output/parts/H6_rear_cover_final.stl';assert sha(base)=='c5bfeca4404abdbf187cd4eb52c498ea9664f0e2c5c2c748016d67e387f0279c'
src=B/'H5-body/skin/evidence/final_H5_source_meshes_mm.npz';d=np.load(src);tail=trimesh.Trimesh(d['m02_vertices'],d['m02_faces'],process=True)
u,c=np.unique(tail.edges_sorted,axis=0,return_counts=True);boundary=np.unique(u[c==1]);root_ids=boundary[tail.vertices[boundary,1]<12];root=tail.vertices[root_ids].mean(0)
edges=tail.edges_unique;length=np.linalg.norm(np.diff(tail.vertices[edges],axis=1)[:,0,:],axis=1);g=coo_matrix((np.r_[length,length],(np.r_[edges[:,0],edges[:,1]],np.r_[edges[:,1],edges[:,0]])),shape=(len(tail.vertices),)*2).tocsr()
# The author's tail has separate fin surface patches. Bridge only their nearest
# vertices in this distance graph; the physical mesh is not joined or edited here.
bridges=[]
while True:
 count,labels=connected_components(g,directed=False)
 if count==1:break
 root_label=labels[root_ids[0]];inside=np.flatnonzero(labels==root_label);outside=np.flatnonzero(labels!=root_label);distance,nearest=cKDTree(tail.vertices[inside]).query(tail.vertices[outside]);j=int(np.argmin(distance));a=int(inside[nearest[j]]);b=int(outside[j]);gap=float(distance[j]);assert gap<3,(count,gap)
 bridges.append({'source_vertex_ids':[a,b],'distance_mm':gap,'role':'graph distance selection only, not a physical material bridge'});g=g.tolil();g[a,b]=g[b,a]=max(gap,1e-8);g=g.tocsr()
geod=dijkstra(g,indices=root_ids,min_only=True);assert np.isfinite(geod).all()
m=trimesh.load_mesh(base,process=True);v=m.vertices.copy();f=m.faces.copy()
eligible=np.all((v>=tail.bounds[0]-2.1)&(v<=tail.bounds[1]+2.1),axis=1);ids=np.flatnonzero(eligible)
closest,dist,face=trimesh.proximity.closest_point(tail,v[ids]);bary=trimesh.triangles.points_to_barycentric(tail.triangles[face],closest);metric=np.sum(geod[tail.faces[face]]*bary,axis=1)
others=trimesh.util.concatenate([trimesh.Trimesh(d[k+'_vertices'],d[k+'_faces'],process=False)for k in ['m01','m03','m04','m05','m06']]);near=np.flatnonzero(dist<=2.0);otherdist=np.full(len(ids),np.inf);otherdist[near]=trimesh.proximity.closest_point(others,v[ids[near]])[1];tail_only=(dist<=2.0)&(dist+.025<otherdist)
smooth=lambda a: np.clip(a,0,1)**2*(3-2*np.clip(a,0,1))
weight=np.zeros(len(v));weight[ids]=smooth((metric-35)/30)*tail_only
fin=np.zeros(len(v));fin[ids]=smooth((metric-75)/12)*smooth((v[ids,2]-125)/9)*smooth((v[ids,0]-20)/8)*tail_only
physical_edges=m.edges_unique;physical_length=np.linalg.norm(np.diff(v[physical_edges],axis=1)[:,0,:],axis=1)
physical_graph=coo_matrix((np.r_[physical_length,physical_length],(np.r_[physical_edges[:,0],physical_edges[:,1]],np.r_[physical_edges[:,1],physical_edges[:,0]])),shape=(len(v),)*2).tocsr()
initial_active=(weight>0)|(fin>0);border=physical_edges[initial_active[physical_edges].any(1)&~initial_active[physical_edges].all(1)]
fixed=np.flatnonzero(~initial_active);fixed=np.unique(np.r_[fixed,border.reshape(-1)])
boundary_distance=dijkstra(physical_graph,indices=fixed,min_only=True);feather=smooth(boundary_distance/8);weight*=feather;fin*=feather
root_spatial_gate=smooth((v[:,0]+v[:,1]-50)/20);weight*=root_spatial_gate;fin*=root_spatial_gate
fin_pivot=np.array([41.,56.,125.]);delta=.30*weight[:,None]*(v-root)+.05*fin[:,None]*(v-fin_pivot)
assert np.isfinite(delta).all();changed=np.linalg.norm(delta,axis=1)>1e-10;delta[~changed]=0;newv=v+delta;newv[~changed]=v[~changed]
assert changed.any();assert np.array_equal(newv[~changed],v[~changed])
out=trimesh.Trimesh(newv,f,process=False);assert out.is_volume and len(out.split())==1
path=O/'H6T_P04_tail_enlarged_R4.stl';path.write_text(trimesh.exchange.stl.export_stl_ascii(out),encoding='ascii');read=trimesh.load_mesh(path,process=True);assert read.is_volume and len(read.split())==1
np.savez_compressed(E/'P04-vertex-warp-R4.npz',source_vertices_mm=v,target_vertices_mm=newv,faces=f,tail_weight=weight,fin_weight=fin,changed=changed,boundary_feather=feather,root_spatial_gate=root_spatial_gate)
cross=m.edges_unique[changed[m.edges_unique].any(axis=1)&~changed[m.edges_unique].all(axis=1)]
edge_move=np.linalg.norm(delta[cross[:,0]]-delta[cross[:,1]],axis=1) if len(cross) else np.array([])
tail_source_ids=ids[dist<=2.0];fin_ids=ids[(metric>87)&(v[ids,2]>134)&(v[ids,0]>28)&(dist<=2)]
report={'status':'LOCAL_PHYSICAL_CANDIDATE_PENDING_INDEPENDENT_SCREEN','source_P04':{'path':str(base),'sha256':sha(base)},'output':{'path':str(path.relative_to(R)),'sha256':sha(path),'volume_mm3':float(read.volume),'center_mass_mm':read.center_mass.tolist(),'bounds_mm':read.bounds.tolist(),'watertight':bool(read.is_watertight),'connected_components':1},'definition':{'root_ring_filter':'original whale-tail boundary vertices with worldY<12mm, excluding middle author seams','root_center_mm':root.tolist(),'root_vertex_count':len(root_ids),'selection':'Physical P04 vertices within2.0mm of original tail surface; interpolated original tail graph geodesic distance from true root ring','root_fixed_until_geodesic_mm':35,'transition_full_at_mm':65,'tail_uniform_terminal_scale':1.30,'fin_target_terminal_scale':1.35,'fin_local_pivot_mm':fin_pivot.tolist(),'fin_weight':'smoothstep((geodesic-75)/12)*smoothstep((Z-125)/9)*smoothstep((X-20)/8)','formula':'p_new=p+0.30*tail_weight*(p-root)+0.05*fin_weight*(p-fin_pivot); all unselected vertices exactly unchanged'},'source_vertex_count':len(v),'changed_vertices':int(changed.sum()),'faces_unchanged':True,'nonselected_vertices_exactly_unchanged':True,'changed_source_bounds_mm':[v[changed].min(0).tolist(),v[changed].max(0).tolist()],'changed_target_bounds_mm':[newv[changed].min(0).tolist(),newv[changed].max(0).tolist()],'tail_region_old_bounds_mm':[v[tail_source_ids].min(0).tolist(),v[tail_source_ids].max(0).tolist()],'tail_region_new_bounds_mm':[newv[tail_source_ids].min(0).tolist(),newv[tail_source_ids].max(0).tolist()],'fin_full_weight_region_vertices':len(fin_ids),'maximum_vertex_displacement_mm':float(np.linalg.norm(delta,axis=1).max()),'selection_boundary_crossing_edges':len(cross),'maximum_boundary_edge_displacement_difference_mm':float(edge_move.max())if len(edge_move)else 0,'volume_delta_mm3':float(read.volume-m.volume),'source_volume_mm3':float(m.volume),'source_center_mass_mm':m.center_mass.tolist(),'warp_npz_sha256':sha(E/'P04-vertex-warp-R4.npz'),'limits':['Same topology and closed connected STL are checked; self-intersection, neighbor clearances, service paths and air apertures require independent review.','No cover scaling, no source geometry/UV edits, no print/material qualification inferred.']}
report['source_art_patch_graph_bridges']=bridges;report['warp_npz_sha256']=sha(E/'P04-vertex-warp-R4.npz');report['semantic_exclusion']='Tail must be at least0.025mm closer than source skirt/ribbons; nearby white ornament vertices are kept fixed.';report['rejected_nearby_other_art_vertices']=int(((dist<=2)&~tail_only).sum());report['boundary_feather']='Keep all unselected vertices and first shared-edge ring fixed; multiply deformation by smoothstep of physical-mesh geodesic distance from this fixed set over8mm.';report['numerical_zero_displacement_mm']=1e-10;report['additional_root_protection']='Old worldX+Y<=50mm fixed exactly; smoothstep50..70mm multiplies prior warp. AtX+Y>=70mm R3 target coordinates are retained exactly.'
(E/'tail-deformation-R4.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

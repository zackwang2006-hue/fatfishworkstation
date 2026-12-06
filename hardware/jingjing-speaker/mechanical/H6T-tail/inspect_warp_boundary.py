from pathlib import Path
import numpy as np,trimesh,json
R=Path(__file__).resolve().parent;d=np.load(R/'evidence/P04-vertex-warp.npz');v=d['source_vertices_mm'];n=d['target_vertices_mm'];f=d['faces'];changed=d['changed'];m=trimesh.Trimesh(v,f,process=False);ed=m.edges_unique;ed=ed[changed[ed].any(1)&~changed[ed].all(1)];dv=n-v;gap=np.linalg.norm(np.diff(dv[ed],axis=1)[:,0],axis=1);rows=[]
for k in np.argsort(gap)[-16:][::-1]:
 ids=ed[k];rows.append({'vertices':ids.tolist(),'source_mm':v[ids].tolist(),'target_mm':n[ids].tolist(),'weights':d['tail_weight'][ids].tolist(),'original_edge_length_mm':float(np.linalg.norm(v[ids[0]]-v[ids[1]])),'displacement_difference_mm':float(gap[k]),'incident_faces':np.flatnonzero(np.isin(f,ids).sum(1)==2).tolist()})
(R/'evidence/warp-boundary-review.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows[:6],indent=2))

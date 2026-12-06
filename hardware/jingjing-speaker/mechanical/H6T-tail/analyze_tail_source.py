from pathlib import Path
import json,hashlib,numpy as np,trimesh
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parent;B=R.parent;E=R/'evidence';E.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
source=B/'H5-body/skin/evidence/final_H5_source_meshes_mm.npz'
d=np.load(source);tail=trimesh.Trimesh(d['m02_vertices'],d['m02_faces'],process=True)
edges=tail.edges_sorted;u,c=np.unique(edges,axis=0,return_counts=True);be=u[c==1];boundary=tail.vertices[np.unique(be)]
p=B/'H6-body/skin/output/parts/H6_rear_cover_final.stl';cover=trimesh.load_mesh(p)
report={'source_tail_npz':str(source),'source_sha256':sha(source),'P04':str(p),'P04_sha256':sha(p),'tail_bounds_mm':tail.bounds.tolist(),'tail_vertices':len(tail.vertices),'boundary_points_mm':boundary.tolist(),'boundary_centroid_mm':boundary.mean(0).tolist() if len(boundary) else None,'cover_bounds_mm':cover.bounds.tolist()}
(E/'source-tail-analysis.json').write_text(json.dumps(report,indent=2))
fig,axs=plt.subplots(1,3,figsize=(15,6))
for ax,(i,j,name)in zip(axs,[(0,2,'XZ rear projection'),(1,2,'YZ side'),(0,1,'XY top')]):
 ax.scatter(cover.vertices[:,i],cover.vertices[:,j],s=.12,c='gray',alpha=.12);ax.triplot(tail.vertices[:,i],tail.vertices[:,j],tail.faces,lw=.2,c='blue');ax.scatter(boundary[:,i],boundary[:,j],s=12,c='red');ax.axis('equal');ax.set_title(name);ax.grid(True)
fig.tight_layout();fig.savefig(E/'tail-source-projections.png',dpi=140)
print(json.dumps(report,indent=2))

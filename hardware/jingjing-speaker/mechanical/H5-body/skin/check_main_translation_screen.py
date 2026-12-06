from pathlib import Path
import numpy as np,trimesh,json
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parent;m=trimesh.load_mesh(R/'output/H5_skirt_outer_solid_construction.stl');tree=cKDTree(m.triangles_center)
poly=np.array([[23,25],[-23,25],[-25,23],[-25,-15],[25,-15],[25,23]])
base=np.array([[*p,z]for i,a in enumerate(poly)for p in a[None,:]+np.linspace(0,1,201)[:,None]*(poly[(i+1)%len(poly)]-a)for z in[83.4,84.2,85]])
rows=[]
for dy in[0,-1,-2,-3,-4]:
 for dz in[0,1,2,3]:
  q=base+[0,dy,dz];_,idx=tree.query(q,k=24);cp=trimesh.triangles.closest_point(m.triangles[idx.reshape(-1)],np.repeat(q,24,axis=0));ds=np.linalg.norm(cp-np.repeat(q,24,axis=0),axis=1).reshape(-1,24).min(axis=1);i=ds.argmin();rows.append({'deltaY':dy,'deltaZ':dz,'min_distance':float(ds[i]),'point':q[i].tolist()})
(R/'evidence/Main-translation-necessary-screen.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows))

"""Additional face/edge wall sampling; explicitly not a certified global minimum."""
from pathlib import Path
import numpy as np,trimesh,json
from scipy.spatial import cKDTree
ROOT=Path(__file__).resolve().parent;d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];inner=d['inner_vertices'];tri=inner[f]
surface=trimesh.Trimesh(v,f,process=False);edge=surface.edges_unique
points=np.vstack([v,v[f].mean(1),v[edge].mean(1)]);tree=cKDTree(tri.mean(1));dist=[]
for start in range(0,len(points),1000):
 p=points[start:start+1000];_,idx=tree.query(p,k=48);q=np.repeat(p,48,axis=0);near=trimesh.triangles.closest_point(tri[idx.ravel()],q);dist.extend(np.linalg.norm(near-q,axis=1).reshape(-1,48).min(1))
dist=np.asarray(dist);order=np.argsort(dist)[:20]
report={'status':'DENSE_WALL_SAMPLE_SCREEN_NOT_GLOBAL_MINIMUM_CERTIFICATION','sample_count':len(points),'sample_types':['all outer vertices','all outer triangle centroids','all unique outer edge midpoints'],'minimum_mm':float(dist.min()),'p01_mm':float(np.quantile(dist,.01)),'median_mm':float(np.median(dist)),'count_below1p6':int((dist<1.6).sum()),'lowest20':[{'xyz_mm':points[i].tolist(),'distance_mm':float(dist[i])} for i in order],'method':'Nearest point from each sample to48 nearby inner triangles (candidate search via centroid tree); cannot exclude global unsampled extrema.'}
(ROOT/'evidence/curved-cover-dense-wall-screen.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:report[k] for k in ['sample_count','minimum_mm','p01_mm','count_below1p6']}))

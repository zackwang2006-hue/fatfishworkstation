"""Real closed normal-offset curved cover blank; no original character deletion."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from scipy.spatial import cKDTree
import manifold3d as mfd
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output';OUT.mkdir(exist_ok=True)
data=np.load(ROOT/'evidence/curved-cover-surface-candidate.npz');source=data['vertices'].reshape(-1,61,3);source=source[source[:,0,2]>=90];nr,nc,_=source.shape
v=source.reshape(-1,3);faces=[]
for i in range(nr-1):
 for j in range(nc-1):
  a=i*nc+j;b=a+1;c=a+nc;d=c+1;faces.extend([[a,c,b],[b,c,d]])
f=np.array(faces,dtype=np.int32);surface=trimesh.Trimesh(v,f,process=False);normals=surface.vertex_normals
assert normals[:,1].min()>0
thickness=1.8;inner=v-thickness*normals;n=len(v)
boundary=list(range(nc))+[i*nc+nc-1 for i in range(1,nr)]+list(range(n-2,n-nc-1,-1))+[i*nc for i in range(nr-2,0,-1)]
walls=[]
for a,b in zip(boundary,boundary[1:]+boundary[:1]):walls.extend([[a,b,b+n],[a,b+n,a+n]])
shell=trimesh.Trimesh(np.vstack([v,inner]),np.vstack([f,f[:,::-1]+n,np.array(walls)]),process=True);shell.fix_normals()
path=OUT/'SKIN_H4_curved_cover_blank_normal1p8.stl';shell.export(path)
solid=mfd.Manifold(mfd.Mesh(np.array(shell.vertices,dtype=np.float32),np.array(shell.faces,dtype=np.uint32)))
innertri=inner[f];tree=cKDTree(innertri.mean(1));_,idx=tree.query(v,k=32);query=np.repeat(v,32,axis=0);near=trimesh.triangles.closest_point(innertri[idx.ravel()],query);dist=np.linalg.norm(near-query,axis=1).reshape(-1,32).min(1)
outer_norm=surface.face_normals;inner_norm=trimesh.triangles.normals(innertri)[0];dots=(outer_norm*inner_norm).sum(1)
pointchecks=[]
for x in [-18,18]:
 for z in [94,106]:
  mask=(v[:,0]-x)**2+(v[:,2]-z)**2<=4**2
  pointchecks.append({'x':x,'z':z,'probe_radius_mm':4,'inner_Y_min':float(inner[mask,1].min()),'steel_Ymax_with0p3clearance':float(inner[mask,1].min()-.3)})
rep={'status':'CLOSED_CURVED_COVER_BLANK_NOT_DRILLED_OR_DFM_RELEASE','source_surface':'evidence/curved-cover-surface-candidate.npz','original_character_cut':False,'domain_Z_mm':[90,154],'normal_offset_requested_mm':1.8,'vertices':len(shell.vertices),'triangles':len(shell.faces),'watertight':bool(shell.is_watertight),'winding_consistent':bool(shell.is_winding_consistent),'connected_components':len(shell.split()),'volume_mm3':float(shell.volume),'manifold_status':str(solid.status()),'approx_outer_to_inner_distance_mm':{'min':float(dist.min()),'p01':float(np.quantile(dist,.01)),'median':float(np.median(dist)),'method':'outer vertices against closest of32 nearby inner triangles; a sampling screen, not certified global minimum wall.'},'normal_offset_folded_inner_triangle_count':int((dots<=0).sum()),'four_support_point_neighborhoods':pointchecks,'file':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'limitations':['Solid closure alone cannot certify self-intersections, normal minimum wall, tool access or manufacturing.','No speaker/vent/USB/screw cuts applied; those must follow frozen CAD interfaces.','Original source skin remains untouched; its later cut and fixed-wall seam must be genuinely joined.']}
rep['domain_Z_mm']=[float(v[:,2].min()),float(v[:,2].max())]
(ROOT/'evidence/curved-cover-blank-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');np.savez_compressed(ROOT/'evidence/curved-cover-blank.npz',vertices=shell.vertices,faces=shell.faces,outer_vertices=v,outer_faces=f,inner_vertices=inner)
print(json.dumps(rep,indent=2))

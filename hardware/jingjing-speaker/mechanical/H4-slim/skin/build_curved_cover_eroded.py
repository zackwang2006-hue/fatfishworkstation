"""Closed graph shell with inward spherical envelope; avoids normal-offset foldover."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
import manifold3d as mfd
import shutil
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output';OUT.mkdir(exist_ok=True)
d=np.load(ROOT/'evidence/curved-cover-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];surface=trimesh.Trimesh(v,f,process=False);n=len(v)
interp=LinearNDInterpolator(v[:,[0,2]],v[:,1]);tree=cKDTree(surface.triangles_center[:,[0,2]])
def sample(q):
 vals=np.asarray(interp(q));bad=~np.isfinite(vals)
 if bad.any():
  _,idx=tree.query(q[bad]);norm=surface.face_normals[idx];o=surface.triangles[idx,0];vals[bad]=o[:,1]-(norm[:,0]*(q[bad,0]-o[:,0])+norm[:,2]*(q[bad,1]-o[:,2]))/norm[:,1]
 return vals
radius=1.9;offset=np.array([(x,z) for x in np.arange(-radius,radius+.001,.2) for z in np.arange(-radius,radius+.001,.2) if x*x+z*z<=radius**2]);offset=np.vstack([offset,[0,0]])
inner_y=np.full(n,np.inf)
for delta in offset:
 inner_y=np.minimum(inner_y,sample(v[:,[0,2]]+delta)-np.sqrt(max(0,radius**2-float(delta@delta))))
inner=v.copy();inner[:,1]=inner_y
# Retain pre-correction evidence; adjust only local inner vertices, never exterior.
history=ROOT/'evidence/history-cover-blank';history.mkdir(exist_ok=True)
for old in [OUT/'SKIN_H4_curved_cover_closed_blank.stl',ROOT/'evidence/curved-cover-closed-blank-report.json',ROOT/'evidence/curved-cover-closed-blank.npz']:
 if old.exists() and not (history/old.name).exists():shutil.copy2(old,history/old.name)
correction=[];base_inner=inner.copy()
for iteration in range(12):
 tri=inner[f];_,near_idx=cKDTree(tri.mean(1)).query(v,k=48);query=np.repeat(v,48,axis=0);closest=trimesh.triangles.closest_point(tri[near_idx.ravel()],query).reshape(n,48,3);lengths=np.linalg.norm(closest-v[:,None,:],axis=2);best=np.argmin(lengths,axis=1);distance=lengths[np.arange(n),best];bad=np.where(distance<1.625)[0]
 correction.append({'iteration':iteration,'minimum_sampled_wall':float(distance.min()),'vertices_below1p625':len(bad)})
 if not len(bad):break
 retreat=np.zeros(n)
 for j in bad:
  direction=(v[j]-closest[j,best[j]])/max(distance[j],1e-8);amount=min(.6,(1.64-distance[j])/max(.25,abs(direction[1])));affected=f[near_idx[j,best[j]]];retreat[affected]=np.maximum(retreat[affected],amount)
 inner[:,1]-=retreat
# The same XZ triangulation gives a non-self-folding single-valued inner graph.
edge_count={};directed={}
for tri in f:
 for a,b in zip(tri,np.roll(tri,-1)):
  k=tuple(sorted((int(a),int(b))));edge_count[k]=edge_count.get(k,0)+1;directed[k]=(int(a),int(b))
boundary=[directed[e] for e,c in edge_count.items() if c==1];walls=[]
for a,b in boundary:walls.extend([[a,b+n,b],[a,a+n,b+n]])
shell=trimesh.Trimesh(np.vstack([v,inner]),np.vstack([f,f[:,::-1]+n,np.array(walls)]),process=True)
assert shell.is_watertight and shell.is_winding_consistent and len(shell.split())==1
if shell.volume<0:shell.invert()
path=OUT/'SKIN_H4_curved_cover_closed_blank.stl';shell.export(path);solid=mfd.Manifold(mfd.Mesh(np.array(shell.vertices,dtype=np.float32),np.array(shell.faces,dtype=np.uint32)))
innertri=inner[f];tree2=cKDTree(innertri.mean(1));_,idx=tree2.query(v,k=48);q=np.repeat(v,48,axis=0);near=trimesh.triangles.closest_point(innertri[idx.ravel()],q);dist=np.linalg.norm(near-q,axis=1).reshape(-1,48).min(1)
checks=[]
for x in [-21,21]:
 for z in [94,104]:
  m=(v[:,0]-x)**2+(v[:,2]-z)**2<=9;checks.append({'x':x,'z':z,'radius':3,'inner_Y_min':float(inner[m,1].min()),'steel_clearance_to_Y23':float(inner[m,1].min()-23)})
rep={'status':'CLOSED_CURVED_BLANK_GEOMETRY_SUBSET_NOT_FULL_DFM_RELEASE','source_surface_file':'evidence/curved-cover-blank.npz','original_character_cut':False,'method':'Inward sphere-support envelope of outer single-valued Y(X,Z), radius1.9mm sampled0.2mm; same XZ triangulation prevents inner normal-offset folding. Exterior boundary queries use local triangle-plane extension. Local inward-only vertex retreats correct sampled sub1.625mm spots without changing the outer surface.','wall_correction_iterations':correction,'maximum_local_inner_retreat_Y_mm':float((base_inner[:,1]-inner[:,1]).max()),'outer_bounds_mm':[v.min(0).tolist(),v.max(0).tolist()],'vertices':len(shell.vertices),'faces':len(shell.faces),'watertight':bool(shell.is_watertight),'winding_consistent':bool(shell.is_winding_consistent),'connected_components':1,'volume_mm3':float(shell.volume),'manifold_status':str(solid.status()),'sampled_wall_mm':{'min':float(dist.min()),'p01':float(np.quantile(dist,.01)),'median':float(np.median(dist)),'vertex_to_48_near_inner_triangles_not_global_minimum':True},'inner_is_single_valued_graph':True,'four_support_neighborhoods':checks,'file':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'limits':['Blank has no holes yet, original skin is untouched.','Sampled wall is not full surface normal-wall tolerance or print-process certification.','Source rear fit is +0.5..2.5mm Y allowance; inward wall may intrude over the original skin which must be cut at integration.','Actual CAD collision, fitting, sealing and fastener holes follow frozen interfaces.']}
(ROOT/'evidence/curved-cover-closed-blank-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');np.savez_compressed(ROOT/'evidence/curved-cover-closed-blank.npz',vertices=shell.vertices,faces=shell.faces,outer_vertices=v,outer_faces=f,inner_vertices=inner)
print(json.dumps(rep,indent=2))

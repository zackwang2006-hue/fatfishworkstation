from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
O=R/'output/parts';C=R/'construction/cloth-regions';records=[]
def capsule(a,b,r):
 dv=b-a;l=np.linalg.norm(dv);rot=trimesh.geometry.align_vectors([0,0,1],dv/l);return mf.Manifold.cylinder(l,r,r,32).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,24).translate(a)+mf.Manifold.sphere(r,24).translate(b)
for side,sgn in [('Left',-1),('Right',1)]:
 source=C/f'H6_{side}_sleeve_arm_raw.stl';parts=sorted(trimesh.load_mesh(source).split(only_watertight=False),key=lambda m:m.volume,reverse=True);q=mm(parts[0]);links=[];fragments=[]
 for i,m in enumerate(parts[1:],1):
  if m.volume<.05:
   fragments.append({'index':i,'signed_volume_mm3':float(m.volume),'disposition':'Numerical enclosed void or sub-.05mm3 boundary sliver retained in raw construction; filled/omitted in physical solid'});continue
  base=tr(q);allowed=np.flatnonzero(m.vertices[:,0]*sgn>=26)if m.volume>100 and i!=1 else np.arange(len(m.vertices))
  if not len(allowed):allowed=np.arange(len(m.vertices))
  ds,ix=cKDTree(base.vertices).query(m.vertices[allowed]);k=int(ds.argmin());a=m.vertices[allowed[k]];b=base.vertices[ix[k]];rad=1.3 if i==1 else .65;bridge=capsule(a,b,rad);q=q+mm(m)+bridge;links.append({'component':i,'source_volume_mm3':float(m.volume),'bridge_endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':rad,'gap_mm':float(ds[k]),'purpose':'hidden wrist load bridge'if i==1 else 'hidden sleeve/frill return bridge'})
 p=O/f'H6_{side}_sleeve_arm_connected_candidate.stl';tr(q).export(p);m=trimesh.load_mesh(p);section=m.section([1,0,0],[sgn*24.01,0,0]);contours=[]if section is None else[a.tolist()for a in section.discrete];records.append({'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'closed':bool(m.is_volume),'components':len(m.split(only_watertight=False)),'root_plane_X_mm':sgn*24,'root_section_X_mm':sgn*24.01,'root_section_contours_mm':contours,'assembly_axis_toward_body':[-sgn,0,0],'material':'tough SLA resin; sleeve wall1.6mm/ruffles0.9mm, solid original hand/forearm','bridges':links,'numerical_fragments':fragments,'limits':['Actual shoulder locating and retention geometry pending paired CAD; no joint load qualification.','Visible outside source silhouette/face unchanged; new bridges lie at wrist and hidden root/frill interfaces, require preview.']});print(side,m.is_volume,len(m.split(only_watertight=False)),m.volume,flush=True)
(E/'arm-connected-candidates.json').write_text(json.dumps({'status':'CONNECTED_ARMS_FOR_PAIRED_SHOULDER_INTERFACE','parts':records},indent=2))

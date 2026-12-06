"""Explicit triangle surface coverage and magnet backing sections; no 3D difference shortcut."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh
from shapely.geometry import Polygon,LineString,Point
from shapely.ops import unary_union,polygonize
D=Path(__file__).resolve().parents[1];B=D.parents[1];P=Path(__file__).resolve().parent/'revision2';src=[];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume;src.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
 k=np.round(m.triangles,8);idx=np.lexsort((k[:,:,2],k[:,:,1],k[:,:,0]),axis=1);k=np.take_along_axis(k,idx[:,:,None],axis=1);m.metadata['keys']=[t.tobytes()for t in k];return m
def clip(poly,lo,hi):
 for ax in range(3):
  for bound,sgn in [(lo[ax],1),(hi[ax],-1)]:
   if not len(poly):return np.array([])
   out=[]
   for a,b in zip(poly,np.roll(poly,-1,axis=0)):
    da=(a[ax]-bound)*sgn;db=(b[ax]-bound)*sgn
    if da>=-1e-12:out.append(a)
    if(da<0 and db>0)or(da>0 and db<0):out.append(a+(b-a)*da/(da-db))
   poly=np.array(out)
 return poly
def coverage(a,b,lo,hi):
 keys=set(b.metadata['keys']);mask=np.all(a.triangles.max(1)>=lo,axis=1)&np.all(a.triangles.min(1)<=hi,axis=1);ids=np.where(mask)[0];missing=[int(i)for i in ids if a.metadata['keys'][i]not in keys];details=[]
 for i in missing:
  tri=a.triangles[i];poly=clip(tri,np.array(lo),np.array(hi))
  if len(poly)<3:continue
  n=a.face_normals[i];u=tri[1]-tri[0];u=u/np.linalg.norm(u);v=np.cross(n,u);basis=np.array([u,v]);project=lambda t:(t-tri[0])@basis.T
  original=Polygon(project(poly))
  if original.area<1e-12:continue
  near=list(b.triangles_tree.intersection(np.r_[poly.min(0)-1e-6,poly.max(0)+1e-6]));candidates=[]
  for j in near:
   t=b.triangles[j]
   if abs(np.dot(b.face_normals[j],n))<1-1e-8 or max(abs((t-tri[0])@n))>1e-6:continue
   p=Polygon(project(t))
   if p.is_valid and p.area>1e-14:candidates.append(p)
  surface=unary_union(candidates);outside=original.difference(surface).area
  details.append({'triangle':i,'clipped_area_mm2':original.area,'uncovered_area_mm2':outside,'candidate_triangles':len(candidates)})
 return {'intersecting_triangles':len(ids),'exact_triangle_matches_rounded1e_8mm':len(ids)-len(missing),'remaining_faces_planar_checked':details,'uncovered_area_mm2':sum(x['uncovered_area_mm2']for x in details)}
core0=load(D/'hair-joints/output/H6_face_core_with_rear_hair_lock.stl');core=load(P/'H6_head_core_hidden_service.stl');rear0=load(D/'hair-joints/output/H6_rear_hair_keyed_M2.stl');rear=load(P/'H6_rear_hair_hidden_service_complete.stl');checks=[]
for label,a,b,lo,hi in [('neck',core0,core,[-12,-25,219],[12,18,233]),('core_rear_joint',core0,core,[-18,20,246],[18,80,261]),('lower_face',core0,core,[-70,-80,219],[70,20,246.95]),('front_face',core0,core,[-70,-80,219],[70,-9.05,280]),('rear_joint',rear0,rear,[-18,20,246],[18,80,261])]:
 f=coverage(a,b,lo,hi);r=coverage(b,a,lo,hi);checks.append({'id':label,'bounds_mm':[lo,hi],'old_to_new':f,'new_to_old':r,'passed_surface_area_tolerance_1e_7_mm2':max(f['uncovered_area_mm2'],r['uncovered_area_mm2'])<=1e-7});print(label,checks[-1]['passed_surface_area_tolerance_1e_7_mm2'],f['uncovered_area_mm2'],r['uncovered_area_mm2'],flush=True)
def section(m,y):
 q=m.section(plane_origin=[0,y,0],plane_normal=[0,1,0]);assert q is not None
 cells=list(polygonize(unary_union([LineString(np.asarray(x)[:,[0,2]])for x in q.discrete])))
 pts=np.array([[p.representative_point().x,y,p.representative_point().y]for p in cells]);inside=m.contains(pts)
 return unary_union([p for p,b in zip(cells,inside)if b])
s0=section(core0,1.6005);s1=section(core,1.6005);magnet=[]
for radius in [1.0,1.05,1.2]:
 disk=Point(18,250.5).buffer(radius,quad_segs=96);a=s0.intersection(disk);b=s1.intersection(disk);magnet.append({'magnet_or_pocket_radius_mm':radius,'plane_Y_mm':1.6005,'prior_backing_area_mm2':a.area,'new_backing_area_mm2':b.area,'support_change_mm2':a.symmetric_difference(b).area,'full_disk_area_mm2':disk.area})
assert all(sha(B/r['path'])==r['sha256']for r in src)
r={'scope':'Actual triangle set equality plus coplanar polygon coverage for protected regions, avoiding known unstable global 3D coincident subtraction. Actual magnet backing section is measured separately.','sources':src,'surface_checks':checks,'right_magnet_backing_sections':magnet,'limits':['Rounded1e-8mm triangle keys; unmatched clipped triangles require <=1e-6mm coplanarity and1e-7mm2 total missing-area tolerance.','The whole artistic Head surface is changed only within the bound high hair-root region; no global identity assertion.','Backing area is geometry only, not adhesive force, peel safety or resin/torque qualification.']};(P/'protected-surfaces-author.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps(magnet,indent=2),flush=True)

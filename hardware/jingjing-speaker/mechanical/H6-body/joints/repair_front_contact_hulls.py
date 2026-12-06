"""Author bounded positive-thickness cutters from actual local arm contacts.
Each convex hull is limited to one millimetric contact island, never whole arm.
"""
from pathlib import Path
import json,hashlib,datetime,itertools
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];sources=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
front=load(D/'joints/output/H6_front_dressed_arm_service.stl');basepath=D/'arm-joints/output/H6_front_torso_arm_mount.stl';base=load(basepath);bm=trimesh.load_mesh(basepath,process=True)
rows=[];cutters=[];skipped=[]
for side,sgn in [('Left',-1),('Right',1)]:
 arm=load(D/'skin/output/parts'/('H6_'+side+'_arm_with_shoulder_fragment.stl'))
 for t in np.round(np.arange(0,1.30001,.025),6):
  hit=front^arm.translate([sgn*t,0,0])
  for island in hit.decompose():
   iv=abs(island.volume())
   if iv<1e-6:
    if iv>1e-12:skipped.append({'side':side,'offset_mm':float(t),'volume_mm3':iv,'reason':'Sub-micro-volume boundary retained, not removed.'})
    continue
   z=island.to_mesh64();verts=np.asarray(z.vert_properties)[:,:3];selected=None;attempts=[]
   for eps in [.005,.002,.001]:
    cutter=island.minkowski_sum(mf.Manifold.cube([2*eps]*3).translate([-eps]*3));contact=base^cutter;v=abs(contact.volume());allowed=v<1e-7;bb=None;depth=0.
    if not allowed:
     z=contact.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=True);bb=m.bounds
     pts0=np.r_[m.vertices,m.triangles_center,[m.center_mass]];_,dist,_=trimesh.proximity.closest_point(bm,pts0);depth=float(max(dist))
     region=(np.array([-25.5,5.0,215.8]),np.array([-24.4,5.8,216.6]))if side=='Left'else(np.array([24.7,-3.,213.4]),np.array([26.2,-.7,215.5]))
     bounded=np.all(bb[0]>=region[0]-.006)and np.all(bb[1]<=region[1]+.006)
     if bounded and depth<=(.08 if side=='Left'else .05):
      # Keep the added positive thickness inside the explicitly authorized region.
      cutter=cutter^mf.Manifold.cube((region[1]-region[0]).tolist()).translate(region[0].tolist())
      contact=base^cutter;v=abs(contact.volume());bb=np.array(contact.bounding_box()).reshape(2,3)
      allowed=np.all(bb[0]>=region[0]-1e-9)and np.all(bb[1]<=region[1]+1e-9)
     else:allowed=False
    attempts.append({'epsilon_mm':eps,'base_cut_mm3':v,'base_bounds_mm':bb.tolist()if bb is not None else None,'max_sampled_base_depth_mm':depth,'authorized':bool(allowed)})
    if allowed:selected=cutter;break
   if selected is None:
    assert iv<.001,('Contact cannot be cleared within authorized protection',side,float(t),iv,attempts)
    skipped.append({'side':side,'offset_mm':float(t),'volume_mm3':iv,'reason':'Original decorative-edge contact outside authorized relief; entire bounded island retained.','attempts':attempts});continue
   cutters.append(selected);rows.append({'side':side,'offset_mm':float(t),'source_intersection_mm3':iv,'source_bounds_mm':list(island.bounding_box()),'attempts':attempts,'selected_cutter_bounds_mm':list(selected.bounding_box())})
 print(side,'small cutters',len(cutters),flush=True)
negative=mf.Manifold.batch_boolean(cutters,mf.OpType.Add);out=front-negative;z=out.to_mesh64();p=D/'joints/construction/H6_front_contact_hulls_trial.stl'
trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False).export(p,file_type='stl_ascii');r=trimesh.load_mesh(p,process=True);components=r.split(only_watertight=False)
report={'status':'AUTHOR_LOCAL_CONTACT_HULL_REPAIR_TRIAL','sources':sources,'cutters':rows,'retained_contacts':skipped,'removed_mm3':abs((front^negative).volume()),'base_missing_before_mm3':abs((base-front).volume()),'base_missing_after_mm3':abs((base-out).volume()),'output':{'path':p.relative_to(B).as_posix(),'sha256':sha(p),'volume_mm3':float(r.volume),'faces':len(r.faces),'closed':bool(r.is_volume),'components':len(components),'component_data':[{'volume_mm3':float(q.volume),'faces':len(q.faces),'closed':bool(q.is_volume),'bounds_mm':q.bounds.tolist()}for q in components]},'limits':['Each convex negative encloses only a real local contact island plus stated0.001..0.005mm thickness, not a whole-body convex sweep.','Original-base material removal is explicitly authorized only within recorded nonfunctional shoulder regions: left0.08mm/right0.05mm maximum sampled depth.','All sampled motions and actual functional interfaces require independent hardware recheck.'],'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(D/'evidence/front-contact-hulls-author-trial.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print({k:v for k,v in report['output'].items()if k!='component_data'},flush=True)

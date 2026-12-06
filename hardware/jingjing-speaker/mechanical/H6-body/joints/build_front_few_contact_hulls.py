"""Author few analytic local hull cutters; retain measured old-base changes."""
from pathlib import Path
import json,hashlib,datetime,itertools
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];sources=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1
 return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
fp=D/'joints/construction/H6_front_simple_sleeve_relief.stl';front=load(fp);bp=D/'arm-joints/output/H6_front_torso_arm_mount.stl';base=load(bp);bm=trimesh.load_mesh(bp,process=True);groups={};skipped=[]
for side,sgn in [('Left',-1),('Right',1)]:
 arm=load(D/'skin/output/parts'/('H6_'+side+'_arm_with_shoulder_fragment.stl'))
 for t in np.round(np.arange(0,1.3001,.025),6):
  hit=front^arm.translate([sgn*t,0,0])
  for q in hit.decompose():
   volume=abs(q.volume())
   if volume<1e-6:continue
   bb=np.array(q.bounding_box()).reshape(2,3);c=bb.mean(0)
   if side=='Left'and c[1]<0:
    assert volume<.001;skipped.append({'side':side,'offset_mm':float(t),'volume_mm3':volume,'bounds_mm':bb.tolist(),'reason':'Pre-existing unmodified subthreshold decorative contact outside repair region.'});continue
   # A spatially bounded cell prevents a convex chord from bridging separate
   # curved decorative strips or front/back shoulder regions.
   step=np.array([.75,.75,.5]);a=np.floor(bb[0]/step).astype(int);b=np.floor(bb[1]/step).astype(int)
   for ix,iy,iz in itertools.product(range(a[0],b[0]+1),range(a[1],b[1]+1),range(a[2],b[2]+1)):
    xyz=np.array([ix,iy,iz]);lo=xyz*step;cell=mf.Manifold.cube(step.tolist()).translate(lo.tolist());piece=q^cell
    if abs(piece.volume())<1e-8:continue
    key=side+'_'+str(ix)+'_'+str(iy)+'_'+str(iz)
    z=piece.to_mesh64();groups.setdefault(key,[]).append(np.asarray(z.vert_properties)[:,:3])
 print(side,len(groups),'groups',flush=True)
rows=[];cutters=[]
for key,allpts in groups.items():
 pts=np.unique(np.concatenate(allpts),axis=0);eps=.002
 # Tiny positive thickness of local convex shape; no whole-arm hull.
 pts=(pts[:,None,:]+np.array(list(itertools.product([-eps,eps],repeat=3)))[None,:,:]).reshape(-1,3)
 cutter=mf.Manifold.hull_points(pts);contact=base^cutter;vol=abs(contact.volume());depth=0.;bb=None
 if vol>1e-8:
  z=contact.to_mesh64();m=trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=True);bb=m.bounds.tolist();_,dd,_=trimesh.proximity.closest_point(bm,np.r_[m.vertices,m.triangles_center,[m.center_mass]]);depth=float(max(dd))
 row={'key':key,'cutter_bounds':list(cutter.bounding_box()),'front_removed_mm3':abs((cutter^front).volume()),'base_cut_mm3':vol,'max_sampled_base_depth_mm':depth,'base_bounds':bb};rows.append(row);print(row,flush=True)
 # Diagnostic candidate only; caller must compare each explicit bounded relief authorization.
 cutters.append(cutter)
out=front-mf.Manifold.batch_boolean(cutters,mf.OpType.Add);z=out.to_mesh64();p=D/'joints/construction/H6_front_few_contact_hulls_trial.stl';trimesh.Trimesh(np.asarray(z.vert_properties)[:,:3],np.asarray(z.tri_verts),process=False).export(p,file_type='stl_ascii');m=trimesh.load_mesh(p,process=True);parts=m.split(only_watertight=False)
r={'status':'AUTHOR_ANALYTIC_HULL_DIAGNOSTIC_NOT_RELEASE','sources':sources,'local_cutters':rows,'retained_contacts':skipped,'output':{'path':p.relative_to(B).as_posix(),'sha256':sha(p),'closed':bool(m.is_volume),'components':len(parts),'faces':len(m.faces),'volume_mm3':float(m.volume),'part_data':[{'faces':len(q.faces),'closed':bool(q.is_volume),'volume_mm3':float(q.volume)}for q in parts]},'base_missing_mm3':abs((base-out).volume()),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(D/'evidence/front-few-contact-hulls-author-trial.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(r['output'],flush=True)

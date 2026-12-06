from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
O=R/'output/parts';H6=R.parent
paths=[H6/'joints/output/H6_torso_front_with_neck_keys.stl',H6/'joints/output/H6_torso_rear_service_slot.stl',O/'H6_skirt_leg_installation_clearance.stl'];obs=mf.Manifold.batch_boolean([mm(trimesh.load_mesh(p))for p in paths],mf.OpType.Add)
def capsule(a,b,r):
 dv=b-a;l=np.linalg.norm(dv);rot=trimesh.geometry.align_vectors([0,0,1],dv/l);return mf.Manifold.cylinder(l,r,r,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,16).translate(a)+mf.Manifold.sphere(r,16).translate(b)
report=[]
for name in ['H6_head_backhair_clearance','H6_front_bangs_clearance']:
 src=trimesh.load_mesh(O/(name+'.stl'));parts=sorted(src.split(only_watertight=False),key=lambda m:m.volume,reverse=True);main=mm(parts[0]);links=[];unattached=[]
 for i,part in enumerate(parts[1:],1):
  if part.volume<.03:
   part.export(R/'construction'/f'{name}_microfragment_{i}.stl');unattached.append({'index':i,'volume_mm3':float(part.volume),'disposition':'Unprintable sub-.03mm3 boundary remnant retained as construction/paint detail, excluded from physical solid'});continue
  mainmesh=tr(main);dist,ix=cKDTree(mainmesh.vertices).query(part.vertices,k=6);pairs=np.dstack(np.meshgrid(np.arange(len(part.vertices)),np.arange(6),indexing='ij')).reshape(-1,2);order=np.argsort(dist.ravel());chosen=None
  for index in order[:150]:
   aind,kind=pairs[index];a=part.vertices[aind];b=mainmesh.vertices[ix[aind,kind]]
   if np.linalg.norm(a-b)>4:break
   bridge=capsule(a,b,.55)
   if (bridge^obs).volume()<.0001:
    chosen=(bridge,a,b);break
  if chosen:
   bridge,a,b=chosen;main=main+mm(part)+bridge;links.append({'fragment':i,'volume_mm3':float(part.volume),'bridge_endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':.55,'obstacle_intersection_mm3':float((bridge^obs).volume())})
  else:
   part.export(R/'construction'/f'{name}_unattached_{i}.stl');unattached.append({'index':i,'volume_mm3':float(part.volume),'disposition':'No safe 1.1mm bridge found; explicit unfinished physical fragment'})
 p=O/(name+'_connected.stl');m=tr(main);m.export(p);rd=trimesh.load_mesh(p);report.append({'source':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(rd.volume),'center_mass_mm':rd.center_mass.tolist(),'closed':bool(rd.is_volume),'components':len(rd.split(only_watertight=False)),'bridges':links,'unattached':unattached});print(json.dumps(report[-1]),flush=True)
(E/'head-fragment-reconnection.json').write_text(json.dumps(report,indent=2))

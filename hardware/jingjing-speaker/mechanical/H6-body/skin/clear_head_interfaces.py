from geometry_core import *
from triangle_prism_trial import tr
import shutil
O=R/'output/parts';H6=R.parent;his=R/'construction/history/head-before-service-clearance';his.mkdir(parents=True,exist_ok=True)
def read(p):return mm(trimesh.load_mesh(p))
def expand(q,t=.1):return mf.Manifold.batch_boolean([q]+[q.translate(tuple(t*s if i==axis else 0 for i in range(3)))for axis in range(3)for s in[-1,1]],mf.OpType.Add)
paths=[H6/'joints/output/H6_torso_front_with_neck_keys.stl',H6/'joints/output/H6_torso_rear_service_slot.stl',O/'H6_skirt_leg_installation_clearance.stl'];obstacles=mf.Manifold.batch_boolean([expand(read(p))for p in paths],mf.OpType.Add)
hp=O/'H6_head_backhair_rightlock.stl';fp=O/'H6_front_bangs_leftlock.stl'
for p in [hp,fp]:
 if not(his/p.name).exists():shutil.copy2(p,his/p.name)
head=read(hp);front=read(fp);head2=head-obstacles;front2=front-expand(head2)-obstacles;rows=[]
for p,q,old in [(O/'H6_head_backhair_clearance.stl',head2,head),(O/'H6_front_bangs_clearance.stl',front2,front)]:
 m=tr(q);m.export(p);r=trimesh.load_mesh(p);rows.append({'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(r.volume),'center_mass_mm':r.center_mass.tolist(),'removed_volume_mm3':float(old.volume()-q.volume()),'closed':bool(r.is_volume),'components':[{'volume_mm3':float(x.volume),'closed':bool(x.is_volume)}for x in r.split(only_watertight=False)]})
(E/'head-interface-clearance.json').write_text(json.dumps({'status':'LOCAL_STATIC_CLEARANCE_REPAIR_PENDING_HEAD_FIRST_SERVICE','parts':rows,'obstacles':[{'path':str(p),'sha256':sha(p)}for p in paths],'nominal_axis_clearance_mm':.1,'head_front_overlap_mm3':float((head2^front2).volume()),'service':'Head must be removable before rear service; retention and swept path pending.'},indent=2));print(json.dumps(rows,indent=2),flush=True)

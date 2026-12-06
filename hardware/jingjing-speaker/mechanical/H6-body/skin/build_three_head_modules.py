"""Three real service modules: painted head/rear hair, bang/left lock, right lock."""
from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
O=R/'output/parts';P=R/'construction/hair-united';Q=R/'construction/triangle-prisms';H6=R.parent;records=[];links=[]
def read(p):return mm(trimesh.load_mesh(p))
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
def cy(r,y0,y1,x,z):return mf.Manifold.cylinder(y1-y0,r,r,48).rotate((-90,0,0)).translate((x,y0,z))
def link(q,m,label,r=.65):
 base=tr(q);ds,ix=cKDTree(base.vertices).query(m.vertices);k=int(ds.argmin());a=m.vertices[k];b=base.vertices[ix[k]];dv=b-a;l=np.linalg.norm(dv)
 if l<1e-5:dv=np.array([0,0,1.]);l=1e-5
 rot=trimesh.geometry.align_vectors([0,0,1],dv/l);bridge=mf.Manifold.cylinder(l,r,r,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,16).translate(a)+mf.Manifold.sphere(r,16).translate(b);links.append({'label':label,'gap_mm':float(l),'endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':r});return q+mm(m)+bridge
def positives(q,label):
 pieces=sorted(q.decompose(),key=lambda p:p.volume(),reverse=True);out=[];micro=[]
 for i,p in enumerate(pieces):
  if p.volume()>.05:out.append(p)
  else:micro.append({'component':i,'signed_volume_mm3':float(p.volume())})
 return out,micro
def save(name,q,role):
 p=O/(name+'.stl');m=tr(q);m.export(p);rd=trimesh.load_mesh(p);row={'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(rd.volume),'center_mass_mm':rd.center_mass.tolist(),'bounds_mm':rd.bounds.tolist(),'closed':bool(rd.is_volume),'connected_components':len(rd.split(only_watertight=False)),'role':role};records.append(row);print(name,row['connected_components'],row['volume_mm3'],flush=True)
head=read(O/'H6_face_neck_core.stl')+read(P/'hair_component_00.stl')+box([-6,-5,232],[6,7,250])
for i in [5,6,7,8]:head=link(head,trimesh.load_mesh(P/f'hair_component_{i:02d}.stl'),f'rear_curl_{i}')
# Remove genuinely hidden source layers from the filled body envelope, not just
# from its shell wall. Preserve the original visible outside surfaces.
filled=read(H/'output/H5_torso_outer_solid_construction.stl')+read(H/'output/H5_skirt_outer_solid_construction.stl');filled=mf.Manifold.batch_boolean([filled]+[filled.translate((dx,dy,0))for dx,dy in[(.15,0),(-.15,0),(0,.15),(0,-.15)]],mf.OpType.Add);filled=filled^box([-100,-100,0],[100,100,219.85]);hidden_removed=float((head^filled).volume());head=head-filled
hp,micro=positives(head,'head');head=hp[0];unfixed=[]
for i,part in enumerate(hp[1:],1):
 if part.volume()>1:
  pm=tr(part);candidate=link(head,pm,f'head_after_hidden_crop_{i}',.55)
  if (candidate^filled).volume()<.001:head=candidate
  else:
   fp=R/'construction'/f'head_hidden_crop_unfixed_{i}.stl';tr(part).export(fp);unfixed.append({'path':str(fp.relative_to(R)),'volume_mm3':float(part.volume()),'reason':'Hidden source remnant intersects filled body along proposed bridge; not silently included as free floating print part.'})
# Collar belongs to the removable head. It is an actual shell around the neck.
collar=read(R/'construction/cloth-regions/H6_collar_layer_for_head_raw.stl');head=head+collar+read(Q/'Head_component003.stl')
front=read(P/'hair_component_01.stl');front=link(front,trimesh.load_mesh(P/'hair_component_03.stl'),'left_front_curl');front=front+read(Q/'Head_component001.stl')+read(Q/'Head_component002.stl')
right=read(P/'hair_component_02.stl');right=link(right,trimesh.load_mesh(P/'hair_component_04.stl'),'right_front_curl')
connections=[]
for x in [-12,12]:
 front=front+cy(1,-17,-8.2,x,260);head=head-cy(1.15,-15.5,-7.8,x,260);connections.append({'module':'bang_left','axis_origin_mm':[x,-15.5,260],'axis':[0,1,0],'peg_diameter_mm':2,'bore_diameter_mm':2.3,'peg_Y_mm':[-17,-8.2],'bore_Y_mm':[-15.5,-7.8]})
for z in [248,253]:
 right=right+cy(.9,-1.5,4.8,18,z);head=head-cy(1.05,-1.8,5.1,18,z);connections.append({'module':'right_lock','axis_origin_mm':[18,-1.8,z],'axis':[0,1,0],'peg_diameter_mm':1.8,'bore_diameter_mm':2.1,'peg_Y_mm':[-1.5,4.8],'bore_Y_mm':[-1.8,5.1]})
negative=read(H6/'joints/construction/H6_head_neck_lock_negative.stl');head=head-negative
# Clear actual coated shoulder-body bodies as well as intentional service gaps.
for shell in [H6/'joints/output/H6_torso_front_with_neck_lock.stl',H6/'joints/output/H6_torso_rear_lock_service_slot.stl']:
 obs=read(shell);head=head-obs;front=front-obs;right=right-obs
head_exp=mf.Manifold.batch_boolean([head]+[head.translate(tuple(.1*s if k==a else 0 for k in range(3)))for a in range(3)for s in[-1,1]],mf.OpType.Add);front=front-head_exp;right=right-head_exp
front_exp=mf.Manifold.batch_boolean([front]+[front.translate(tuple(.1*s if k==a else 0 for k in range(3)))for a in range(3)for s in[-1,1]],mf.OpType.Add);right=right-front_exp
for name,q,role in [('H6_head_rearhair_module',head,'primary removable head with M2 neck lock'),('H6_bang_leftlock_module',front,'removable front cap with positioning pegs; retention magnet pockets pending'),('H6_right_frontlock_module',right,'removable right lock with positioning pegs; retention magnet pockets pending')]:save(name,q,role)
(E/'three-head-module-construction.json').write_text(json.dumps({'status':'ACTUAL_THREE_MODULES_PENDING_RETENTION_AND_SERVICE_REVIEW','parts':records,'hidden_filled_body_removed_mm3':hidden_removed,'neck_negative_sha256':sha(H6/'joints/construction/H6_head_neck_lock_negative.stl'),'internal_neck_face_bridge_bounds_mm':[[-6,-5,232],[6,7,250]],'positioning_connections':connections,'links':links,'micro_boundary_records':micro,'explicit_unfixed_fragments':unfixed,'sequence':['remove bang/left lock toward-Y','remove right front lock toward-Y','remove neck M2 along-Y then lift primary head+rear hair along+Z','after head removal open rear shell/cover']},indent=2))

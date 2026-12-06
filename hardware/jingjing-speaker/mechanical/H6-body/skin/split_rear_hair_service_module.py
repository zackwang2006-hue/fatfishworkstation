from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
O=R/'output/parts';P=R/'construction/hair-united';H6=R.parent;links=[]
def read(p):return mm(trimesh.load_mesh(p))
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
def cy(r,y0,y1,x,z):return mf.Manifold.cylinder(y1-y0,r,r,48).rotate((-90,0,0)).translate((x,y0,z))
def connect(q,part,label,r=.65):
 base=tr(q);m=tr(part);ds,ix=cKDTree(base.vertices).query(m.vertices);k=int(ds.argmin());a=m.vertices[k];b=base.vertices[ix[k]];v=b-a;l=np.linalg.norm(v);rot=trimesh.geometry.align_vectors([0,0,1],v/l)if l>1e-7 else np.eye(4);bridge=mf.Manifold.cylinder(max(l,.00001),r,r,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,16).translate(a)+mf.Manifold.sphere(r,16).translate(b);links.append({'label':label,'endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':r,'gap_mm':float(l)});return q+part+bridge
core=read(O/'H6_face_neck_core.stl')+box([-6,-5,232],[6,7,250])+read(R/'construction/cloth-regions/H6_collar_layer_for_head_raw.stl')
ps=sorted(core.decompose(),key=lambda q:q.volume(),reverse=True);core=ps[0];small=[]
for i,q in enumerate(ps[1:],1):
 if q.volume()>.05:core=connect(core,q,f'collar_root_{i}',.55)
 else:small.append({'component':i,'signed_volume_mm3':float(q.volume()),'disposition':'construction microvoid/boundary remnant'})
for x in[-12,12]:core=core-cy(1.15,-15.5,-7.8,x,260)
for z in[248,253]:core=core-cy(1.05,-1.8,5.1,18,z)
core=core+cy(2.5,-19.75,-15.8,0,264)+cy(1.75,.3,2.2,18,250.5)
core=core-cy(1.7,-19.77,-18.45,0,264)-cy(1.2,.28,1.6,18,250.5)-read(H6/'joints/construction/H6_head_neck_lock_negative.stl')
cp=O/'H6_face_neck_service_core.stl';tr(core).export(cp);print('CORE_READY',flush=True)
rear=read(P/'hair_component_00.stl')
for i in[5,6,7,8]:rear=connect(rear,read(P/f'hair_component_{i:02d}.stl'),f'rear_curl_{i}')
rear=connect(rear,read(R/'construction/triangle-prisms/Head_component003.stl'),'right_head_bow',.6)
# True relative motion: rear module moves+Y, stationary anatomy appears-Y.
obstacles=[read(H/'output/H5_torso_outer_solid_construction.stl'),read(H/'output/H5_skirt_outer_solid_construction.stl'),core]
obstacles += [read(O/f'H6_{side}_sleeve_arm_connected_candidate.stl')for side in['Left','Right']]
obs=mf.Manifold.batch_boolean(obstacles,mf.OpType.Add).simplify(.02);print('OBS_READY',flush=True)
obs=mf.Manifold.batch_boolean([obs]+[obs.translate((dx,dy,dz))for dx,dy,dz in[(.08,0,0),(-.08,0,0),(0,.08,0),(0,0,.08),(0,0,-.08)]],mf.OpType.Add)
sweep=mf.Manifold.batch_boolean([obs.translate((0,float(y),0))for y in np.arange(-35,.01,.5)],mf.OpType.Add);print('SWEEP_READY',flush=True);raw=rear;rear=rear-sweep
pieces=sorted(rear.decompose(),key=lambda q:q.volume(),reverse=True);main=pieces[0];frags=[];C=R/'construction/rear-hair-service-fragments';C.mkdir(parents=True,exist_ok=True)
for i,q in enumerate(pieces[1:],1):
 p=C/f'fragment_{i:02d}.stl';tr(q).export(p);frags.append({'path':str(p.relative_to(R)),'signed_volume_mm3':float(q.volume()),'disposition':'not silently merged; positive pieces need independent root or painting classification'})
rp=O/'H6_rear_hair_service_candidate.stl';tr(main).export(rp);report={'status':'FOUR_MODULE_ARCHITECTURE_REAR_WITHDRAWAL_CONSTRUCTION','core':{'path':str(cp.relative_to(R)),'sha256':sha(cp),'volume_mm3':float(core.volume())},'rear':{'path':str(rp.relative_to(R)),'sha256':sha(rp),'volume_mm3':float(main.volume())},'removed_rear_for_actual_relative_motion_mm3':float(raw.volume()-rear.volume()),'relative_cut_sweep_Y_mm':[-35,0],'step_mm':.5,'obstacle_simplification_max_deviation_mm':.02,'axis_allowance_mm':.08,'fragments':frags,'source_neck_negative_sha256':sha(H6/'joints/construction/H6_head_neck_lock_negative.stl'),'links':links,'limits':['Rear hair holder/paired screw/dowels pending root CAD.','Visible contour review required after hidden overlap material removal; do not equate valid mesh with printable or approved shape.']};(E/'rear-hair-service-split.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)

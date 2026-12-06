"""Hidden skirt relief for frozen arms and their true lateral installation path."""
from pathlib import Path
import json,hashlib,shutil,argparse,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];C=R/'joints/construction/skirt-hand';C.mkdir(parents=True,exist_ok=True)
O=R/'joints/output';E=R/'evidence'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--left-arm');parser.add_argument('--right-arm');args=parser.parse_args()
existing=O/'H6_skirt_hand_service_clearance.stl'
if existing.exists():
 hist=R/'history'/('skirt-hand-'+sha(existing)[:12]);hist.mkdir(exist_ok=True)
 for p in [existing,E/'skirt-hand-service-clearance.json',Path(__file__)]:
  if p.exists()and not(hist/p.name).exists():shutil.copy2(p,hist/p.name)
 if not(hist/'construction').exists():shutil.copytree(C,hist/'construction')
def load(p):
 t=trimesh.load_mesh(p,process=True);assert t.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(t.vertices,np.float32),np.asarray(t.faces,np.uint32))),t
def export(p,q):
 assert q.status()==mf.Error.NoError
 a=q.to_mesh();t=trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=True);t.export(p)
 u=trimesh.load_mesh(p,process=True)
 return {'path':p.relative_to(H).as_posix(),'sha256':sha(p),'closed':bool(u.is_volume),'components':len(u.split(only_watertight=False)),'volume_mm3':float(u.volume),'com_mm':u.center_mass.tolist(),'bounds_mm':u.bounds.tolist()}
p=R/'skin/output/parts/H6_skirt_art_integrated_candidate.stl'
assert sha(p)=='b005fcae7c18dc2c6a622d8de5df727c4c3dd56770256c65731fbd207ad84c74'
base,bmesh=load(p);sources=[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}];arms=[];cuts=[];operations=[]
for side,sg in [('Left',-1),('Right',1)]:
 supplied=args.left_arm if side=='Left'else args.right_arm
 p=(R/supplied).resolve()if supplied else R/'arm-joints/output'/f'H6_{side}_arm_two_key_M2.stl'
 assert p.resolve().is_relative_to(R.resolve()),p
 arm,amesh=load(p);arms.append((side,sg,arm));sources.append({'path':p.relative_to(H.resolve()if p.is_absolute()else H).as_posix(),'sha256':sha(p)})
 # The skirt ends atZ164.4; clipping above it saves unrelated shoulder work.
 local=arm^mf.Manifold.cube([200,200,166]).translate([-100,-100,0])
 reduced=local.simplify(.01)
 # Minkowski sum with the small box is a continuous straight withdrawal
 # envelope, not just union of sampled positions. .25mm axis-aligned allowance
 # surrounds the0..16mm declared lateral path; true unchanged arms are checked.
 box=mf.Manifold.cube([16.5,.5,.5]).translate([-.25 if sg>0 else -16.25,-.25,-.25])
 print('BUILDING_CONTINUOUS_HAND_SWEEP',side,local.num_tri(),reduced.num_tri(),flush=True)
 cutter=reduced.minkowski_sum(box)
 row=export(C/f'H6_{side}_hand_lateral_clearance_negative.stl',cutter)
 cuts.append(cutter);operations.append({'side':side,'exit_axis':[sg,0,0],'travel_mm':[0,16],'axis_aligned_allowance_mm':.25,'cutter_simplification_tolerance_mm':.01,'source_local_triangles':local.num_tri(),'cutter_source_triangles':reduced.num_tri(),'cutter':row,'original_rest_intersection_mm3':abs((base^arm).volume()),'cut_volume_inside_original_skirt_mm3':abs((base^cutter).volume())})
new=base-mf.Manifold.batch_boolean(cuts,mf.OpType.Add)
raw=export(C/'H6_skirt_after_hand_relief_raw.stl',new)
pieces=sorted(new.decompose(),key=lambda q:abs(q.volume()),reverse=True);fragments=[]
for i,q in enumerate(pieces[1:],1):fragments.append(export(C/f'H6_skirt_hand_relief_fragment_{i:02}.stl',q))
# The input itself carries five tiny boundary residuals after float mesh
# conversion, unchanged by this cut. Preserve every fragment, then retain only
# the actual already-watertight connected output surface. No surface repair,
# smoothing or arbitrary removal of positive physical pieces is allowed.
source_components=sorted(base.decompose(),key=lambda q:abs(q.volume()),reverse=True)
assert len(pieces)==len(source_components)
assert all(abs(q.volume())<.002 for q in pieces[1:])
assert np.allclose([q.volume()for q in pieces[1:]],[q.volume()for q in source_components[1:]],atol=1e-10)
rawmesh=trimesh.load_mesh(C/'H6_skirt_after_hand_relief_raw.stl',process=True)
meshparts=sorted(rawmesh.split(only_watertight=False),key=lambda q:abs(q.volume),reverse=True)
assert meshparts[0].is_volume
assert all(abs(q.volume)<.002 for q in meshparts[1:])
finalpath=O/'H6_skirt_hand_service_clearance.stl';meshparts[0].export(finalpath)
new,finalmesh=load(finalpath)
part={'path':finalpath.relative_to(H).as_posix(),'sha256':sha(finalpath),'closed':bool(finalmesh.is_volume),'components':len(finalmesh.split(only_watertight=False)),'volume_mm3':float(finalmesh.volume),'com_mm':finalmesh.center_mass.tolist(),'bounds_mm':finalmesh.bounds.tolist()}
assert part['closed']and part['components']==1,part
samples=[]
for side,sg,arm in arms:
 vals=[{'distance_mm':float(t),'intersection_mm3':abs((new^arm.translate([sg*float(t),0,0])).volume())}for t in np.arange(0,16.001,.25)]
 samples.append({'side':side,'exit_axis':[sg,0,0],'samples':vals,'max_intersection_mm3':max(v['intersection_mm3']for v in vals)})
rep={'status':'LOCAL_SKIRT_HAND_SERVICE_PASS'if max(x['max_intersection_mm3']for x in samples)<.01 else'LOCAL_SKIRT_HAND_SERVICE_FAIL','sources':sources,'source_files_stable':all(sha(H/x['path'])==x['sha256']for x in sources),'part':part,'operations':operations,'fragments':fragments,'source_component_volumes_mm3':[q.volume()for q in source_components],'residual_handling':'Five pre-existing input float-mesh boundary remnants, all abs<0.002mm3, remain archived. Final STL is the unchanged watertight main surface from raw output; zero-area disconnected facets are not delivered as physical pieces. No smoothing/remeshing.','removed_volume_mm3':abs((base-new).volume()),'added_material_mm3':abs((new-base).volume()),'local_service_checks':samples,'limits':['Intended change is hidden skirt relief; actual arms/shoulder keys/screw interfaces remain byte-identical. Numerical boundary cleanup is separately quantified.','This is clearance from a simplified cutter plus actual-arm sampled recheck, not exact continuous clearance certification.','Retained original skirt cavity/leg ports except explicitly archived tiny numerical boundaries; final full static, airways and service sequence require independent review.','Print tolerance, local wall strength and appearance of relieved skirt need final review and physical qualification.']}
(E/'skirt-hand-service-clearance.json').write_text(json.dumps(rep,indent=2),encoding='utf8')
print(json.dumps({'status':rep['status'],'part':part,'removed_volume_mm3':rep['removed_volume_mm3'],'max_collision_mm3':max(x['max_intersection_mm3']for x in samples),'sources_stable':rep['source_files_stable']}),flush=True)

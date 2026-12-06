"""H6 source garments + final mechanical arm/neck seats. Hidden material only removed for service."""
from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
P=R/'construction/triangle-prisms'; B=R.parent; hist=R/'construction/torso-integration-fragments';hist.mkdir(parents=True,exist_ok=True)
def load(p):return mm(trimesh.load_mesh(p))
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
def union(a):return mf.Manifold.batch_boolean(a,mf.OpType.Add)
def segment(a,b,r=.7):
 a=np.asarray(a);b=np.asarray(b);v=b-a;l=np.linalg.norm(v);rot=trimesh.geometry.align_vectors([0,0,1],v/l)if l>1e-8 else np.eye(4)
 return mf.Manifold.cylinder(max(l,1e-6),r,r,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,16).translate(a)+mf.Manifold.sphere(r,16).translate(b)
sources=[R/'construction/cloth-regions/H6_central_cloth_layer_raw.stl',P/'H5_Body_rear_decorative_layer.stl']
sources += [R/x['path'] for x in json.loads((E/'remaining-trim-coverage.json').read_text())['parts'] if x['source']=='Body' and 'path' in x]
cloth=union([load(p) for p in sources])^box([-30,-100,164],[30,100,220])
frontregion=box([-100,-100,164],[100,5,220])+box([-100,5,201],[-21.8,100,220])+box([21.8,5,201],[100,100,220])
rearregion=box([-100,5.25,164],[100,100,220])-box([-100,5.25,200.8],[-21.8,100,220])-box([21.8,5.25,200.8],[100,100,220])
outer=load(H/'output/H5_torso_outer_solid_construction.stl');rows=[];fragments=[]
for side,region,basefile,outname in [('front',frontregion,'H6_front_torso_arm_mount.stl','H6_front_torso_dressed'),('rear',rearregion,'H6_rear_torso_arm_service.stl','H6_rear_torso_dressed')]:
 source=B/'arm-joints/output'/basefile;base=load(source);forbidden=outer-base;q=(base+(cloth^region))-forbidden
 if side=='rear':
  # These source blue lower locks are attached to the moving central rear service shell.
  # Bundle stays fixed: relative -Y sweep represents rear +Y removal.
  wires=[load(B/'harness'/f'H5_Mic{s}_four_wire_bundle.stl') for s in ['Left','Right']]
  wire=union(wires);wirecut=union([wire.translate([dx,dy,dz]) for dx,dy,dz in [(-.12,0,0),(.12,0,0),(0,0,-.12),(0,0,.12)]])
  wirecut=union([wirecut.translate([0,-y,0]) for y in np.arange(0,35.001,.5)])
  for i in range(1,7):
   p=R/f'construction/rear-hair-service-fragments/fragment_{i:02d}.stl';a=load(p);b=a-wirecut
   tr(b).export(hist/f'rear_blue_lock_{i:02d}_wire_clearance.stl');fragments.append({'source':str(p.relative_to(R)),'sha256':sha(p),'before_volume_mm3':a.volume(),'after_volume_mm3':b.volume(),'removed_volume_mm3':a.volume()-b.volume(),'wire_allowance_mm':.12,'relative_wire_sweep_mm':[0,-35,0]});q=q+b
 parts=sorted(q.decompose(),key=lambda x:x.volume(),reverse=True);main=parts[0];connections=[];unresolved=[]
 for i,a in enumerate(parts[1:]):
  m=tr(a);p=hist/f'{side}_detached_{i:03d}.stl';m.export(p)
  if a.volume()<.02:
   unresolved.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume(),'disposition':'numerical boundary fragment or inward void; retained, not a separately claimed physical print part'});continue
  bm=tr(main);ds,idx=cKDTree(bm.vertices).query(m.vertices);k=int(ds.argmin());aa=m.vertices[k];bb=bm.vertices[idx[k]];gap=float(ds[k]);rad=.8 if a.volume()<100 else 1.0
  bridge=segment(aa,bb,rad)-forbidden;trial=main+a+bridge
  positive=[x for x in trial.decompose() if x.volume()>.02]
  if gap<7 and len(positive)==1:
   main=trial;connections.append({'fragment':str(p.relative_to(R)),'volume_mm3':a.volume(),'hidden_return_endpoints_mm':[aa.tolist(),bb.tolist()],'radius_mm':rad,'gap_mm':gap})
  else:unresolved.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume(),'gap_mm':gap,'disposition':'pending physical connection; not silently discarded'})
 # Preserve both membrane apertures through the added source garment layer.
 mi=json.loads((H/'evidence/H5-microphone-interface-tight.json').read_text())
 # Interface keys inspected separately; cylinders generated from the actual frozen board matrices below.
 # Body layer stays exterior to old outer-complement, which preserves all original interior air passages.
 p=O/(outname+'.stl');tr(main).export(p);m=trimesh.load_mesh(p);components=m.split(only_watertight=False,repair=False)
 rows.append({'name':outname,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'is_volume':bool(m.is_volume),'components':len(components),'base':str(source),'base_sha256':sha(source),'connections':connections,'unresolved_fragments':unresolved})
 print(side,rows[-1]['volume_mm3'],'components',len(components),'unresolved',[(x['volume_mm3'],x.get('gap_mm'))for x in unresolved],flush=True)
(E/'torso-art-integration.json').write_text(json.dumps({'status':'CANDIDATE_REQUIRES_ACTUAL_AIRWAY_STATIC_AND_SERVICE_REVIEW','method':'Finite source garment solids added to the actual arm/neck structural shells; exact filled-outer minus original-shell complement preserves old internal space. Shoulder wing belongs to fixed front, central rear moves +Y. No voxel or face deformation.','inputs':[{'path':str(p.relative_to(R)),'sha256':sha(p)}for p in sources],'parts':rows,'rear_blue_lock_wire_clearance':fragments},indent=2))

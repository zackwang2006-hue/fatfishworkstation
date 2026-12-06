"""Remove only inward added artwork at real hardware/service interfaces; preserve base mounts."""
from geometry_core import *
from triangle_prism_trial import tr
from shapely.geometry import Polygon,MultiPolygon
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
B=R.parent;F=R/'construction/dressed-interface-history';F.mkdir(parents=True,exist_ok=True)
def load(p):return mm(trimesh.load_mesh(p))
def union(q):return mf.Manifold.batch_boolean(q,mf.OpType.Add) if q else mf.Manifold()
def expand(q,t=.12):return union([q]+[q.translate([t*s if a==k else 0 for k in range(3)])for a in range(3)for s in [-1,1]])
def sweep(q,axis,extent,step=.5):
 # Continuous swept negative, with .005 mm transverse allocation; never a sparse union.
 a=np.array(axis)*extent;lo=np.minimum(a,0)-.005;hi=np.maximum(a,0)+.005
 return q.simplify(.005).minkowski_sum(mf.Manifold.cube(hi-lo).translate(lo))
def bounds(q):return np.array(q.bounding_box()).reshape(2,3)
def overlaps(a,b):aa=bounds(a);bb=bounds(b);return not(np.any(aa[0]>bb[1])or np.any(aa[1]<bb[0]))
def motion_cut(target,obstacle,axis,extent):
 bb=bounds(target);vec=np.asarray(axis)*extent;lo=bb[0]-np.maximum(vec,0)-.14;hi=bb[1]-np.minimum(vec,0)+.14
 clipped=obstacle^mf.Manifold.cube(hi-lo).translate(lo)
 if clipped.volume()<.00001:return mf.Manifold()
 # Conservative exact projected silhouette, extruded over obstacle axial range
 # plus service travel. Only added hidden garment is cut. Exterior is never voxelized.
 a=int(np.argmax(np.abs(axis)));other=[k for k in range(3)if k!=a];mesh=tr(clipped.simplify(.01));tris=mesh.triangles[:,:,other]
 polys=[Polygon(t)for t in tris if abs((t[1,0]-t[0,0])*(t[2,1]-t[0,1])-(t[1,1]-t[0,1])*(t[2,0]-t[0,0]))>1e-8]
 if not polys:return mf.Manifold()
 silhouette=unary_union(polys).buffer(.14,resolution=8);loops=[]
 for p in (list(silhouette.geoms)if isinstance(silhouette,MultiPolygon)else[silhouette]):
  p=orient(p,sign=1);loops.append(np.asarray(p.exterior.coords)[:-1]);loops.extend(np.asarray(r.coords)[:-1]for r in p.interiors)
 b=mesh.bounds;amin=b[0,a]+min(0,axis[a]*extent)-.14;amax=b[1,a]+max(0,axis[a]*extent)+.14
 q=mf.CrossSection(loops,mf.FillRule.NonZero).extrude(amax-amin);T=np.zeros((3,4));T[other[0],0]=1;T[other[1],1]=1;T[a,2]=1;T[a,3]=amin;return q.transform(T)
def save(q,name,base,source,cuts):
 # Discard only disconnected machined chips <0.2mm3; keep all inward cavity boundary shells.
 comps=q.decompose();keep=[];chips=[]
 for i,a in enumerate(comps):
  if 0<a.volume()<.2:
   p=F/(name+f'_chip_{i}.stl');tr(a).export(p);chips.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume()})
  else:keep.append(a)
 # q minus each positive disconnected chip retains negative cavity shell orientation.
 for a in comps:
  if 0<a.volume()<.2:q=q-a
 p=O/(name+'.stl');tr(q).export(p);m=trimesh.load_mesh(p);r={'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'closed':bool(m.is_volume),'boundary_components':len(m.split(only_watertight=False,repair=False)),'positive_manifold_components':len([c for c in q.decompose()if c.volume()>.001]),'base':str(base),'base_sha256':sha(base),'source':str(source),'source_sha256':sha(source),'cuts':cuts,'machining_chips':chips};print(name,round(m.volume,3),'boundary',r['boundary_components'],flush=True);return q,r
frontbasep=B/'arm-joints/output/H6_front_torso_arm_mount.stl';rearbasep=B/'arm-joints/output/H6_rear_torso_arm_service.stl';frontbase=load(frontbasep);rearbase=load(rearbasep);outer=load(H/'output/H5_torso_outer_solid_construction.stl')
frontsrc=O/'H6_front_torso_dressed_airways.stl';rearsrc=O/'H6_rear_torso_dressed.stl';coversrc=O/'H6_curved_cover_with_waist_decor.stl'
front=load(frontsrc)-(outer-frontbase);rear=load(rearsrc)-(outer-rearbase);cover=load(coversrc);frontadd=front-frontbase;rearadd=rear-rearbase
allobs=[]
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('neck-hardware-report.json','neck-hardware'),('torso-hardware-report.json','torso-hardware')]:
 rp=B/report
 if not rp.exists():continue
 for row in json.loads(rp.read_text())['parts']:
  if row.get('role')=='integrated_shell_construction_feature':continue
  p=B/folder/(row['name']+'.stl')
  if p.exists():allobs.append((p,load(p)))
for side,sign in [('Left',-1),('Right',1)]:
 p=O/f'H6_{side}_arm_dressed_print_candidate.stl';a=load(p);allobs.append((p,a))
for n in ['H6_face_neck_pair_ready','H6_bang_leftlock_pair_ready','H6_right_frontlock_pair_ready','H6_skirt_art_integrated_candidate']:
 p=O/(n+'.stl');allobs.append((p,load(p)))
fc=[];rc=[]
for p,a in allobs:
 if overlaps(frontadd,a) and (frontadd^a).volume()>.0001:
  v=frontadd.volume();frontadd=frontadd-expand(a);fc.append({'part':str(p),'sha256':sha(p),'removed_added_art_mm3':v-frontadd.volume(),'clearance_mm':.12})
 if overlaps(rearadd,a):
  # Central rear shell withdraws +Y after removing cover and head modules.
  moving=motion_cut(rearadd,a,[0,-1,0],35)
  if (rearadd^moving).volume()>.0001:
   v=rearadd.volume();rearadd=rearadd-moving;rc.append({'part':str(p),'sha256':sha(p),'removed_added_art_mm3':v-rearadd.volume(),'relative_sweep_mm':[0,-35,0],'clearance_mm':.12})
 print('processed',p.name,flush=True)
# Long rear hair is removed first, along +Y; clear its moving solid from added body detail.
rh=load(O/'H6_rear_hair_service_candidate.stl');rhs=motion_cut(rearadd,rh,[0,1,0],35)
v=rearadd.volume();rearadd=rearadd-rhs;rc.append({'part':'rear hair +Y removal first','removed_added_art_mm3':v-rearadd.volume()})
front=frontbase+frontadd
# Remove rear additions from the matching fixed-front removal corridor.
v=rearadd.volume();rearadd=rearadd-motion_cut(rearadd,front,[0,-1,0],35);rc.append({'part':'current fixed front','removed_added_art_mm3':v-rearadd.volume()})
rear=rearbase+rearadd
# Cover lifts off before central rear; only remove additions (never base screw seats/duct).
coverbasep=O/'H6_curved_cover_with_hem.stl';coverbase=load(coverbasep);ca=cover-coverbase;cc=[]
for p,a in allobs+[(Path('fixed_front'),front),(Path('central_rear'),rear)]:
 if overlaps(ca,a):
  neg=motion_cut(ca,a,[0,-1,0],35)
  v=ca.volume();ca=ca-neg
  if v-ca.volume()>.0001:cc.append({'part':str(p),'removed_added_art_mm3':v-ca.volume(),'relative_sweep_mm':[0,-35,0]})
# Four real cover screws need head extraction and a straight tool corridor.
for x,z in [(-30,97),(30,97),(-8,158),(8,158)]:
 c=mf.Manifold.cylinder(105,2.2,2.2,64).rotate([-90,0,0]).translate([x,-5,z]);v=ca.volume();ca=ca-c;cc.append({'tool_axis_mm':[x,0,z],'tool_radius_mm':2.2,'removed_added_art_mm3':v-ca.volume()})
cover=coverbase+ca
# Preserve source air throat after every fusion.
for a in json.loads((H/'evidence/H5-microphone-interface-tight.json').read_text())['placements']:
 T=np.array(a['board_local_to_world'])
 for lo,hi,r in [(1.249,1.651,.7),(1.65,2.901,1.6),(2.9,10.,1.)]:front=front-mf.Manifold.cylinder(hi-lo,r,r,64).translate([3,5.125,lo]).transform(T[:3,:])
records=[]
for q,name,b,s,c in [(front,'H6_front_torso_print_candidate',frontbasep,frontsrc,fc),(rear,'H6_rear_torso_print_candidate',rearbasep,rearsrc,rc),(cover,'H6_curved_cover_print_candidate',coverbasep,coversrc,cc)]:q,row=save(q,name,b,s,c);records.append(row)
(E/'dressed-parts-interface-clearance.json').write_text(json.dumps({'status':'STATIC_AND_SERVICE_CANDIDATES_REQUIRING_INDEPENDENT_CHECK','parts':records,'method':'Preserve all original mechanical base bodies. Subtract actual hardware and relative removal sweep only from newly added inward source garment material. Source render skin is not used to hide cuts.','interior_void_note':'Earlier construction selected outer positive boundary; this pass restores old cavity exact complement and real hardware channels. Tail/ribbon closed internal cavities filled explicitly for solid print, quantified separately.'},indent=2))

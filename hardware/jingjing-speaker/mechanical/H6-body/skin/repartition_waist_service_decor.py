"""Natural waist seam: upper bow belongs to rear torso; lower tails/whale to cover.
Avoid a tall accessory bridging two independently removable shells.
"""
from geometry_core import *
from triangle_prism_trial import tr
from separate_stl_contact_fans import fix_contact_fans
from scipy.spatial import cKDTree
B=R.parent;F=R/'construction/waist-seam-repartition';F.mkdir(parents=True,exist_ok=True)
def load(p):return mm(trimesh.load_mesh(p))
def union(q):return mf.Manifold.batch_boolean(q,mf.OpType.Add)if q else mf.Manifold()
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
def expand(a,t=.12):return union([a]+[a.translate([t*s if a==k else 0 for k in range(3)])for a in range(3)for s in[-1,1]])
def source_expand(q,t=.12):return union([q]+[q.translate([t*s if k==a else 0 for k in range(3)])for a in range(3)for s in[-1,1]])
artinputs=[R/'construction/triangle-prisms/Spring_60_whale_tail.stl',R/'construction/preserved-surface/Spring_61_ribbon_left_loop_union.stl',R/'construction/preserved-surface/Spring_62_ribbon_right_loop_union.stl',R/'construction/triangle-prisms/Spring_63_ribbon_left_tail.stl',R/'construction/triangle-prisms/Spring_64_ribbon_right_tail.stl']
raw=union([load(p)for p in artinputs]);parts=sorted(raw.decompose(),key=lambda q:q.volume(),reverse=True);art=union([q for q in parts if q.volume()>.001])
rearbasep=R/'construction/dressed-roundtrip-boundaries/H6_rear_torso_print_candidate_boundary0000.stl';rear=load(rearbasep)+(art^box([-100,-100,164.15],[100,100,220]));coverbasep=O/'H6_curved_cover_with_hem.stl';cover=load(coverbasep)+(art^box([-100,-100,70],[100,100,163.85]))
obstacles=[]
for report,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('neck-hardware-report.json','neck-hardware'),('torso-hardware-report.json','torso-hardware')]:
 for row in json.loads((B/report).read_text())['parts']:
  if row.get('role')=='integrated_shell_construction_feature':continue
  p=B/folder/(row['name']+'.stl')
  if p.exists():m=trimesh.load_mesh(p);obstacles.append((p,m.bounds,mm(m)))
for p in [B/'arm-joints/output/H6_front_torso_arm_mount.stl',O/'H6_Left_arm_dressed_print_candidate.stl',O/'H6_Right_arm_dressed_print_candidate.stl',B/'hair-joints/output/H6_face_core_with_rear_hair_lock.stl',B/'hair-joints/output/H6_rear_hair_keyed_M2.stl',B/'joints/output/H6_skirt_hand_service_clearance.stl',H/'output/H5_removable_curved_bezel.stl']:
 m=trimesh.load_mesh(p);obstacles.append((p,m.bounds,mm(m)))
def bounds(q):return np.array(q.bounding_box()).reshape(2,3)
def repair_export(q,name):
 # Keep raw precision before binary fan repair; negative enclosed microvoids explicitly solid filled.
 positive=[a for a in q.decompose()if a.volume()>.01];q=union(positive).simplify(.01);p=F/(name+'_raw.stl');raw=tr(q);p.write_text(trimesh.exchange.stl.export_stl_ascii(raw));m=trimesh.load_mesh(p);groups=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy');ms=[];small=[]
 for ids in groups:
  faces=m.faces[ids];vs,ix=np.unique(faces,return_inverse=True);a=trimesh.Trimesh(m.vertices[vs],ix.reshape(-1,3),process=False)
  if len(a.faces)<=2 and a.area<.02:small.append({'faces':len(a.faces),'area_mm2':a.area,'signed_volume_mm3':a.volume,'bounds_mm':a.bounds.tolist()});continue
  if not a.is_watertight:a,rec=fix_contact_fans(a);(F/(name+'_fanfix_'+str(len(ms))+'.json')).write_text(json.dumps(rec,indent=2))
  assert a.is_watertight,(name,len(a.faces));ms.append(a)
 return ms,small
records=[]
for label,q,basep in [('rear_torso',rear,rearbasep),('curved_cover',cover,coverbasep)]:
 cuts=[]
 for p,bb,a in obstacles:
  b=bounds(q)
  if np.any(b[0]>bb[1])or np.any(b[1]<bb[0]):continue
  v=float((q^a).volume())
  if v>.001:
   before=q.volume();q=q-source_expand(a,.10);cuts.append({'obstacle':str(p),'sha256':sha(p),'overlap_before_mm3':v,'removed_mm3':before-q.volume()})
 if label=='curved_cover':
  for a in json.loads((H/'evidence/finished-cover-parts-report.json').read_text())['mounts']:
   y=a['outer_screw_flat_seat_Y'];q=q-mf.Manifold.cylinder(100-y,2.2,2.2,64).rotate([-90,0,0]).translate([a['x'],y+.001,a['z']])
 pieces,small=repair_export(q,'H6_'+label+'_waist_seam');pieces.sort(key=lambda a:a.volume,reverse=True);main=mm(pieces[0]);connections=[];unresolved=[]
 for i,m in enumerate(pieces[1:],1):
  p=F/(label+f'_unconnected_{i:03d}.stl');m.export(p)
  if m.volume<.2:unresolved.append({'path':str(p.relative_to(R)),'volume_mm3':float(m.volume),'disposition':'small machining/paint finish reference; retained'});continue
  bm=tr(main);# nearest candidate endpoints, not an arbitrary visual floating connector
  sample=m.vertices[::max(1,len(m.vertices)//250)];ds,ix=cKDTree(bm.vertices).query(sample,k=min(8,len(bm.vertices)));order=np.argsort(ds.ravel());done=False
  for oi in order[:100]:
   ai,bi=np.unravel_index(oi,ds.shape);a=sample[ai];b=bm.vertices[ix[ai,bi]];v=b-a;l=np.linalg.norm(v)
   if l>5:break
   rad=.7;rot=trimesh.geometry.align_vectors([0,0,1],v/l)if l>1e-8 else np.eye(4);bridge=mf.Manifold.cylinder(max(l,1e-6),rad,rad,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(rad,16).translate(a)+mf.Manifold.sphere(rad,16).translate(b);blocked=False;bb=bounds(bridge)
   for op,ob,oq in obstacles:
    if np.any(bb[0]>ob[1])or np.any(bb[1]<ob[0]):continue
    if (bridge^oq).volume()>.001:blocked=True;break
   if blocked:continue
   trial=main+mm(m)+bridge
   if len([x for x in trial.decompose()if x.volume()>.1])==1:
    main=trial;connections.append({'fragment':str(p.relative_to(R)),'endpoints_mm':[a.tolist(),b.tolist()],'radius_mm':rad,'gap_mm':float(l)});done=True;break
  if not done:unresolved.append({'path':str(p.relative_to(R)),'volume_mm3':float(m.volume),'disposition':'NEEDS_REAL_CONNECTION_NOT_SILENTLY_DROPPED'})
 p=O/('H6_'+label+'_waist_seam_candidate.stl');raw=tr(main.simplify(.01));p.write_text(trimesh.exchange.stl.export_stl_ascii(raw));m=trimesh.load_mesh(p);records.append({'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'closed':bool(m.is_volume),'base':str(basep),'cuts':cuts,'connections':connections,'unresolved':unresolved,'raw_zero_facets':small,'numeric_export':'ASCII STL avoids float32 near-coincident contact welding; .01mm surface simplification, real readback required'});print(label,'volume',m.volume,'closed',m.is_volume,'unresolved',unresolved,flush=True)
(E/'waist-service-repartition.json').write_text(json.dumps({'status':'ACTUAL_WAIST_SERVICE_SEAM_CANDIDATE','seam_Z_mm':[163.85,164.15],'source_decoration':'Upper original waist bow sections fused to removable rear torso; lower original tail/ribbons fused to curved cover. No geometry bridged across independently moving waist seam.','inner_blue_fragment_change':'Covered lower internal blue source strands converted to rear-surface paint per root authorization; all raw fragments and previous failed attachment preserved. Visual occlusion/appearance still review required.','parts':records},indent=2))

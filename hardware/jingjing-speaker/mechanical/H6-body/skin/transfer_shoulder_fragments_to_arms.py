from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
B=R.parent;frontp=B/'joints/output/H6_front_dressed_roundtrip.stl';front=mm(trimesh.load_mesh(frontp));rows=[]
for side,idx,sign in [('Left',1,-1),('Right',2,1)]:
 src=O/f'H6_{side}_arm_dressed_print_candidate.stl';fragp=R/f'construction/dressed-roundtrip-boundaries/H6_front_torso_print_candidate_boundary{idx:04d}.stl';a=trimesh.load_mesh(src);b=trimesh.load_mesh(fragp);qa=mm(a);qb=mm(b);q=qa+qb;bridgeinfo=None
 if len([p for p in q.decompose()if p.volume()>.001])>1:
  ds,ids=cKDTree(a.vertices).query(b.vertices);order=np.argsort(ds)
  for k in order[:150]:
   center=(a.vertices[ids[k]]+b.vertices[k])/2
   for rad in [.25,.3,.4]:
    p=center+np.array([sign*.08,0,-.05]);bridge=mf.Manifold.sphere(rad,32).translate(p)
    if (bridge^front).volume()>.0001:continue
    trial=q+bridge
    if len([x for x in trial.decompose()if x.volume()>.001])==1:
     q=trial;bridgeinfo={'center_mm':p.tolist(),'radius_mm':rad,'original_shared_points_mm':[a.vertices[ids[k]].tolist(),b.vertices[k].tolist()]};break
   if bridgeinfo:break
 assert len([p for p in q.decompose()if p.volume()>.001])==1,(side,'no physical root')
 p=O/f'H6_{side}_arm_with_shoulder_fragment.stl';m=tr(q);p.write_text(trimesh.exchange.stl.export_stl_ascii(m));rd=trimesh.load_mesh(p);assert rd.is_volume
 below=mf.Manifold.cube([300,300,400]).translate([-150,-150,-234]);lowdelta=float((((q-qa)+(qa-q))^below).volume());assert abs(lowdelta)<1e-6
 loss=float((qb-q).volume());base_loss=float((qa-q).volume());assert abs(loss)<1e-6 and abs(base_loss)<1e-6
 row={'side':side,'path':str(p.relative_to(R)),'sha256':sha(p),'source_arm':str(src.relative_to(R)),'source_arm_sha256':sha(src),'source_fragment':str(fragp.relative_to(R)),'source_fragment_sha256':sha(fragp),'volume_mm3':float(rd.volume),'center_mass_mm':rd.center_mass.tolist(),'closed':bool(rd.is_volume),'retained_source_fragment_lost_mm3':loss,'retained_source_arm_lost_mm3':base_loss,'symmetric_material_difference_Z_le166_mm3':lowdelta,'added_material_bounds_mm':tr(q-qa).bounds.tolist(),'bridge':bridgeinfo,'new_front_overlap_mm3':float((q^front).volume())};rows.append(row);print(json.dumps(row),flush=True)
(E/'shoulder-fragment-arm-transfer.json').write_text(json.dumps({'status':'SOURCE_SHOULDER_EDGE_PART_OWNERSHIP_CORRECTED','front_source':str(frontp),'front_sha256':sha(frontp),'parts':rows,'reason':'Original shoulder-edge fragments physically contact sleeve source; a front-shell bridge crossed the independently removable sleeve. Transfer retains the exact outer fragment on the moving sleeve. Root keys, M2 and entire lower arm/hand belowZ166 are unchanged.','independent_side_extraction_pending':True},indent=2))

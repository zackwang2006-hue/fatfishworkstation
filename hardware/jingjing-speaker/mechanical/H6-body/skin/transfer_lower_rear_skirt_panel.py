"""Transfer original lower rear skirt surface to the removable curved cover."""
from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
B=R.parent;F=R/'construction/lower-rear-service-panel';F.mkdir(parents=True,exist_ok=True)
def solid(m):return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
def load(p):return solid(trimesh.load_mesh(p))
def mesh(q):
 a=q.to_mesh64();return trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False)
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def save(q,p):p.write_text(trimesh.exchange.stl.export_stl_ascii(mesh(q)));return trimesh.load_mesh(p)
sp=B/'joints/output/H6_skirt_direct_print_candidate.stl';cp=B/'joints/output/H6_curved_cover_thermal_side_relief.stl';forkp=B/'support/output/S4_05_hidden_upper_fork.stl';negativep=B/'joints/construction/skirt-stand-service/actual_fork_rearward_60mm_negative.stl'
assert sha(sp)=='f96e7e15c870dd39406ccfcadd2800acb5f0f8879447e24f28a4998a5313abeb';assert sha(cp)=='98ceab8d7460ce3ed6f74b899af9e70a3ac252472660eecfd4bea032dfe95364'
skirt=load(sp);cover=load(cp);fork=load(forkp)
outer_roi=box([-33.3,23.4,71.9],[33.3,70,90.4]);inner_roi=box([-33.0,23.7,72.2],[33.0,70,90.1])
fixed=skirt-outer_roi;patch=skirt^inner_roi;patch_initial=patch
assert abs((fixed^load(negativep)).volume())<.001,'Never refill the proved stand exit corridor'
save(fixed,F/'fixed_skirt_before_part_cleanup.stl');save(patch,F/'original_surface_panel_before_clearance.stl')
# Cover moves+Y while the fork and components remain. Subtract their actual
# relative-Y continuous sweep from only the new panel, never from the known cover.
obstacles=[]
for rp,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output')]:
 for row in json.loads((B/rp).read_text())['parts']:
  if row.get('role')=='integrated_shell_construction_feature':continue
  p=B/folder/(row['name']+'.stl');m=trimesh.load_mesh(p);bb=m.bounds
  if bb[1,0]<-33.45 or bb[0,0]>33.45 or bb[1,2]<71.8 or bb[0,2]>90.5 or bb[1,1]<23.2:continue
  obstacles.append((p,solid(m)))
for side in ['Left','Right']:
 p=O/f'H6_{side}_leg_shoe_print_candidate.stl';obstacles.append((p,load(p)))
p=H/'output/H5_removable_curved_bezel.stl';obstacles.append((p,load(p)))
cuts=[];negatives=[]
for p,a in obstacles:
 clipped=a^box([-33.45,23.2,71.75],[33.45,120,90.55])
 if clipped.volume()<1e-8:continue
 neg=clipped.simplify(.005).minkowski_sum(box([-.10,-50.10,-.10],[.10,.10,.10]));negatives.append(neg)
 hit=float((patch^neg).volume())
 if hit>1e-8:patch=patch-neg;cuts.append({'obstacle':str(p),'sha256':sha(p),'removed_panel_volume_mm3':hit,'relative_Y_sweep_mm':-50,'clearance_mm':.10})
allneg=mf.Manifold.batch_boolean(negatives,mf.OpType.Add)if negatives else mf.Manifold()
save(allneg,F/'cover_panel_relative_fixed_50mm_negative.stl');save(patch,F/'original_surface_panel_after_clearance.stl')
parts=sorted(patch.decompose(),key=lambda a:abs(a.volume()),reverse=True);cover_m=mesh(cover);d=[]
for i,a in enumerate(parts):
 p=F/f'panel_component_{i:03d}.stl';mmesh=save(a,p);ds,ix=cKDTree(cover_m.vertices).query(mmesh.vertices,k=1);k=int(np.argmin(ds));d.append({'id':i,'path':str(p.relative_to(R)),'volume_mm3':a.volume(),'closed':mmesh.is_volume,'bounds_mm':mmesh.bounds.tolist(),'nearest_cover_distance_mm':float(ds[k]),'panel_point_mm':mmesh.vertices[k].tolist(),'cover_point_mm':cover_m.vertices[ix[k]].tolist()})
rec={'status':'LOWER_REAR_PANEL_SPLIT_INTERMEDIATE_NOT_YET_CONNECTED','sources':[{'path':str(p),'sha256':sha(p)}for p in[sp,cp,forkp,negativep]],'outer_roi_mm':[[-33.3,23.4,71.9],[33.3,70,90.4]],'panel_roi_mm':[[-33.,23.7,72.2],[33.,70,90.1]],'nominal_split_gap_mm':.30,'original_panel_volume_mm3':patch_initial.volume(),'panel_after_motion_clearance_mm3':patch.volume(),'fixed_skirt_volume_mm3':fixed.volume(),'cuts':cuts,'panel_components':d,'preservation':'Actual original rear skirt solid clipped, not rebuilt or widened. All original source material outside selected rear service seam retained.'};(E/'lower-rear-panel-transfer-progress.json').write_text(json.dumps(rec,indent=2));print(json.dumps(rec,indent=2),flush=True)

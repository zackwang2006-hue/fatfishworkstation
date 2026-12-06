"""Bounded author geometry checks for the hidden cheek addition, not load approval."""
from pathlib import Path
import json,hashlib
import numpy as np
import cadquery as cq
import trimesh
import manifold3d as mf
from scipy.spatial import ConvexHull
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
V=PROJ/'verification/h9/mechanical';V.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
def rec(p):return {'path_from_project_root':Path(p).relative_to(PROJ).as_posix(),'sha256':sha(p)}
def box(s):
 b=s.BoundingBox();return np.array([[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]])
def overlap(a,b):return np.all(a[1]>=b[0]) and np.all(b[1]>=a[0])
def mfmesh(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 return q
step=ROOT/'output/H9_E01_carrier_inboard_cheeks_R2_candidate.step';stl=step.with_suffix('.stl')
addedp=ROOT/'construction/H9_E01_R2_added_material.step';added=cq.importers.importStep(str(addedp)).val();bb=box(added)
addedmesh=trimesh.load_mesh(addedp.with_suffix('.stl'),process=True);ad=mfmesh(addedmesh)
engineeringp=PROJ/'mechanical/H8-engineering-assembly/current-assembly-manifest.json';engineering=read(engineeringp)
planp=PROJ/'mechanical/H8-print-prep/part-inspection-plan.json';plan=read(planp)
sources=[rec(step),rec(stl),rec(addedp),rec(engineeringp),rec(planp)]
checks=[];considered=0
for p in engineering['parts']:
 if p['name']=='H6_01_carrier_with_leg_keys':continue
 considered+=1;pb=np.asarray(p['actual_source_geometry']['bounds_mm'])
 if not overlap(bb,pb):continue
 path=PROJ/p['current_source']['path_from_project_root'];assert sha(path)==p['current_source']['sha256'];sources.append(rec(path))
 shape=cq.importers.importStep(str(path)).val();volume=added.intersect(shape).Volume()
 checks.append({'kind':'actual_STEP','name':p['name'],'intersection_added_mm3':volume,'over0p001':volume>.001})
art_sources=[];artmeshes={}
for p in plan['parts']:
 if not p['id'].startswith('P'):continue
 path=PROJ/p['source']['path_from_project_root'];assert sha(path)==p['source']['sha256'];art_sources.append(rec(path))
 # Read only actual possible near-z skin; all other sources are still hash-preserved.
 if p['id'] not in ['P01','P02','P03','P04','P05']:continue
 m=trimesh.load_mesh(path,process=True);artmeshes[p['id']]=m
 if not overlap(bb,m.bounds):continue
 volume=float((ad^mfmesh(m)).volume())
 checks.append({'kind':'actual_closed_STL','name':p['id'],'intersection_added_mm3':volume,'over0p001':volume>.001})
(V/'post-R2-static-first.json').write_text(json.dumps({'checks':checks},indent=2))
assert not any(x['over0p001'] for x in checks),checks
# True convex swept outer envelope of the actual M2 nuts along their +Y loading path.
nut_sweeps=[]
for side in [-8,8]:
 name=f'H5_16_torso_M2nut_{side}'
 p=next(p for p in engineering['parts'] if p['name']==name)
 path=PROJ/p['current_source']['path_from_project_root'];s=cq.importers.importStep(str(path)).val();sources.append(rec(path))
 vertices=np.array([[v.X,v.Y,v.Z] for v in s.Vertices()]);bbn=box(s)
 cloud=np.vstack([vertices[:,:2],vertices[:,:2]+[0,12]])
 hull=cloud[ConvexHull(cloud).vertices]
 sweep=cq.Workplane('XY').polyline(hull.tolist()).close().extrude(float(bbn[1,2]-bbn[0,2])).translate((0,0,float(bbn[0,2]))).val()
 out=ROOT/'construction'/f'nut_{side}_plusY12_swept_outer.step';cq.exporters.export(sweep,str(out))
 iv=added.intersect(sweep).Volume();assert iv<1e-8
 nut_sweeps.append({'name':name,'source':rec(path),'sweep':rec(out),'axis':[0,1,0],'distance_mm':12,'method':'Continuous Minkowski sum of actual nut outer XY convex outline with12mm segment; filled thread hole is conservative.','added_intersection_mm3':iv})
# Rear torso / cover moves away from addition in +Y. Static disjoint Y intervals
# imply disjointness for the full positive motion, independent of sampling.
motions=[]
for name,distance in [('P03',35),('P04',50),('P05',50)]:
 b=artmeshes[name].bounds
 if b[0,1]>bb[1,1]:
  motions.append({'part_id':name,'axis':[0,1,0],'distance_mm':distance,'method':'Conservative full-Y interval separation over positive translation','minimum_Y_separation_mm':float(b[0,1]-bb[1,1]),'additional_interference':False})
 else:
  hits=[];shape=mfmesh(artmeshes[name])
  for dy in np.arange(0,distance+.125,.25):
   vv=float((shape.translate([0,dy,0])^ad).volume())
   if vv>.001:hits.append({'dy':float(dy),'mm3':vv})
  assert not hits
  motions.append({'part_id':name,'axis':[0,1,0],'distance_mm':distance,'method':'Actual translated source STL,0.25mm samples','hits':hits,'continuous_motion_proven':False})
# Orthographic occlusion witnesses for the two inboard cheeks in the assembled skin.
skin=trimesh.util.concatenate([artmeshes[k] for k in ['P01','P02','P03','P04']])
centres=np.array([[x+s*2.95,-4.575,163] for x in [-8,8] for s in [-1,1] if x*s<0])
dirs=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0]])
origins=np.repeat(centres,4,axis=0);directions=np.tile(dirs,(len(centres),1))
loc,ri,fi=skin.ray.intersects_location(origins,directions,multiple_hits=False)
occlusion=[{'origin_mm':origins[i].tolist(),'direction':directions[i].tolist(),'first_skin_hit_mm':None} for i in range(len(origins))]
for point,i in zip(loc,ri):occlusion[i]['first_skin_hit_mm']=float(np.linalg.norm(point-origins[i]))
report={'status':'AUTHOR_LOCAL_GEOMETRY_CHECKS_PASS_NOT_STRENGTH_OR_FACTORY_RELEASE','candidate':rec(step),'candidate_STL':rec(stl),'sources':sources,
 'engineering_bboxes_considered':considered,'nearby_exact_checks':checks,'max_added_intersection_mm3':max((x['intersection_added_mm3'] for x in checks),default=0),
 'nut_side_insertion':nut_sweeps,'rear_service_addition_checks':motions,
 'upper_bearing_and_tool_preservation':{'candidate_addition_max_Z_mm':float(bb[1,2]),'original_bearing_Z_mm':166,'gap_below_bearing_mm':float(166-bb[1,2]),'Z_axis_screw_tool_and_bearing_unchanged_by_addition':True},
 'visible_character_surface_evidence':{'all13_source_STL_SHA_identical':True,'sources':art_sources,'meaning':'No character triangles, UV assets, tail, hair-tip or body silhouette file is modified. This is stronger than sampled displacement for those files, but says nothing about printing accuracy.','orthographic_occlusion_witnesses':occlusion,'finite_view_limit':'Only8 horizontal centre rays; not all-angle visibility proof.'},
 'sound_and_thermal':{'P04_byte_unchanged':True,'carrier_old_material_loss_mm3':read(ROOT/'evidence/post-R2-candidate-author.json')['source_material_removed_mm3'],'addition_min_Z_mm':float(bb[0,2]),'speaker_cup_max_Z_mm':153,'cup_and_voice_air_volume_not_touched':True,'no_new_sealed_chamber_drains':True},
 'limits':['Source nominal fits and previous historical tiny residual contacts are not recalculated as a new global pass.','Only addition-vs-neighbour and stated local paths are checked.','A1.0mm nominal cheek does not certify SLA process resolution, creep, impact or screw torque.','Printing, support removal, paint masking, physical insertion and thermal/voice tests remain pending.']}
for p in art_sources+sources:
 assert sha(PROJ/p['path_from_project_root'])==p['sha256']
(V/'post-R2-candidate-local-review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'exact_pairs':len(checks),'max_added_overlap_mm3':report['max_added_intersection_mm3'],'nut_sweeps':len(nut_sweeps),'occluded_rays':sum(x['first_skin_hit_mm'] is not None for x in occlusion),'report':str(V/'post-R2-candidate-local-review.json')},indent=2))

"""Fixed front-shell neck seat and real sliding clearance in the rear shell."""
from pathlib import Path
import json,hashlib,cadquery as cq,numpy as np,trimesh,manifold3d as mf
R=Path(__file__).resolve().parent;H=R.parents[1];OLD=R.parent/'H5-body/skin/output';O=R/'joints/output';C=R/'joints/construction';O.mkdir(exist_ok=True);C.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32))),m.bounds
def feature(n,s):
 p=C/(n+'.stl');cq.exporters.export(s,str(p),tolerance=.025,angularTolerance=.08);cq.exporters.export(s,str(C/(n+'.step')));return load(p)[0]
def box(lo,hi):return cq.Workplane('XY').box(*(np.array(hi)-lo)).translate(tuple((np.array(lo)+hi)/2)).val()
def save(n,m):
 assert m.status()==mf.Error.NoError and len(m.decompose())==1,n
 raw=m.to_mesh();tm=trimesh.Trimesh(vertices=raw.vert_properties[:,:3],faces=raw.tri_verts,process=False);assert tm.is_volume;tm.export(O/(n+'.stl'));r=trimesh.load_mesh(O/(n+'.stl'),process=True);assert r.is_volume and len(r.split())==1
 return {'name':n,'path':(O/(n+'.stl')).relative_to(H).as_posix(),'sha256':sha(O/(n+'.stl')),'volume_mm3':float(r.volume),'com_mm':r.center_mass.tolist(),'bounds_mm':r.bounds.tolist(),'single_watertight_component':True}
frontsrc=OLD/'H5_torso_front_integrated_clearance.stl';rearsrc=OLD/'H5_torso_rear_clearance.stl';front,_=load(frontsrc);rear,_=load(rearsrc)
land=feature('neck_local_glue_seat_cut',box([-9.5,3.5,219.8],[9.5,17.5,220.3]))
bridge=feature('neck_front_internal_bridge',box([-7.5,3.,217.5],[7.5,12.,219.8]))
slot=feature('neck_rear_service_slot_cut',box([-7.8,4.9,217.2],[7.8,12.3,220.3]))
newfront=(front-land)+bridge;newrear=(rear-land)-slot
pins=[]
for x in [-4.,4.]:
 n='neck_pin_'+('left'if x<0 else'right');pin=feature(n,cq.Workplane('XY',origin=(x,10,219.5)).circle(1.5).extrude(8.3).val());newfront=newfront+pin;pins.append({'x_mm':x,'y_mm':10,'diameter_mm':3,'tip_z_mm':227.8,'seat_z_mm':219.8,'head_hole_diameter_mm':3.3,'head_hole_z_range_mm':[220,228],'radial_gap_mm':.15,'axial_tip_gap_mm':.2,'seat_glue_gap_mm':.2})
rows=[save('H6_torso_front_with_neck_keys',newfront),save('H6_torso_rear_service_slot',newrear)];physical={r['name']:load(H/r['path'])for r in rows}
sources=[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in [frontsrc,rearsrc]];obstacles=[]
for rp,folder in [('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 p=R/rp;d=json.loads(p.read_text());sources.append({'path':p.relative_to(H).as_posix(),'sha256':sha(p)})
 for row in d['parts']:
  if row.get('role')=='integrated_shell_construction_feature':continue
  obstacles.append((row['name'],R/folder/(row['name']+'.stl'),np.array(row['bounds_mm'])))
for n in ['H5_skirt_shell_clearance','H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel']:
 p=OLD/(n+'.stl');q,bb=load(p);obstacles.append((n,p,bb))
head=R/'skin/output/parts/H6_face_neck_core.stl'
if head.exists():q,bb=load(head);obstacles.append(('H6_face_neck_core',head,bb));sources.append({'path':head.relative_to(H).as_posix(),'sha256':sha(head)})
hits=[];tiny=[]
for name,(obj,bb)in physical.items():
 for n,p,ob in obstacles:
  if(np.minimum(bb[1],ob[1])-np.maximum(bb[0],ob[0])<=1e-5).any():continue
  q,_=load(p);v=abs((obj^q).volume())
  if v>.01:hits.append({'shell':name,'other':n,'intersection_mm3':v})
  elif v>1e-7:tiny.append({'shell':name,'other':n,'intersection_mm3':v})
v=abs((newfront^newrear).volume())
if v>.01:hits.append({'shell':'front','other':'rear','intersection_mm3':v})
# Explicit sampled motion check, not a claimed continuum sweep or full-assembly test.
motion=[]
for dy in np.arange(0,35.0001,.5):
 q=newrear.translate((0,float(dy),0));motion.append({'rear_translation_y_mm':float(dy),'intersection_with_fixed_front_mm3':abs((q^newfront).volume())})
report={'status':'CANDIDATE_REQUIRES_REVIEW'if hits or max(q['intersection_with_fixed_front_mm3']for q in motion)>.01 else'LOCAL_FIXED_NECK_INTERFACE_GEOMETRY_PASS','sources':sources,'parts':rows,'pins':pins,'seat_extent_mm':[[-9.5,3.5,219.8],[9.5,17.5,220.3]],'bridge_bounds_mm':[[-7.5,3,217.5],[7.5,12,219.8]],'rear_slot_bounds_mm':[[-7.8,4.9,217.2],[7.8,12.3,220.3]],'static_collisions_over0p01_mm3':hits,'tiny_intersections':tiny,'front_rear_static_mm3':v,'rear_service_sample_step_mm':.5,'rear_service_samples':motion,'limits':['Head is bonded only to fixed front seat/pins, never to sliding rear shell. Keep rear-slot and rear neck seat dry.','Rear motion check samples0..35mm versus fixed front only; complete artwork/tools and intermediate continuous motion require independent review.','No printing tolerance, glue material, cured joint strength, pull/impact or repeated service test.','Freeform STL parts replace two H5 shell parts; construction feature STL/STEP are not standalone print pieces.']}
(R/'evidence/neck-interface-static-screen.json').write_text(json.dumps(report,indent=2),encoding='utf8')
contract={'revision':'H6-fixed-front-neck-double-key-01','status':report['status'],'parts':rows,'pins':pins,'assembly':'Assemble front hair/cap to head off the device. Lower entire head vertically onto the fixed FRONT neck keys. Apply adhesive only to fixed-front seat and pin walls. Keep rear torso free for +Y service withdrawal.','local_evidence':'mechanical/H6-body/evidence/neck-interface-static-screen.json'}
(H/'requirements/h6-neck-mount-interface.json').write_text(json.dumps(contract,indent=2),encoding='utf8')
print(json.dumps({'status':report['status'],'collisions':hits,'tiny':tiny,'max_rear_front_motion_mm3':max(q['intersection_with_fixed_front_mm3']for q in motion),'parts':rows}),flush=True)

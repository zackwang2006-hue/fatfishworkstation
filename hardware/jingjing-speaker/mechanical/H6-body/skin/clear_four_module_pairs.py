from geometry_core import *
from triangle_prism_trial import tr
O=R/'output/parts';C=R/'construction';records=[]
def rd(n):return mm(trimesh.load_mesh(O/(n+'.stl')))
def ex(q,t=.1):return mf.Manifold.batch_boolean([q]+[q.translate(tuple(t*s if k==a else 0 for k in range(3)))for a in range(3)for s in[-1,1]],mf.OpType.Add)
def box(lo,hi):return mf.Manifold.cube(np.asarray(hi)-lo).translate(lo)
core=rd('H6_face_neck_service_core');front=rd('H6_bang_leftlock_print_candidate');right=rd('H6_right_frontlock_print_candidate');rear=rd('H6_rear_hair_service_candidate');magrows=json.loads((E/'head-modules-with-magnets.json').read_text())['hardware_magnets'];magclear=mf.Manifold.batch_boolean([ex(mm(trimesh.load_mesh(R/r['path'])))for r in magrows],mf.OpType.Add);tr(magclear).export(C/'H6_all_front_magnet_body_clearance.stl');core=core-magclear;front=front-magclear;right=right-magclear
stop_regions=box([-2.7,-19.95,261.3],[2.7,-19.55,266.7])+box([16.15,.1,248.65],[19.85,.5,252.35]);core_clear=core+(ex(core)-stop_regions)
front=front-core_clear-ex(rear);right=right-core_clear-ex(rear)
# The right locating pegs must remain intact: clear their mate-side corridor
# from the left cap, then make any remaining right surface disjoint.
front=front-ex(right);right=right-ex(front)
current={'core':core,'front':front,'right':right,'rear':rear};names={'core':'H6_face_neck_front_interface_clearance','front':'H6_bang_leftlock_fit_candidate','right':'H6_right_frontlock_fit_candidate','rear':'H6_rear_hair_service_candidate'}
for key,q in current.items():
 p=O/(names[key]+'.stl')
 if key!='rear':tr(q).export(p)
 m=trimesh.load_mesh(p);records.append({'key':key,'name':names[key],'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(m.volume),'closed':bool(m.is_volume),'component_volumes_mm3':[float(x.volume)for x in sorted(m.split(only_watertight=False),key=lambda x:x.volume,reverse=True)],'center_mass_mm':m.center_mass.tolist()})
hits=[]
for i,(a,qa)in enumerate(current.items()):
 for b,qb in list(current.items())[i+1:]:
  v=float((qa^qb).volume())
  if v>.0001:hits.append({'a':a,'b':b,'volume_mm3':v})
 for r in magrows:
  v=float((qa^mm(trimesh.load_mesh(R/r['path']))).volume())
  if v>.0001:hits.append({'a':a,'b':r['name'],'volume_mm3':v})
(E/'four-module-interface-static.json').write_text(json.dumps({'status':'FOUR_MODULE_PAIR_CLEARANCE_PRE_REAR_RETENTION','parts':records,'magnet_input':magrows,'unexpected_hits':hits,'core_followup_cut_path':'construction/H6_all_front_magnet_body_clearance.stl','core_geometry_change':'only opposing front-magnet negative; rear mating datum and neck v2 unchanged','limits':['Partial cosmetic fragment continuity and path validation still required.','Four modules do not yet have root paired rear screw/keys.']},indent=2));print(json.dumps({'parts':records,'hits':hits},indent=2),flush=True)

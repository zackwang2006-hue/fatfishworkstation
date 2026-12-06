from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
O=R/'output/parts';C=R/'construction/head-module-fragments';C.mkdir(parents=True,exist_ok=True);records=[];repairs=[];magnets=[]
def cy(r,y0,y1,x,z):return mf.Manifold.cylinder(y1-y0,r,r,64).rotate((-90,0,0)).translate((x,y0,z))
def consolidate(name):
 source=trimesh.load_mesh(O/(name+'.stl'));pieces=sorted(source.split(only_watertight=False),key=lambda m:m.volume,reverse=True);q=mm(pieces[0]);log=[]
 for i,m in enumerate(pieces[1:],1):
  m.export(C/(name+f'_fragment{i:02d}.stl'))
  if m.volume<.05:log.append({'index':i,'signed_volume_mm3':float(m.volume),'action':'retain construction; fill internal microvoid / paint boundary sliver, not a separate free part'});continue
  base=tr(q);ds,ix=cKDTree(base.vertices).query(m.vertices);k=int(ds.argmin());a=m.vertices[k];b=base.vertices[ix[k]];dv=b-a;l=np.linalg.norm(dv);r=.55;rot=trimesh.geometry.align_vectors([0,0,1],dv/l)if l>1e-7 else np.eye(4);bridge=mf.Manifold.cylinder(max(l,.00001),r,r,24).transform(rot[:3,:]).translate(a)+mf.Manifold.sphere(r,16).translate(a)+mf.Manifold.sphere(r,16).translate(b);q=q+mm(m)+bridge;log.append({'index':i,'volume_mm3':float(m.volume),'action':'connected hidden frill return','bridge_endpoints_mm':[a.tolist(),b.tolist()],'gap_mm':float(l),'radius_mm':r})
 repairs.append({'source':name,'operations':log});return q
head=consolidate('H6_head_rearhair_module');front=consolidate('H6_bang_leftlock_module');right=consolidate('H6_right_frontlock_module')
# True mating bosses stop the modules; magnets are recessed0.2mm on each face.
# Pocket diameter includes supplier+0.1mm OD plus adhesive allowance.
head=head+cy(2.5,-19.75,-15.8,0,264);front=front+cy(2.5,-22.1,-19.75,0,264)
head=head-cy(1.7,-19.77,-18.45,0,264);front=front-cy(1.7,-21.05,-19.73,0,264)
head=head+cy(1.75,.3,2.2,18,250.5);right=right+cy(1.75,-1.5,.3,18,250.5)
head=head-cy(1.2,.28,1.6,18,250.5);right=right-cy(1.2,-1,.32,18,250.5)
for name,diam,y0,y1,x,z,sku,mass,url in [('H6_bang_magnet',3,-20.95,-19.95,0,264,'S-03-01-N',.0537,'https://www.supermagnete.de/eng/eng/data_sheet_S-03-01-N.pdf'),('H6_head_bang_magnet',3,-19.55,-18.55,0,264,'S-03-01-N',.0537,'https://www.supermagnete.de/eng/eng/data_sheet_S-03-01-N.pdf'),('H6_rightlock_magnet',2,-.9,.1,18,250.5,'S-02-01-N',.0239,'https://www.supermagnete.de/data_sheet_S-02-01-N.pdf'),('H6_head_rightlock_magnet',2,.5,1.5,18,250.5,'S-02-01-N',.0239,'https://www.supermagnete.de/data_sheet_S-02-01-N.pdf')]:
 p=O/(name+'.stl');q=cy(diam/2,y0,y1,x,z);tr(q).export(p);magnets.append({'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'diameter_mm':diam,'thickness_mm':1,'manufacturer_dimensional_tolerance_mm':.1,'material':'NdFeB N48 nickel coated, supplier candidate','part_number':sku,'mass_g':mass,'source_url':url,'center_mm':[x,(y0+y1)/2,z],'axis':[0,1,0],'polarity':'opposed attracting faces, verify before adhesive cure','glue_layer_candidate_mm':.1,'retention_limit':'Bonded pocket; no certified pull force. Actual magnet-to-magnet gap0.4mm nominal / minimum0.2mm from thickness tolerance, must be measured.'})
# Reapply service negatives after added roots and keep paired material disjoint.
negative=mm(trimesh.load_mesh(R.parent/'joints/construction/H6_head_neck_lock_negative.stl'));head=head-negative
for name,q,role in [('H6_head_rearhair_print_candidate',head,'M2-retained head'),('H6_bang_leftlock_print_candidate',front,'magnet+two dowel front cap'),('H6_right_frontlock_print_candidate',right,'magnet+two dowel right lock')]:
 p=O/(name+'.stl');tr(q).export(p);m=trimesh.load_mesh(p);records.append({'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'closed':bool(m.is_volume),'connected_components':len(m.split(only_watertight=False)),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'bounds_mm':m.bounds.tolist(),'role':role,'material_candidate':'tough SLA resin, painterly face/eyes from original author UV, not printed transparent eye cards'});print(name,records[-1]['connected_components'],records[-1]['volume_mm3'],flush=True)
(E/'head-modules-with-magnets.json').write_text(json.dumps({'status':'THREE_ACTUAL_PRINT_MODULES_AND_FOUR_MAGNETS_PENDING_SWEEP_AND_RETENTION_TEST','parts':records,'hardware_magnets':magnets,'repairs':repairs,'magnet_face_gap_nominal_mm':.4,'minimum_gap_from_thickness_only_mm':.2,'location_and_shear':'dowels and planar boss seats take position/shear; magnets retain cosmetic modules only, main head remains mechanically M2 retained','limits':['Supplier force against steel does not predict this magnet-to-magnet recessed/glued arrangement.','Epoxy selection, nickel surface prep, assembly polarity, part tolerance and bonded insert extraction test pending.','Final whole module paths, minimum features and physical texture preview required.']},indent=2))

"""Separate anatomy cores with actual adhesive dowel pockets, all geometry in mm."""
from geometry_core import *
import math
O=R/'output/parts';A=R/'construction/anatomy';rows=[]
def load(p):return mm(trimesh.load_mesh(p))
def box(lo,hi):return mf.Manifold.cube(np.array(hi)-lo).translate(lo)
def cyl(r,z0,z1,x=0,y=0):return mf.Manifold.cylinder(z1-z0,r,r,48).translate((x,y,z0))
def save(n,q,coverage,extra):
 m=tm(q);p=O/(n+'.stl');m.export(p);check=trimesh.load_mesh(p);rec={'name':n,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(check.volume),'bounds_mm':check.bounds.tolist(),'is_volume_after_STL_read':bool(check.is_volume),'components':len(check.split(only_watertight=False)),'source_coverage':coverage,**extra};rows.append(rec);print(n,m.volume,flush=True)
# The source skin ends inside the collar. Face is fused to the source skull;
# eyelid/iris cards remain a paint/UV layer, never inflated to plastic eyeballs.
neck=load(A/'Body_001.stl') ^ box([-100,-100,220],[100,100,400]);face=load(A/'Head_000.stl');head=neck+face
head_before=head.volume();holes=[cyl(1.65,219.8,228,-4,10),cyl(1.65,219.8,228,4,10)];head=head-mf.Manifold.batch_boolean(holes,mf.OpType.Add)
save('H6_face_neck_core',head,{'Body_components':[1],'Body_crop':'Z>=220','Head_components':[0],'eyes':'Original painted UV/alpha surfaces are appearance reference; not separate thick solids.'},{'pre_pocket_volume_mm3':head_before,'connection':{'type':'two blind adhesive dowel pockets','axes':[[[-4,10,220],[0,0,1]],[[4,10,220],[0,0,1]]],'pocket_diameter_mm':3.3,'depth_mm':8,'matching_dowel_diameter_mm':3.0,'radial_glue_gap_mm':.15,'seat_base':'H6 torso counterpart pending','assembly_direction':[0,0,-1]},'material':'tough SLA resin; solid core, no trapped uncured hollow cavity','limit':'Thin ear fins still require thickness and edge robustness review.'})
for side,x,y in [('Right',13.6400682,5.4751571),('Left',-13.6136887,5.2391054)]:
 p=O/f'H6_{side}_leg_shoe_core.stl';src=load(p);q=src-cyl(1.65,76,80.2,x,y-2.5)-cyl(1.65,72,80.2,x,y+2.5)
 save(f'H6_{side}_leg_shoe_double_socket',q,{'Body_components':[4,10]if side=='Right'else[5,11]}, {'connection':{'type':'two blind adhesive dowel pockets preventing rotation','axis_origins_mm':[[x,y-2.5,80],[x,y+2.5,80]],'axis':[0,0,-1],'pocket_diameter_mm':3.3,'depths_mm':[4,8],'matching_dowel_diameter_mm':3.0,'radial_glue_gap_mm':.15,'end_face_glue_gap_mm':.2,'assembly_direction':[0,0,1],'counterpart':'H6_01_carrier_with_leg_keys; requirements/h6-leg-mount-interface.json'},'material':'tough SLA resin; sole on base, inner fork carries speaker structural load','limits':['Shoe straps and paint are mapped separately.','Adhesive chemistry, cured joint strength and drop/transport test pending.']})
for side,hand,forearm in [('Left',14,17),('Right',15,16)]:
 a=load(A/f'Body_{hand:03d}.stl');b=load(A/f'Body_{forearm:03d}.stl');q=a+b
 save(f'H6_{side}_hand_forearm_core',q,{'Body_components':[hand,forearm]},{'connection':'Sleeve insertion/positive seat to be constructed, not a final free-standing print part.','material':'tough SLA resin','limits':['Finger tips retain source shape; minimum feature review pending.']})
(E/'anatomy-connection-report.json').write_text(json.dumps({'status':'PRINT_GEOMETRY_WITH_REAL_POCKETS_COUNTERPARTS_PENDING','parts':rows},indent=2))

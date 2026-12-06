"""Head/back-hair assembly and removable painted bang cap with true dowel pockets."""
from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
P=R/'construction/hair-united';O=R/'output/parts';records=[];bridges=[]
meshes=[trimesh.load_mesh(P/f'hair_component_{i:02d}.stl') for i in range(12)]
def cyl_y(r,y0,y1,x,z):return mf.Manifold.cylinder(y1-y0,r,r,48).rotate((-90,0,0)).translate((x,y0,z))
def link(a,b,label,r=.65):
 ds,ix=cKDTree(b.vertices).query(a.vertices);i=int(ds.argmin());p=a.vertices[i];q=b.vertices[ix[i]];v=q-p;l=np.linalg.norm(v);d=v/l if l>1e-8 else np.array([0,0,1.]);basis=trimesh.geometry.align_vectors([0,0,1],d);c=mf.Manifold.cylinder(l,r,r,32).transform(basis[:3,:]).translate(p);s=mf.Manifold.sphere(r,24).translate(p)+mf.Manifold.sphere(r,24).translate(q);bridges.append({'label':label,'endpoints_mm':[p.tolist(),q.tolist()],'gap_mm':float(l),'radius_mm':r,'purpose':'short inward/inter-layer support; exterior silhouette review pending'});return c+s
head=mm(trimesh.load_mesh(O/'H6_face_neck_core.stl'));rear=mm(meshes[0]);base_overlap=(head^rear).volume();combined=head+rear
for i in [5,6,7,8]:combined=combined+mm(meshes[i])+link(meshes[i],meshes[0],f'rear_curl_{i}')
combined=combined+mm(meshes[2])+mm(meshes[4])+link(meshes[4],meshes[2],'right_front_curl')
# Hidden nape-side glue web consolidates the right lock with the head core.
combined=combined+link(meshes[2],trimesh.load_mesh(O/'H6_face_neck_core.stl'),'right_lock_to_head',1.0)
front=mm(meshes[1])+mm(meshes[3])+link(meshes[3],meshes[1],'left_front_curl')
pins=[]
for x in [-12,12]:
 peg=cyl_y(1.0,-17,-8.2,x,260);front=front+peg;combined=combined-cyl_y(1.15,-15.5,-7.8,x,260);pins.append({'axis_origin_mm':[x,-15.5,260],'axis':[0,1,0],'dowel_diameter_mm':2.0,'pocket_diameter_mm':2.3,'dowel_Y_mm':[-17,-8.2],'pocket_Y_mm':[-15.5,-7.8],'radial_glue_gap_mm':.15,'end_clearance_mm':.4})
for name,q,coverage in [('H6_head_backhair_rightlock',combined,'Head face/ears + Body neck above220 + rear hair and right front lock/curls'),('H6_front_bangs_leftlock',front,'Front hair cap, antenna and left front lock/curl')]:
 m=tr(q);p=O/(name+'.stl');m.export(p);read=trimesh.load_mesh(p);parts=read.split(only_watertight=False);records.append({'name':name,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(read.volume),'center_mass_mm':read.center_mass.tolist(),'bounds_mm':read.bounds.tolist(),'is_volume_after_STL':bool(read.is_volume),'components':[{'faces':len(s.faces),'volume_mm3':float(s.volume),'is_volume':bool(s.is_volume)} for s in parts],'coverage':coverage,'material':'tough SLA resin, paint/decal for original eye and skin UV','print_orientation_candidate':'tilt back approximately30deg; place supports on rear/internal surfaces, avoid face; slicer support and resin process pending'});print(name,records[-1]['is_volume_after_STL'],len(parts),read.volume,flush=True)
report={'status':'CLOSED_HEAD_HAIR_PART_CANDIDATES_JOINT_PATH_PENDING','parts':records,'front_cap_connections':pins,'assembly_sequence':['Paint face/eyes on physical face surface; original alpha eye cards remain visual artwork only.','Fit front bang cap from front toward+Y onto two dowels off the body; adhesive candidate, cure validation pending.','Seat complete head from above toward-Z onto torso neck keys X±4/Y10.'],'head_rear_initial_overlap_mm3':base_overlap,'new_inter_layer_bridges':bridges,'tiny_components_not_silently_dropped':[{'index':i,'volume_mm3':float(meshes[i].volume),'disposition':'9/10 mapped to torso chest detail; 11 sub-.4mm sliver becomes paint/visual reference pending manufacturability review'} for i in [9,10,11]],'filled_numerical_internal_voids':'Negative connected shells from hair union retained in construction; <0.13mm3 total omitted from physical boundary to avoid unprintable trapped voids.','minimum_wall':'Hair nominal0.9mm/cap1.2mm; real tips, cure, support removal and short bridges require thickness/strength validation; watertight is not print release.'};(E/'head-hair-connection-report.json').write_text(json.dumps(report,indent=2))

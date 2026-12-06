from pathlib import Path
import cadquery as cq,trimesh,manifold3d as mf,numpy as np,json,hashlib,math
R=Path(__file__).resolve().parent;B=R.parent;H=R.parents[2];V=R/'trial-01';C=V/'construction';O=V/'output';C.mkdir(parents=True,exist_ok=True);O.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ld(p):
 t=trimesh.load_mesh(p,process=True);assert t.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(t.vertices,np.float32),np.asarray(t.faces,np.uint32)))
def tm(q):
 a=q.to_mesh();return trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False)
def out(n,q,folder=O):
 p=folder/(n+'.stl');t=tm(q);t.export(p);re=trimesh.load_mesh(p,process=True);return {'name':n,'path':p.relative_to(H).as_posix(),'sha256':sha(p),'volume_mm3':float(t.volume),'bounds_mm':t.bounds.tolist(),'com_mm':t.center_mass.tolist(),'manifold_parts':len(q.decompose()),'STL_watertight':bool(re.is_watertight),'STL_parts':len(re.split(only_watertight=False))}
def ft(n,s):
 cq.exporters.export(s,str(C/(n+'.step')));cq.exporters.export(s,str(C/(n+'.stl')),tolerance=.015,angularTolerance=.08);return ld(C/(n+'.stl'))
def box(lo,hi):return cq.Workplane('XY').box(*(np.array(hi)-lo)).translate(tuple((np.array(lo)+hi)/2)).val()
def yc(x,z,y0,y1,r):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(y1-y0).val()
def hy(x,z,y0,y1,af):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(y1-y0).val()
cp=B/'skin/output/parts/H6_face_neck_pair_ready.stl';rp=B/'skin/output/parts/H6_rear_hair_service_candidate.stl';npth=B/'joints/construction/H6_head_neck_lock_negative.stl'
co=ld(cp);ha=ld(rp);neck=ld(npth);core=co-neck
block=ft('core_rear_load_spreader',box([-13.3,24,248],[13.3,31.5,256]))
pins=ft('two_rear_hair_3mm_keys',yc(-9,252,31.3,35.3,1.5).fuse(yc(9,252,31.3,35.3,1.5)))
core=core+block+pins
nutp=ft('hair_M2_nut_pocket',hy(0,252,27.3,29.2,4.3));entry=ft('hair_M2_nut_side_load_slot',box([-20,27.3,249.85],[0,29.2,254.15]));shaft=ft('hair_M2_full_shaft_clearance',yc(0,252,25.5,35.9,1.1));core=core-nutp-entry-shaft
# Actual local rear hair shell swept inward along Y; no convex hull or uniform bbox used as outer art.
backcap_box=ft('rear_hair_local_receiver_domain',box([-13.3,31.5,248],[13.3,40,256]))
local_shell=ha^ft('rear_hair_local_shell_window',box([-13.5,30,247.8],[13.5,45,256.2]))
thick=local_shell
for d in np.arange(.4,8.01,.4):thick=thick+local_shell.translate([0,-float(d),0])
receiver=thick^backcap_box
holes=ft('hair_two_key_pockets',yc(-9,252,31.3,35.6,1.65).fuse(yc(9,252,31.3,35.6,1.65)))
headclear=ft('hair_recessed_screw_and_tool_access',yc(0,252,35.8,80,2.15))
hair=(ha+receiver)-holes-shaft-headclear
nut=ft('hair_M2_nut',hy(0,252,27.45,29.05,4).cut(yc(0,252,27.2,29.3,1)))
screw=ft('hair_M2x10_screw',yc(0,252,25.8,35.8,1).fuse(yc(0,252,35.8,37.8,1.9)).cut(hy(0,252,36.8,38,1.5)))
parts=[out('H6_face_core_with_rear_hair_lock',core),out('H6_rear_hair_keyed_M2',hair)]
items={'core':core,'rear_hair':hair,'nut':nut,'screw':screw};hits=[]
for i,(n,a)in enumerate(items.items()):
 for nn,b in list(items.items())[i+1:]:
  v=abs((a^b).volume())
  if v>.001:hits.append({'a':n,'b':nn,'intersection_mm3':v})
for n in ['H6_bang_leftlock_pair_ready','H6_right_frontlock_pair_ready']:
 p=B/'skin/output/parts'/(n+'.stl');q=ld(p)
 for name,a in items.items():
  v=abs((a^q).volume())
  if v>.001:hits.append({'a':name,'b':n,'intersection_mm3':v})
rep={'sources':[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in[cp,rp,npth]],'parts':parts,'static_collisions':hits,'core_block_anchor_intersection_mm3':abs((co^block).volume()),'receiver_source_hair_intersection_mm3':abs((ha^receiver).volume()),'hardware_files':['hair_M2_nut','hair_M2x10_screw'],'limits':['Nominal geometric trial, not printable/physical qualification until true STL readback and full scene review.','Authorized functional4.3mm recessed rear screw/tool opening; outside hair silhouette otherwise unchanged.','Root neck v3 negative applied; any disconnected machining chip must be explicitly reviewed.']}
(V/'report.json').write_text(json.dumps(rep,indent=2));print(json.dumps(rep,indent=2))

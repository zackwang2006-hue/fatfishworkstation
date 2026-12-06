"""Removable head: dry locating keys and front-access M2 mechanical lock."""
from pathlib import Path
import cadquery as cq,trimesh,manifold3d as mf,numpy as np,json,hashlib,math,shutil
R=Path(__file__).resolve().parent;H=R.parents[1];O=R/'joints/output';C=R/'joints/construction';N=R/'neck-hardware';N.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
def out(n,m,folder=O,allowed_components=1):
 if m.status()!=mf.Error.NoError or len(m.decompose())!=allowed_components:
  failures=[]
  for i,c in enumerate(m.decompose()):
   a=c.to_mesh();t=trimesh.Trimesh(vertices=a.vert_properties[:,:3],faces=a.tri_verts,process=False);t.export(C/(n+'_failed_component_'+str(i)+'.stl'));failures.append({'index':i,'volume_mm3':float(t.volume),'bounds_mm':t.bounds.tolist()})
  (R/'evidence'/(n+'-failed-components.json')).write_text(json.dumps({'status':str(m.status()),'components':failures,'reason':'Not silently discarding disconnected leftovers.'},indent=2))
  raise RuntimeError((n,failures))
 a=m.to_mesh();t=trimesh.Trimesh(vertices=a.vert_properties[:,:3],faces=a.tri_verts,process=False);assert t.is_volume;t.export(folder/(n+'.stl'))
 return {'name':n,'path':(folder/(n+'.stl')).relative_to(H).as_posix(),'sha256':sha(folder/(n+'.stl')),'volume_mm3':float(t.volume),'com_mm':t.center_mass.tolist(),'bounds_mm':t.bounds.tolist(),'single_watertight_component':allowed_components==1,'components':len(m.decompose())}
def feature(n,s):
 cq.exporters.export(s,str(C/(n+'.step')));cq.exporters.export(s,str(C/(n+'.stl')),tolerance=.025,angularTolerance=.08);return load(C/(n+'.stl'))
def box(lo,hi):return cq.Workplane('XY').box(*(np.array(hi)-lo)).translate(tuple((np.array(lo)+hi)/2)).val()
def yc(x,z,y0,y1,r):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(y1-y0).val()
def hy(x,z,y0,y1,af):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(y1-y0).val()
oldfront=O/'H6_torso_front_with_neck_keys.stl';oldrear=O/'H6_torso_rear_service_slot.stl'
sources=[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)}for p in [oldfront,oldrear]]
front=load(oldfront);rear=load(oldrear)
post=feature('neck_lock_central_post',box([-3.5,7,219.5],[3.5,13.5,227.5]))
nutpocket=feature('neck_lock_M2_nut_pocket',hy(0,224,10.8,13.7,4.3))
shaft=feature('neck_lock_shaft_clearance',yc(0,224,-5,14.5,1.1))
front=((front+post)-nutpocket)-shaft
rearslot=feature('neck_lock_extended_rear_slot',box([-7.8,4.9,217.2],[7.8,13.8,220.3]));rear=rear-rearslot
parts=[out('H6_torso_front_with_neck_lock',front),out('H6_torso_rear_lock_service_slot',rear)]
# Cavity frontY7 is a defined clamp-bearing face, not an arbitrary clearance gap.
headbox=feature('neck_lock_head_post_pocket',box([-3.7,7,219.9],[3.7,13.8,227.8]))
counterbore=feature('neck_lock_head_counterbore',yc(0,224,-20,2.2,2.15))
headcut=headbox+shaft+counterbore;cutrow=out('H6_head_neck_lock_negative',headcut,C)
headsource=R/'skin/output/parts/H6_face_neck_core.stl';head=load(headsource)-headcut
source_components=len(load(headsource).decompose());assert source_components==2
headrow=out('H6_face_neck_lock_fit_candidate',head,C,allowed_components=source_components);headrow['role']='Two-component anatomy construction subset only; final fused head is the single printable part.';sources.append({'path':headsource.relative_to(H).as_posix(),'sha256':sha(headsource)})
hardware=[]
def add(n,s,note):
 cq.exporters.export(s,str(N/(n+'.step')));cq.exporters.export(s,str(N/(n+'.stl')),tolerance=.025,angularTolerance=.08)
 c=s.Center();b=s.BoundingBox();hardware.append({'name':n,'kind':'steel','role':'physical','density_g_cm3':7.9,'volume_mm3':s.Volume(),'mass_estimate_g':s.Volume()*7.9/1000,'com_mm':[c.x,c.y,c.z],'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'color':[.02,.025,.035],'note':note,'sha256':sha(N/(n+'.stl'))})
nut=hy(0,224,10.8,12.4,4).cut(yc(0,224,10.7,12.5,1))
screw=yc(0,224,2.2,14.2,1).fuse(yc(0,224,.2,2.2,1.9)).cut(hy(0,224,.1,1.2,1.5))
add('H6_neck_M2_captive_nut',nut,'NominalM2 DIN934 AF4 x1.6, loaded from rear before head fitting. Thread envelope, not helical geometry.')
add('H6_neck_M2x12_socket_screw',screw,'NominalDIN912 M2x12, headOD3.8/high2, AF1.5/depth1. Black catalog candidate Accu SSCF-M2-12-A2-BL; underhead bearing atY2.2 to reach beyond real curved neck surfaceYmax1.797. Actual tolerance and torque to be qualified.')
doc={'revision':'H6-removable-neck-lock-02-full-bearing','parts':hardware,'source_front_STL_sha256':parts[0]['sha256'],'limits':['M2 torque/preload, resin bearing strength and screw loosening/reuse require samples.','Do not glue head to locating keys or rear torso.','Use actual1.5mm hex tool; swept clearance is checked separately from hand access.']}
(R/'neck-hardware-report.json').write_text(json.dumps(doc,indent=2),encoding='utf8')
hits=[];touch=[]
items={'front':front,'rear':rear,'cut_head':head,'nut':load(N/'H6_neck_M2_captive_nut.stl'),'screw':load(N/'H6_neck_M2x12_socket_screw.stl')}
for i,(na,a)in enumerate(items.items()):
 for nb,b in list(items.items())[i+1:]:
  v=abs((a^b).volume());row={'a':na,'b':nb,'intersection_mm3':v}
  if v>.01:hits.append(row)
  elif v>1e-7:touch.append(row)
tool=feature('neck_lock_hex_tool_allocation',hy(0,224,-50,1.2,1.5))
toolhits=[]
for n,q in items.items():
 v=abs((tool^q).volume())
 if v>.01:toolhits.append({'other':n,'intersection_mm3':v})
report={'status':'LOCAL_NECK_LOCK_PASS'if not hits and not toolhits else'NECK_LOCK_CANDIDATE_FAILED','sources':sources,'parts':parts,'head_negative':cutrow,'head_fit_candidate':headrow,'hardware_report_sha256':sha(R/'neck-hardware-report.json'),'collisions_over0p01_mm3':hits,'tiny_intersections':touch,'local_hex_tool_collisions':toolhits,'limits':['Tool test here includes only cut face/neck, neck shells and hardware, NOT final long hair/cap/sleeves; full-body check still required.','The negative must be applied to actual final fused head and validated again.','Nominal contact atpost-frontY7 and under-headY1.5 creates clamp load path; no physical fit/torque certification.']}
report['limits']=[t.replace('under-headY1.5','under-headY2.2')for t in report['limits']]
(R/'evidence/neck-lock-static-screen.json').write_text(json.dumps(report,indent=2),encoding='utf8')
contract={'revision':'H6-removable-neck-lock-01','status':report['status'],'sources':sources,'parts':parts,'head_negative':cutrow,'hardware_report':'mechanical/H6-body/neck-hardware-report.json','dowel_pins':[{'x':x,'y':10,'diameter':3,'tip_z':227.8,'pocket_diameter':3.3,'pocket_z':[220,228],'joint':'dry clearance, no adhesive'}for x in[-4,4]],'post_mm':[[-3.5,7,219.8],[3.5,13.5,227.5]],'head_pocket_mm':[[-3.7,7,219.9],[3.7,13.8,227.8]],'screw_axis':{'x':0,'z':224,'direction':[0,1,0],'under_head_y':1.5,'tip_y':13.5,'head_OD':3.8,'head_front_y':-.5},'nominal_nut_engagement_mm':1.6,'assembly':['Insert captive nut from rear into fixed neck post before lowering head.','Assemble hair/cap to head off the body, then lower complete head on dry locating keys.','Use front access below chin to installM2x12 socket screw; actual resin-compatible torque not yet specified.','For service remove this screw, lift head clear of both keys and post, then remove back cover/bezel/rear torso using verified sequence.'],'references':['https://www.accu.co.uk/metric-cap-head-screws/152180-SSCF-M2-12-A2-BL','https://www.accu.co.uk/hexagon-nuts/154931-HPN-M2-A2-BL'],'limits':report['limits']}
contract['revision']='H6-removable-neck-lock-02-full-bearing'
contract['screw_axis'].update(under_head_y=2.2,tip_y=14.2,head_front_y=.2)
contract['H6_v2_change']='Counterbore floor and screw shifted+0.7mm alongY to obtain a complete actual neck bearing ring;2.2mm shaft clearance extends toY14.5. Post/nut/dowels/character pose unchanged. V1 partial bearing retained in history.'
dest=H/'requirements/h6-neck-mount-interface.json'
if dest.exists():
 hist=R/'history/neck-glue-candidate-before-service-rejection';hist.mkdir(exist_ok=True,parents=True)
 if not(hist/dest.name).exists():shutil.copy2(dest,hist/dest.name)
dest.write_text(json.dumps(contract,indent=2),encoding='utf8')
print(json.dumps({'status':report['status'],'collisions':hits,'tool':toolhits,'parts':parts,'negative':cutrow}),flush=True)

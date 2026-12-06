from pathlib import Path
import cadquery as cq,trimesh,manifold3d as mf,numpy as np,json,hashlib,math
R=Path(__file__).resolve().parent; H=R.parents[2]; B=R.parent
V=R/'trial-08';O=V/'output';C=V/'construction';O.mkdir(parents=True,exist_ok=True);C.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
 m=trimesh.load_mesh(p,process=True);assert m.is_volume,p
 return mf.Manifold(mf.Mesh(np.array(m.vertices,np.float32),np.array(m.faces,np.uint32)))
def tm(m):
 t=m.to_mesh();return trimesh.Trimesh(t.vert_properties[:,:3],t.tri_verts,process=False)
def out(n,m,folder=O):
 p=folder/(n+'.stl');t=tm(m);t.export(p)
 return {'name':n,'path':p.relative_to(H).as_posix(),'sha256':sha(p),'volume_mm3':float(t.volume),'components':len(m.decompose()),'closed':bool(t.is_volume),'bounds_mm':t.bounds.tolist(),'com_mm':t.center_mass.tolist()}
def feat(n,s):
 cq.exporters.export(s,str(C/(n+'.step')));cq.exporters.export(s,str(C/(n+'.stl')),tolerance=.015,angularTolerance=.08);return load(C/(n+'.stl'))
def box(lo,hi):return cq.Workplane('XY').box(*(np.array(hi)-lo)).translate(tuple((np.array(lo)+hi)/2)).val()
def xc(x0,x1,y,z,r,sgn=1):return cq.Workplane(cq.Plane(origin=(sgn*x0,y,z),xDir=(0,1,0),normal=(sgn,0,0))).circle(r).extrude(x1-x0).val()
def hx(x0,x1,y,z,af,sgn=1):return cq.Workplane(cq.Plane(origin=(sgn*x0,y,z),xDir=(0,1,0),normal=(sgn,0,0))).polygon(6,af/math.cos(math.pi/6)).extrude(x1-x0).val()
def bsign(lo,hi,s):
 lo=np.array(lo,float);hi=np.array(hi,float)
 if s<0:lo[0],hi[0]=-hi[0],-lo[0]
 return box(lo,hi)
frontp=B/'joints/output/H6_torso_front_with_neck_lock.stl';rearp=B/'joints/output/H6_torso_rear_lock_service_slot.stl'
front=load(frontp);rear=load(rearp);orig=front
outerp=B.parent/'H5-body/skin/output/H5_torso_outer_solid_construction.stl';outer=load(outerp)
# Clip additions inside sampled torso envelope; actual artwork visibility still checked independently.
rows=[];parts={};features={};hardware={};sources=[frontp,rearp,outerp]
wingbox=feat('fixed_shoulder_wing_partition',box([-40,4.8,201],[ -22,40,221]).fuse(box([22,4.8,201],[40,40,221])))
wings=rear^wingbox
bridge=(wings.translate([0,-.35,0])^outer)
front=front+wings+bridge
seamrib=feat('right_upper_wing_positive_volume_bridge',box([22,12.25,217.15],[22.5,15.65,218.45]))^outer
front=front+seamrib
seamrelief=feat('right_upper_wing_0p2mm_seam_relief',box([21.99,12.35,217.25],[22.2,15.55,218.35]))
front=front-seamrelief
rearcut=feat('rear_central_service_partition_negative',box([-40,4.7,200.8],[-21.8,40,221]).fuse(box([21.8,4.7,200.8],[40,40,221])))
rear=rear-rearcut
rows.append(out('H6_rear_torso_central_service_trial08',rear))
for side,s in [('Left',-1),('Right',1)]:
 ap=B/f'skin/output/parts/H6_{side}_sleeve_arm_connected_candidate.stl';sources.append(ap);arm=load(ap)
 web=feat(side+'_arm_hidden_web',bsign([19.5,-12.8,187.4],[24.5,-8.2,199.6],s))^outer
 pins=feat(side+'_arm_two_keys',xc(15.8,20.5,-10.5,189,1.2,s).fuse(xc(15.8,20.5,-10.5,198,1.2,s)))
 web=web+pins
 pocket=feat(side+'_arm_web_socket_negative',bsign([19.5,-13,187.2],[25,-8,199.8],s))
 holes=feat(side+'_two_key_holes',xc(15.5,19.7,-10.5,189,1.35,s).fuse(xc(15.5,19.7,-10.5,198,1.35,s)))
 shaft=feat(side+'_M2_shaft_clearance',xc(14,22.7,-10.5,193.5,1.1,s))
 counter=feat(side+'_M2_head_clearance',xc(10,16.5,-10.5,193.5,2.1,s))
 nutp=feat(side+'_M2_nut_pocket',hx(20.3,22.2,-10.5,193.5,4.3,s))
 entry=feat(side+'_M2_nut_rear_entry',bsign([20.3,-10.5,191.25],[22.2,-7,195.75],s))
 seat=feat(side+'_fixed_body_seat',bsign([13.5,-14,185.8],[24,-6.5,201.2],s))^outer
 # Root separation: remove only intended pocket; original source overlap evaluated separately.
 front=(front+seat)-(pocket+holes+shaft+counter)
 arm=(arm+web)-(shaft+nutp+entry)
 nut=feat(side+'_M2_nut',hx(20.45,22.05,-10.5,193.5,4,s).cut(xc(20.3,22.2,-10.5,193.5,1,s)))
 screw=feat(side+'_M2x6_screw',xc(16.5,22.5,-10.5,193.5,1,s).fuse(xc(14.5,16.5,-10.5,193.5,1.9,s)).cut(hx(14.3,15.5,-10.5,193.5,1.5,s)))
 trim=front+rear
 for axis in range(3):
  for shift in [-.15,.15]:
   dv=[0,0,0];dv[axis]=shift;trim=trim+front.translate(dv)+rear.translate(dv)
 
 for xx in np.arange(.2,8.01,.2):
  trim=trim+front.translate([-s*xx,0,0])
 out(side+'_torso_root_clearance',trim,C)
 arm=((load(ap)-trim)+web)-(shaft+nutp+entry)
 frags=[]
 comps=sorted(arm.decompose(),key=lambda a:abs(a.volume()),reverse=True)
 for ii,small in enumerate(comps[1:],1):
  frags.append(out(side+'_root_clearance_fragment_'+str(ii),small,C))
 assert all(abs(c.volume())<.2 for c in comps[1:]),'significant disconnected arm piece'
 arm=comps[0]
 (V/(side+'-discarded-boundary-fragments.json')).write_text(json.dumps({'reason':'Explicit small enclosed shoulder-clearance remnants; raw trial retained. Not hiding a disconnected structural part.','parts':frags},indent=2))
 parts[side]=arm;hardware[side+'_nut']=nut;hardware[side+'_screw']=screw
 rows += [out('H6_'+side+'_arm_two_key_M2_candidate',arm),out('H6_'+side+'_body_paired_negative',pocket+holes+shaft+counter,C)]
 features[side]={'arm_source_intersection_with_web_mm3':abs((load(ap)^web).volume()),'seat_source_front_intersection_mm3':abs((orig^seat).volume()),'web_outside_torso_sample_volume_mm3':abs((web-outer).volume()),'removed_arm_volume_mm3':abs((load(ap)-arm).volume())}
fparts=sorted(front.decompose(),key=lambda q:abs(q.volume()),reverse=True)
for ii,q in enumerate(fparts[1:]):
 assert abs(q.volume())<.2
 out('front_shoulder_seam_fragment_'+str(ii),q,C)
front=fparts[0]
rows+=[out('H6_front_torso_with_arm_seats_trial08',front)]
items={'front':front,'rear':rear,**parts,**hardware};hits=[]
for i,(n,a) in enumerate(items.items()):
 for nn,b in list(items.items())[i+1:]:
  v=abs((a^b).volume())
  if v>.01:hits.append({'a':n,'b':nn,'volume_mm3':v})
rep={'sources':[{'path':p.relative_to(H).as_posix(),'sha256':sha(p)} for p in sources],'parts':rows,'features':features,'collisions':hits,'limits':['Trial only. Sampled torso envelope is not exact artwork visibility proof.','Not yet obstacle or insertion checked.']}
(V/'report.json').write_text(json.dumps(rep,indent=2),encoding='utf8');print(json.dumps(rep,indent=2))

from pathlib import Path
import cadquery as cq,trimesh,manifold3d as mf,numpy as np,json,hashlib,math
R=Path(__file__).resolve().parent;B=R.parent;H=R.parents[2];V=R/'trial-04';C=V/'construction';O=V/'output';C.mkdir(parents=True,exist_ok=True);O.mkdir(exist_ok=True)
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
pins=ft('two_rear_hair_3mm_keys',yc(-9,252,31.3,34.3,1.5).fuse(yc(9,252,31.3,34.3,1.5)))
core=core+block+pins
nutp=ft('hair_M2_nut_pocket',hy(0,252,27.3,29.2,4.3));entry=ft('hair_M2_nut_side_load_slot',box([-20,27.3,249.85],[0,29.2,254.15]));shaft=ft('hair_M2_full_shaft_clearance',yc(0,252,25.4,35.8,1.1));core=core-nutp-entry-shaft
# Sample actual nearest inner cap surface along +Y; continuous variable-depth solid.
hm=trimesh.load_mesh(rp,process=True);xs=np.linspace(-16,16,65);zs=np.linspace(248,260,25);origins=np.array([[x,31.5,z]for x in xs for z in zs]);inside=hm.contains(origins);assert not inside.any(),('Receiver front plane enters existing shell',int(inside.sum()))
loc,ids,_=hm.ray.intersects_location(origins,np.tile([0,1,0],(len(origins),1)),multiple_hits=True);yy=[];intervals=[]
for i,p0 in enumerate(origins):
 hits=np.sort(loc[ids==i,1]);assert len(hits)>=2,(i,hits)
 # +.35mm embed in first actual shell interval, capped by half local material depth.
 embed=min(.35,float(hits[1]-hits[0])*.45);yy.append(min(35.7,float(hits[0]+embed)));intervals.append([float(hits[0]),float(hits[1]),embed])
verts=np.vstack([origins,np.column_stack([origins[:,0],yy,origins[:,2]])]);faces=[];nn=len(origins);nz=len(zs)
for i in range(len(xs)-1):
 for j in range(nz-1):
  a=i*nz+j;b=(i+1)*nz+j;c=b+1;d=a+1
  faces.extend([[a,b,c],[a,c,d],[a+nn,c+nn,b+nn],[a+nn,d+nn,c+nn]])
frontfaces=np.array([f for f in faces if max(f)<nn]);ed=np.concatenate([frontfaces[:,[0,1]],frontfaces[:,[1,2]],frontfaces[:,[2,0]]]);se=np.sort(ed,axis=1);_,inv,counts=np.unique(se,axis=0,return_inverse=True,return_counts=True)
for a,b in ed[counts[inv]==1]:faces.extend([[int(b),int(a),int(a+nn)],[int(b),int(a+nn),int(b+nn)]])
rm=trimesh.Trimesh(verts,np.array(faces),process=True);trimesh.repair.fix_normals(rm);assert rm.is_volume and rm.is_watertight
rpmesh=C/'rear_hair_actual_inner_surface_receiver.stl';rm.export(rpmesh);receiver=ld(rpmesh)
(V/'inner-cap-sampling.json').write_text(json.dumps({'method':'First +Y material interval from front bearing plane Y31.5; back wall embedded min(.35mm,.45*local_Y_wall). Grid surface capped atY35.7; widened internal flange; final dense containment check still required.','x_grid':xs.tolist(),'z_grid':zs.tolist(),'intervals_y':intervals,'receiver_sha256':sha(rpmesh)},indent=2))
holes=ft('hair_two_key_pockets',yc(-9,252,31.3,34.6,1.65).fuse(yc(9,252,31.3,34.6,1.65)))
headclear=ft('hair_recessed_screw_and_tool_access',yc(0,252,35.7,80,2.15))
hair=(ha+receiver)-holes-shaft-headclear
nut=ft('hair_M2_nut',hy(0,252,27.6,29.2,4).cut(yc(0,252,27.2,29.3,1)))
screw=ft('hair_M2x10_screw',yc(0,252,25.7,35.7,1).fuse(yc(0,252,35.7,37.7,1.9)).cut(hy(0,252,36.7,37.9,1.5)))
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

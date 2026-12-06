"""Manufacture-visible perforations, closed curved sound duct, and real stepped seats."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from scipy.interpolate import LinearNDInterpolator
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output';d=np.load(ROOT/'evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];inner=d['inner_vertices'];n=len(v)
cover=trimesh.load_mesh(OUT/'SKIN_H4_curved_cover_closed_blank.stl');lip=trimesh.load_mesh(OUT/'SKIN_H4_fixed_curved_lip_blank.stl');outer_fn=LinearNDInterpolator(v[:,[0,2]],v[:,1]);inner_fn=LinearNDInterpolator(v[:,[0,2]],inner[:,1])
def union(items):return trimesh.boolean.union(items,engine='manifold')
def difference(a,items):return trimesh.boolean.difference([a,union(items)],engine='manifold') if items else a
def cy(r,y0,y1,x=0,z=0,segments=64):
 T=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);T[:3,3]=[x,(y0+y1)/2,z];return trimesh.creation.cylinder(r,y1-y0,sections=segments,transform=T)
def box(lo,hi):return trimesh.creation.box(extents=np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(hi)+lo)/2))
def under_graph(points,bottom=-40):
 vv=points.copy();bb=vv.copy();bb[:,1]=bottom;counts={};direct={}
 for tri in f:
  for a,b in zip(tri,np.roll(tri,-1)):
   k=tuple(sorted((int(a),int(b))));counts[k]=counts.get(k,0)+1;direct[k]=(int(a),int(b))
 side=[]
 for k,c in counts.items():
  if c==1:
   a,b=direct[k];side.extend([[a,b+n,b],[a,a+n,b+n]])
 m=trimesh.Trimesh(np.vstack([vv,bb]),np.vstack([f,f[:,::-1]+n,np.array(side)]),process=True)
 assert m.is_watertight and m.is_winding_consistent
 if m.volume<0:m.invert()
 return m
outer_solid=under_graph(v)
# Short closed front sound duct: annular frustum with exact curved rear attachment.
theta=np.linspace(0,2*np.pi,241)[:-1];k=len(theta);xo=19.8*np.cos(theta);zo=131+19.8*np.sin(theta);xi=18.6*np.cos(theta);zi=131+18.6*np.sin(theta)
yo=inner_fn(np.stack([xo,zo],axis=1))+.35;yi=inner_fn(np.stack([xi,zi],axis=1))+.35
rv=np.vstack([np.stack([xo,np.full(k,11.4),zo],axis=1),np.stack([xo,yo,zo],axis=1),np.stack([xi,np.full(k,11.4),zi],axis=1),np.stack([xi,yi,zi],axis=1)]);rf=[]
for a in range(k):
 b=(a+1)%k
 for quad in [(a,b,k+b,k+a),(2*k+b,2*k+a,3*k+a,3*k+b),(b,a,2*k+a,2*k+b),(k+a,k+b,3*k+b,3*k+a)]:rf.extend([[quad[0],quad[1],quad[2]],[quad[0],quad[2],quad[3]]])
duct=trimesh.Trimesh(rv,rf,process=True)
if duct.volume<0:duct.invert()
assert duct.is_watertight and duct.is_winding_consistent
duct.export(OUT/'SKIN_H4_short_curved_sound_duct_construction.stl')
cover=union([cover,duct])
# Four real stepped bearing feet; the fixed seat, not shell flex, takes M2 clamp force.
mounts=[];cover_pads=[];cover_clear=[];lip_add=[];lip_clear=[];screw_cuts=[];spot_cuts=[]
for x,z,base in [(-30,97,27.5),(30,97,27.5),(-8,158,6.),(8,158,6.)]:
 contact=base+1.5;pad=trimesh.boolean.intersection([cy(2.4,contact,55,x,z),outer_solid],engine='manifold');cover_pads.append(pad);cover_clear.append(cy(2.65,-40,contact,x,z))
 lip_add.extend([cy(3.,base,contact-.3,x,z),cy(2.5,base,contact,x,z)]);lip_clear.append(cy(2.65,contact,55,x,z));screw_cuts.append(cy(1.2,-40,60,x,z))
 ts=np.linspace(0,2*np.pi,65)[:-1];sample=outer_fn(np.stack([x+1.9*np.cos(ts),z+1.9*np.sin(ts)],axis=1));seat=float(sample.min()-.03);spot_cuts.append(cy(1.9,seat,60,x,z));mounts.append({'x':x,'z':z,'axis':[0,1,0],'carrier_pillar_end_Y':base,'fixed_seat_thickness_Y':1.5,'cover_contact_plane_Y':contact,'outer_screw_flat_seat_Y':seat,'bearing_floor_min_axial_thickness':seat-contact,'hole_diameter':2.4,'head_radius':1.9})
cover=union([cover,*cover_pads]);cover=difference(cover,cover_clear+spot_cuts+screw_cuts)
lip=difference(lip,lip_clear);lip=union([lip,*lip_add]);lip=difference(lip,screw_cuts)
# Clear the real S4 bridge zone with0.3mm candidate installation allowance.
bridge_clear=[box([a,19.7,87.7],[b,31.1,92.3]) for a,b in [(-24.8,-17.2),(17.2,24.8)]];lip=difference(lip,bridge_clear)
# Entire grille circles remain withinR18.4, hence centers<=17.2.
holes=[];cutters=[];pitch=3.2;dy=pitch*np.sqrt(3)/2
for row in range(-7,8):
 for col in range(-7,8):
  x=(col+.5*(row&1))*pitch;z=131+row*dy
  if x*x+(z-131)**2<=(18.4-1.2)**2+1e-8:holes.append([x,z]);cutters.append(cy(1.2,10.8,55,x,z,48))
vents=[]
for zone,zs,xs,w,h in [('lower',[101.5,105],[-16,-8,0,8,16],5,1.8),('upper',[151.8,154.5],[-7,0,7],5,1.5)]:
 for z in zs:
  for x in xs:vents.append({'zone':zone,'x':x,'z':z,'width':w,'height':h});cutters.append(box([x-w/2,-20,z-h/2],[x+w/2,60,z+h/2]))
cover=difference(cover,cutters)
history=ROOT/'evidence/history-first-perforated';history.mkdir(exist_ok=True)
cover.export(history/'cover_before_tiny_internal_void_fill.stl');lip.export(history/'lip_before_cover_clearance.stl')
pieces=cover.split();positive=[p for p in pieces if p.volume>1e-6];negative=[p for p in pieces if p.volume< -1e-6]
assert len(positive)==1
# A negative closed boundary is a tiny trapped internal cavity, not a loose solid shard.
filled_voids=[{'negative_volume_mm3':float(p.volume),'bounds':p.bounds.tolist()} for p in negative];cover=positive[0]
pre_overlap=trimesh.boolean.intersection([cover,lip],engine='manifold');lip=difference(lip,[cover]);lip.export(history/'lip_after_true_cover_clearance.stl');print('LIP_DIFFERENCE_COMPONENTS',[(float(p.volume),len(p.faces),p.bounds.tolist()) for p in lip.split()],flush=True)
lp=lip.split();valid=[p for p in lp if p.volume>1e-6];zero=[p for p in lp if abs(p.volume)<=1e-6];assert len(valid)==1;lip=valid[0]
outputs=[]
for name,m in [('SKIN_H4_curved_perforated_cover_with_duct',cover),('SKIN_H4_fixed_curved_lip_with_seats',lip)]:
 assert m.is_watertight and m.is_winding_consistent
 path=OUT/(name+'.stl');m.export(path);outputs.append({'name':name,'faces':len(m.faces),'volume_mm3':float(m.volume),'connected_components':len(m.split()),'watertight':bool(m.is_watertight),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
overlap=trimesh.boolean.intersection([cover,lip],engine='manifold');report={'status':'REAL_CURVED_COVER_PERFORATIONS_AND_STEPPED_FIXED_LIP_CANDIDATE','outputs':outputs,'cover_lip_overlap_mm3':float(overlap.volume) if len(overlap.faces) else 0.,'mounts':mounts,'speaker_duct':{'center_XZ':[0,131],'outer_R':19.8,'inner_R':18.6,'start_Y':11.4,'front_driver_plane_Y':11.0,'compressed_seal_gap':.4,'curved_attachment_overlap_Y':.35},'grille_hole_diameter':2.4,'grille_pitch':pitch,'grille_hole_centers_XZ':holes,'grille_net_area_mm2':len(holes)*np.pi*1.2**2,'vents':vents,'lower_vent_area_mm2':90,'upper_vent_area_mm2':45,'limits':['Actual solid holes do not certify acoustic response, convection or material strength.','Lip-to-carrier pillar ends are face contacts; screw retention and carrier union/attachment need assembly check.','Native body/skin is still untouched at this step.','M2 flat seats protrude locally under selected head geometry; no commercial screw model locked.']}
report['filled_tiny_internal_voids']=filled_voids;report['lip_before_true_cover_clearance_overlap_mm3']=float(pre_overlap.volume) if len(pre_overlap.faces) else 0.;report['removed_zero_volume_coplanar_artifacts']=[{'volume':float(p.volume),'faces':len(p.faces),'bounds':p.bounds.tolist()} for p in zero]
(ROOT/'evidence/finished-cover-parts-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'outputs':outputs,'cover_lip_overlap':report['cover_lip_overlap_mm3'],'mounts':mounts,'speaker_holes':len(holes)},indent=2))

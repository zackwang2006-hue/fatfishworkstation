"""Actual rear-part captive fasteners and matched hardware clearance, retaining raw fusion evidence."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib,manifold3d as md
R=Path(__file__).resolve().parent;front=trimesh.load_mesh(R/'output/H5_torso_front_integrated_candidate.stl');rear=trimesh.load_mesh(R/'output/H5_torso_rear_candidate.stl');outer=trimesh.load_mesh(R/'output/H5_torso_outer_solid_construction.stl');d=np.load(R/'input/torso_radial_profile.npz');center=d['center'];theta=d['theta'];zs=d['z'];rad=d['radius']
def cy(r,y0,y1,x,z,n=96):
 T=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);T[:3,3]=[x,(y0+y1)/2,z];return trimesh.creation.cylinder(r,y1-y0,sections=n,transform=T)
def box(lo,hi):return trimesh.creation.box(extents=np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
def manifold(a):return md.Manifold(md.Mesh64(np.ascontiguousarray(a.vertices,dtype=np.float64),np.ascontiguousarray(a.faces,dtype=np.uint64)))
def mesh(m):
 q=m.simplify(.003).to_mesh64();t=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);t.merge_vertices(digits_vertex=10);return t
def union(a):return mesh(md.Manifold.batch_boolean([manifold(x)for x in a],md.OpType.Add))
def diff(a,items):return mesh(md.Manifold.batch_boolean([manifold(a),*[manifold(x)for x in items]],md.OpType.Subtract))
def dilate(a,clearance=.04):
 base=manifold(a);copies=[base]
 for i in range(3):
  for sign in[-1,1]:copies.append(base.translate((np.eye(3)[i]*sign*clearance).tolist()))
 return mesh(md.Manifold.batch_boolean(copies,md.OpType.Add))
def rear_y(x,z):
 q=(z-zs[0])/.5;i=int(np.floor(q));f=q-i;r=rad[i]*(1-f)+rad[min(i+1,len(zs)-1)]*f;p=np.stack([r*np.cos(theta),5+r*np.sin(theta)],axis=1);a=p;b=np.roll(p,-1,axis=0);dx=b[:,0]-a[:,0];t=(x-a[:,0])/np.where(abs(dx)>1e-9,dx,1);ok=(abs(dx)>1e-9)&(t>=0)&(t<=1);return float((a[:,1]+t*(b[:,1]-a[:,1]))[ok].max())
mounts=[]
for z in[180.,211.]:
 seat=min(rear_y(2*mathc,z+2*maths)for mathc,maths in zip(np.cos(np.linspace(0,2*np.pi,96)),np.sin(np.linspace(0,2*np.pi,96))))-2.05;length=next(l for l in[6,8,10,12,14,16,18,20,22,25]if seat-l<=.8)
 fparts=[cy(3.2,-2,5.25,0,z),trimesh.boolean.intersection([box([-1.5,-35,z-1.5],[1.5,-1,z+1.5]),outer],engine='manifold')];front=union([front,*fparts]);rear=union([rear,trimesh.boolean.intersection([cy(3.2,5.25,40,0,z),outer],engine='manifold')])
 # Actual AF4.15 cavity,1.9mm thick and side entry to+X; no invented threaded plastic.
 nut=cy(4.15/np.sqrt(3),.85,2.75,0,z,6);slot=box([0,.85,z-2.15],[6,2.75,z+2.15]);front=diff(front,[nut,slot,cy(1.2,-10,40,0,z)]);rear=diff(rear,[cy(1.2,-10,40,0,z),cy(2.2,seat,45,0,z)])
 mounts.append({'x':0.,'z':z,'axis_tightening':[0,-1,0],'head_contact_Y':seat,'head_diameter':3.8,'head_height':2.,'shaft_nominal_M2_length':length,'shaft_tip_Y':seat-length,'nut_center_Y':1.8,'nut_AF':4.,'nut_thickness':1.6,'front_rear_bearing_plane_Y':5.25,'head_clearance_diameter':4.4})
(R/'evidence/torso-rear-fastener-coordinates.json').write_text(json.dumps({'status':'ACTUAL_M2_CAPTIVE_SCREW_MOUNT_CANDIDATE','mounts':mounts,'mesh_boolean_simplification_tolerance_mm':.003},indent=2));print('MOUNTS',json.dumps(mounts),flush=True)
# All retained parts exclude the two front cradles now genuinely fused into front shell.
harness=json.loads((R.parent/'harness-report.json').read_text());cuts=[];cutrows=[]
for p in harness['parts']:
 if 'Mic'not in p['name']or p['name'].endswith('_front_cradle'):continue
 path=R.parent/'harness'/(p['name']+'.stl');m=trimesh.load_mesh(path,process=True);assert m.is_volume,p['name'];print('clearance',p['name'],flush=True);gap=0. if 'sealed_port_boot'in p['name']else .04;cuts.append(m if gap==0 else dilate(m));cutrows.append({'name':p['name'],'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'cartesian_clearance_per_axis_mm':gap})
print('subtract all hardware',flush=True);front=diff(front,cuts)
# Preserve the already checked local cradle, pads, tongue and screw-bearing geometry exactly.
cradles=[trimesh.load_mesh(R.parent/'harness'/(p['name']+'.stl'),process=True)for p in harness['parts']if p['name'].endswith('_MIC_front_cradle')]
front=union([front,*cradles])
# Rear access pockets are explicit expanded bounding envelopes; they do not reproduce inaccessible microscopic concave hardware surfaces.
rearcuts=[]
for c in cuts:
 if np.any(np.minimum(rear.bounds[1],c.bounds[1])-np.maximum(rear.bounds[0],c.bounds[0])<=1e-5):continue
 x=mesh(md.Manifold.batch_boolean([manifold(rear),manifold(c)],md.OpType.Intersect))
 if abs(x.volume)>.001:rearcuts.append(box(c.bounds[0]-.05,c.bounds[1]+.05))
rear=diff(rear,rearcuts)
# Offset only the real overlap islands, not the coincident decorative exterior of the entire front part.
overlap=mesh(md.Manifold.batch_boolean([manifold(front),manifold(rear)],md.OpType.Intersect))
print('front rear overlap before separation',overlap.volume,flush=True)
if len(overlap.faces):
 islands=overlap.split(only_watertight=False);rearcuts=[box(p.bounds[0]-.08,p.bounds[1]+.08)for p in islands if abs(p.volume)>.001];rear=diff(rear,rearcuts)
# Real rearward tool corridor for the single M2 pressure-plate screw.
interface=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());toolcuts=[]
for p in interface['placements']:
 T=np.eye(4);T[:3,3]=[3,-3.2,(-30-6.3)/2];tool=trimesh.creation.cylinder(1.6,30-6.3,sections=64,transform=T);tool.apply_transform(np.array(p['board_local_to_world']));toolcuts.append(tool)
front=diff(front,toolcuts)
H=R/'evidence/history-torso-interface-roundtrip';H.mkdir(exist_ok=True);rows=[]
for label,m in[('front_integrated',front),('rear',rear)]:
 path=R/'output'/('H5_torso_'+label+'_clearance.stl');m.export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);parts=q.split(only_watertight=False);good=[a for a in parts if a.volume>.01 and a.is_watertight];other=[a for a in parts if a not in good];q.export(H/path.name);print(label,'roundtrip',len(parts),'positive_closed',len(good),'largest',[(len(a.faces),float(a.volume),a.is_watertight)for a in sorted(parts,key=lambda c:abs(c.volume),reverse=True)[:4]],flush=True);assert len(good)==1 and all(abs(a.volume)<.01 for a in other),'STL roundtrip has substantive disconnected or open components; archived.'
 for i,a in enumerate(other):a.export(H/(label+f'_residue_{i}.stl'))
 good[0].export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);assert q.is_volume and len(q.split(only_watertight=False))==1;rows.append({'name':path.stem,'path':str(path.relative_to(R)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'volume_mm3':float(q.volume),'closed_components':1,'removed_residue_signed_volumes':[float(a.volume)for a in other]})
(R/'evidence/torso-assembly-interfaces.json').write_text(json.dumps({'status':'REAL_TWO_PART_TORSO_CAPTIVE_FASTENERS_AND_MIC_SEATS_CANDIDATE','rear_mounts':mounts,'physical_shell_parts':rows,'mic_front_cradles_integrated':True,'subtracted_movable_hardware':cutrows,'tool_access':['RemoveheaddecorationandplaceM2headsontabsbeforebackclosure;3.2mmupperholespassdriveronly.','Removeupperrearcoverusing2Y-axisM2screws;thenrearwardlocal-waccessMicpressureplates.'],'limits':['Exactpartsubtractiondoesnotprovideworstcasemanufacturingclearance.','Bodydecorativecloth/arms/legsremainseparateunclosedreference.','Realharnessandcarriercollisionrecheckstillrequiredafterthismutation.']},indent=2));print(json.dumps({'mounts':mounts,'parts':rows},indent=2))

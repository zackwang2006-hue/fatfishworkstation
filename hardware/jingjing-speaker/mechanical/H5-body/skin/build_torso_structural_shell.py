"""Two real hollow torso parts, front ribs/cradles and curve-conforming acoustic port seats."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
from scipy.ndimage import distance_transform_edt
from skimage.measure import marching_cubes
R=Path(__file__).resolve().parent;d=np.load(R/'input/torso_radial_profile.npz');zs=d['z'];rad=d['radius'];center=d['center'];pitch=.5;outer=trimesh.load_mesh(R/'output/H5_torso_outer_solid_construction.stl');bounds=outer.bounds;xs=np.arange(np.floor(bounds[0,0])-2,np.ceil(bounds[1,0])+2.01,pitch);ys=np.arange(np.floor(bounds[0,1])-2,np.ceil(bounds[1,1])+2.01,pitch);zz=np.arange(162,222.001,pitch);X,Y=np.meshgrid(xs,ys,indexing='ij');a=np.mod(np.arctan2(Y-5,X),2*np.pi)*180/np.pi;low=np.floor(a).astype(int);frac=a-low;radius=np.hypot(X,Y-5);inside=np.zeros((len(xs),len(ys),len(zz)),bool)
for k,z in enumerate(zz):
 if z<zs[0]or z>zs[-1]:continue
 p=rad[int(round((z-zs[0])/.5))];inside[:,:,k]=radius<(p[low]*(1-frac)+p[(low+1)%360]*frac)
dd=distance_transform_edt(inside,sampling=(pitch,)*3);v,f,_,_=marching_cubes(dd,level=2.803,spacing=(pitch,)*3,allow_degenerate=False);v+=np.array([xs[0],ys[0],zz[0]]);inner=trimesh.Trimesh(v,f,process=True)
if inner.volume<0:inner.invert()
assert inner.is_watertight;inner.export(R/'output/H5_torso_inner_construction.stl');wall=trimesh.boolean.difference([outer,inner],engine='manifold')
def box(lo,hi):return trimesh.creation.box(extents=np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
def cylinder(r,z0,z1,x=0,y=0):
 T=np.eye(4);T[:3,3]=[x,y,(z0+z1)/2];return trimesh.creation.cylinder(r,z1-z0,sections=96,transform=T)
def union(items):return trimesh.boolean.union(items,engine='manifold')
def diff(a,items):return trimesh.boolean.difference([a,*items],engine='manifold')
front=trimesh.boolean.intersection([wall,box([-100,-100,160],[100,5,224])],engine='manifold');rear=trimesh.boolean.intersection([wall,box([-100,5.25,160],[100,100,224])],engine='manifold')
# Root carrier's real posts carry the torso; these are front-shell integral tabs.
tabparts=[]
for x in[-8,8]:
 tab=trimesh.boolean.intersection([cylinder(4.5,166,168,x,-6),outer],engine='manifold');tabparts.append(tab)
 # Short web ties tab to actual front wall without enlarging exterior.
 web=trimesh.boolean.intersection([box([x-2,-30,166],[x+2,-6,168]),outer],engine='manifold');tabparts.append(web)
front=union([front,*tabparts]);front=diff(front,[cylinder(1.2,160,170,x,-6)for x in[-8,8]]+[cylinder(1.6,170,224,x,-6)for x in[-8,8]])
interface=json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text());surface=json.loads((R/'evidence/mic-port-surface-seat-profile.json').read_text());harness=json.loads((R.parent/'harness-report.json').read_text());fused=[];seatrows=[]
for p in interface['placements']:
 side=p['side'];sign=-1 if side=='left'else 1;T=np.array(p['board_local_to_world']);sample=next(a for a in surface['placements']if a['side']==side)['samples'];rings=[.8,1.6,2.,2.5,3.];vv=[[3,5.125,next(a['w']for a in sample if a['r']==0)-.02]]
 for r in rings:vv.extend([[a['u'],a['v'],a['w']-.02]for a in sample if a['r']==r])
 vv=np.array(vv);count=len(vv);bottom=vv.copy();bottom[:,2]=1.;ff=[]
 for j in range(96):ff.append([0,1+j,1+(j+1)%96])
 for k in range(len(rings)-1):
  a0=1+k*96;b0=a0+96
  for j in range(96):a=a0+j;b=a0+(j+1)%96;c=b0+(j+1)%96;ee=b0+j;ff.extend([[a,c,b],[a,ee,c]])
 ff=np.array(ff);allf=[ff,ff[:,::-1]+count];sides=[];start=1+(len(rings)-1)*96
 for j in range(96):a=start+j;b=start+(j+1)%96;sides.extend([[a,a+count,b+count],[a,b+count,b]])
 patch=trimesh.Trimesh(np.vstack([vv,bottom]),np.vstack([*allf,sides]),process=True)
 if patch.volume<0:patch.invert()
 assert patch.is_watertight
 # Stepped contact for revised OD4 boot ending at localw2.9 and Ø2 exterior throat.
 patch=diff(patch,[cylinder(2.01,-2,2.9,3,5.125),cylinder(1.,2.9,20,3,5.125)])
 # Avoid all actual PCB/MIC/boot parts below the contact face, not just a nominal box.
 owncuts=[]
 localreport=json.loads((R.parent/'mic-local-report.json').read_text())
 for q in localreport['parts']:
  if q['name']=='MIC_front_cradle':continue
  owncuts.append(trimesh.load_mesh(R.parent/'mic-local'/(q['name']+'.stl')))
 patch=diff(patch,owncuts);patch.apply_transform(T);patch.export(R/'output'/('H5_'+side+'_curved_port_seat_construction.stl'))
 cradle=trimesh.load_mesh(R.parent/'mic-local/MIC_front_cradle.stl');cradle.apply_transform(T)
 # Two short local side webs link the seat to the cradle rails.
 bridges=[]
 for lo,hi in[([-.8,3,0],[.25,7,1.5]),([5.75,3,0],[6.8,7,1.5])]:
  b=box(lo,hi);b.apply_transform(T);bridges.append(b)
 # Ribs are clipped to the true central torso envelope, never exposed in body gap.
 rib=trimesh.boolean.intersection([box([sign*14.5-1.5,-25,209],[sign*14.5+1.5,8,215]),outer],engine='manifold')
 fused.extend([cradle,patch,*bridges,rib]);seatrows.append({'side':side,'source_cradle_sha256':hashlib.sha256((R.parent/'mic-local/MIC_front_cradle.stl').read_bytes()).hexdigest(),'counterbore_radius':2.01,'contact_w':2.9,'throat_radius':1,'nominal_center_length':3.58,'min_sampled_surface_w_at_radius2_minus_contact':min(a['w']for a in sample if a['r']==2.)-.02-2.9})
front=union([front,*fused]);front.export(R/'output/H5_torso_front_integrated_raw.stl');rear.export(R/'output/H5_torso_rear_raw.stl')
report={'status':'TORSO_CLOSED_PARTS_AND_CRADLE_FUSION_WORKING_CANDIDATE','outer_profile_bounds':outer.bounds.tolist(),'split_plane_y':[5,5.25],'root_mount_tabs':[{'x':x,'y':-6,'z':[166,168],'hole':2.4,'tool_hole':3.2}for x in[-8,8]],'mic_seats':seatrows,'parts':[],'limits':['Noartarms/hair/faceclaimedwatertight.','Rawfusionconnectedcomponentsmustbereviewedbeforeassembly;sourcehardwareclearanceandbackcoverfastenersfollow.','Toolshafts3.2cannotpass3.8screwheads;insertM2screwsbeforeclosingrearbody.']}
for name in['H5_torso_front_integrated_raw','H5_torso_rear_raw']:
 m=trimesh.load_mesh(R/'output'/(name+'.stl'),process=True);components=m.split(only_watertight=False);report['parts'].append({'name':name,'watertight':bool(m.is_watertight),'components':[{'faces':len(c.faces),'volume':float(c.volume),'bounds':c.bounds.tolist()}for c in components]})
(R/'evidence/torso-first-fusion-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report['parts'],indent=2))

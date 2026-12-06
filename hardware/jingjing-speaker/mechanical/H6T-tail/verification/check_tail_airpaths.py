"""Changed P04 only: inherited81grille/16vents and two explicit side-air paths."""
from pathlib import Path
import json,hashlib,datetime,argparse
import numpy as np,trimesh,manifold3d as mf
B=Path(__file__).resolve().parents[3];R=Path(__file__).resolve().parents[1];O=R/'verification';src=[];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def bind(p):src.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
ap=argparse.ArgumentParser();ap.add_argument('--revision',default='R3');ap.add_argument('--sha',default='e8651a873f695132b6832d728b39f3f87c666f40f895f979c2d7e883d82a7db9');args=ap.parse_args();rev=args.revision
newp=R/('output/H6T_P04_tail_enlarged_'+rev+'.stl');oldp=B/'mechanical/H6-body/skin/output/parts/H6_rear_cover_final.stl'
assert sha(newp)==args.sha
for p in [newp,oldp]:bind(p)
new=trimesh.load_mesh(newp,process=True);old=trimesh.load_mesh(oldp,process=True);assert new.is_volume and old.is_volume
defs=B/'mechanical/H5-body/skin/evidence/finished-cover-parts-report.json';bind(defs);d=json.loads(defs.read_text('utf8'))
blankp=B/'mechanical/H4-slim/skin/output/SKIN_H4_curved_cover_closed_blank.stl';bind(blankp);blank=trimesh.load_mesh(blankp,process=True)
def outer_y(xz):
 p=np.c_[xz[:,0],np.full(len(xz),10.81),xz[:,1]];dr=np.tile([0,1,0],(len(p),1));loc,ii,_=blank.ray.intersects_location(p,dr,multiple_hits=True);v=np.full(len(p),-np.inf)
 for q,i in zip(loc,ii):
  if q[1]<55:v[i]=max(v[i],q[1])
 assert np.isfinite(v).all();return v
def ray_screen(m,xz,origin_y,limit):
 p=np.c_[xz[:,0],np.full(len(xz),origin_y),xz[:,1]];loc,ii,_=m.ray.intersects_location(p,np.tile([0,1,0],(len(p),1)),multiple_hits=True);assert np.isfinite(loc).all();blocked=set()
 for q,i in zip(loc,ii):
  if q[1]<=limit[i]:blocked.add(int(i))
 return sorted(blocked)
centers=np.array(d['grille_hole_centers_XZ']);assert len(centers)==81
ring=np.c_[np.cos(np.arange(48)*2*np.pi/48),np.sin(np.arange(48)*2*np.pi/48)]*1.2;off=[]
for a,b in zip(ring,np.roll(ring,-1,axis=0)):
 for t in [[np.zeros(2),a/2,b/2],[a/2,a,(a+b)/2],[b/2,(a+b)/2,b],[a/2,(a+b)/2,b/2]]:off.append(np.mean(t,0))
xz=(centers[:,None]+np.array(off)[None]).reshape(-1,2);outer=outer_y(xz);grille={}
for label,m in [('frozen_P04',old),('H6T_'+rev,new)]:
 wall=ray_screen(m,xz,10.81,outer+.03);near=ray_screen(m,xz,10.81,outer+5);grille[label]={'wall_blocked_samples':len(wall),'first5mm_blocked_samples':len(near),'wall_holes':sorted(set(i//192 for i in wall)),'near_holes':sorted(set(i//192 for i in near))}
vents=[]
for i,a in enumerate(d['vents']):
 xz=np.array([[x,z]for x in np.linspace(a['x']-a['width']*.45,a['x']+a['width']*.45,17)for z in np.linspace(a['z']-a['height']*.45,a['z']+a['height']*.45,7)])
 # The original single outer surface is more robust here than its closed blank.
 sp=B/'mechanical/H4-slim/skin/evidence/curved-cover-closed-blank.npz'
 if i==0:
  bind(sp);sd=np.load(sp);surface=trimesh.Trimesh(sd['outer_vertices'],sd['outer_faces'],process=False)
 p=np.c_[xz[:,0],np.full(len(xz),-20),xz[:,1]];loc,ii,_=surface.ray.intersects_location(p,np.tile([0,1,0],(len(p),1)),multiple_hits=True);oy=np.full(len(p),np.nan)
 for q,j in zip(loc,ii):oy[j]=q[1]
 assert np.isfinite(oy).all();row={'vent':i,'definition':a,'samples':len(xz)}
 for label,m in [('old',old),('new',new)]:row[label+'_wall_blocked_samples']=ray_screen(m,xz,-20,oy+.03)
 row['no_new_wall_blockage']=set(row['new_wall_blocked_samples'])<=set(row['old_wall_blocked_samples']);vents.append(row)
tp=B/'mechanical/H6-body/skin/evidence/thermal-side-channel-independent-review.json';bind(tp);td=json.loads(tp.read_text('utf8'));q=mf.Manifold(mf.Mesh64(np.asarray(new.vertices,np.float64),np.asarray(new.faces,np.uint64)))
def capsule(a,b,r):
 dv=b-a;length=np.linalg.norm(dv);mat=trimesh.geometry.align_vectors([0,0,1],dv/length)
 return mf.Manifold.cylinder(length,r,circular_segments=32).transform(mat[:3,:]).translate(a)+mf.Manifold.sphere(r,20).translate(a)+mf.Manifold.sphere(r,20).translate(b)
side=[]
for a in td['parts']:
 track=np.array(a['path_mm']);tube=mf.Manifold.batch_boolean([capsule(u,v,.3)for u,v in zip(track[:-1],track[1:])],mf.OpType.Add);side.append({'vent':a['vent_index'],'air_tube_diameter_mm':.6,'intersection_mm3':abs((tube^q).volume())})
warp=R/('evidence/P04-vertex-warp-'+rev+'.npz');bind(warp);wd=np.load(warp);v=wd['source_vertices_mm'];w=wd['target_vertices_mm'];f=wd['faces'];unchanged=np.all(v[f]==w[f],axis=(1,2));protected=[]
for kind,records in [('grille',[{'x':float(x),'z':float(z),'width':2.5,'height':2.5}for x,z in centers]),('vent',d['vents'])]:
 for i,a in enumerate(records):
  lo=np.array([a['x']-a['width']/2,-20,a['z']-a['height']/2]);hi=np.array([a['x']+a['width']/2,55,a['z']+a['height']/2]);mask=np.all(v[f].max(1)>=lo,1)&np.all(v[f].min(1)<=hi,1)
  protected.append({'kind':kind,'index':i,'near_faces':int(mask.sum()),'changed_near_faces':int((mask&~unchanged).sum())})
out={'scope':'New tail/P04 only; all unchanged physical parts keep frozen H6 air-ray evidence','source_bindings':src,'grille':grille,'grille_holes':81,'grille_samples_per_hole':192,'vents':vents,'thermal_side_paths':side,'protected_local_face_screen':protected,'passed_sampled_grille':grille['H6T_'+rev]['wall_blocked_samples']==0 and grille['H6T_'+rev]['first5mm_blocked_samples']==0,'passed_vents_no_new_blockage':len(vents)==16 and all(x['no_new_wall_blockage']for x in vents)and all(x['intersection_mm3']<.001 for x in side),'limits':['Hole near-face bounding boxes conservatively include remote tail/art; exact changed face counts are not automatically bore changes. Actual ray and side-tube checks govern declared passage scope.','Finite192points/hole and119points/vent do not prove full manufactured aperture area.','Two upper vents preserve a roof and use the existing0.6mm side-air path; no all-vent5mm axial-clearance claim.','No acoustics,thermal flow,noise,seal or physical performance approval; H6 inherited limits remain.'],'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in src),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
p=O/(rev+'-airpaths-independent.json');assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n','utf8');print(json.dumps({'grille':out['passed_sampled_grille'],'vents':out['passed_vents_no_new_blockage'],'side':side,'stable':out['all_sources_stable']}),flush=True)

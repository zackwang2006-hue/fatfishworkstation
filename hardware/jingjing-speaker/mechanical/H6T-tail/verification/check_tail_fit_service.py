"""P04-only near-neighbor static/cover withdrawal; rear-hair against new P04 only."""
from pathlib import Path
import json,hashlib,datetime,argparse
import numpy as np,trimesh,manifold3d as mf
B=Path(__file__).resolve().parents[3];R=Path(__file__).resolve().parents[1];O=R/'verification';D=B/'mechanical/H6-body';S=D/'skin'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();sources=[]
def read(p):sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});return json.loads(p.read_text('utf8'))
ix=S/'current-print-parts.json';assert sha(ix)=='ab0076978dc566fcb5305fade1106c725efea4db4d25e5463081364c71e2c282';idx=read(ix)
ap=argparse.ArgumentParser();ap.add_argument('--revision',default='R3');ap.add_argument('--sha',default='e8651a873f695132b6832d728b39f3f87c666f40f895f979c2d7e883d82a7db9');args=ap.parse_args();rev=args.revision
P=R/('output/H6T_P04_tail_enlarged_'+rev+'.stl');assert sha(P)==args.sha
records={};loaded={};logical={}
for report,folder in idx['engineering_reports']:
 for q in read(D/report)['parts']:
  if q['name'].endswith('MIC_front_cradle'):continue
  records[q['name']]={'path':D/folder/(q['name']+'.stl'),'bb':np.array(q['bounds_mm'])}
for q in idx['print_parts']:
 p=P if q['id']=='P04'else S/q['path'];records[q['name']]={'path':p,'bb':np.array(q['bounds_mm'])};logical[q['logical_id']]=q['name']
for q in idx['magnet_hardware']:
 records[q['name']]={'path':S/q['path'],'bb':None}
def load(n):
 if n not in loaded:
  p=records[n]['path'];sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)});m=trimesh.load_mesh(p,process=True);assert m.is_volume and len(m.split(only_watertight=False))==1,n
  q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError,n
  loaded[n]=q;records[n]['bb']=m.bounds
 return loaded[n]
def overlap(a,b):return np.all(np.minimum(a[1],b[1])-np.maximum(a[0],b[0])>1e-8)
cover=logical['rear_cover'];cs=load(cover);cb=records[cover]['bb'];static=[];small=[];considered=[]
for n,r in records.items():
 if n==cover:continue
 if r['bb']is None:load(n)
 if not overlap(cb,r['bb']):continue
 considered.append(n);q=cs^load(n);v=abs(q.volume());row={'obstacle':n,'intersection_mm3':v,'bounds_mm':list(q.bounding_box())if v>.01 else None}
 if v>.01:static.append(row)
 elif v>1e-7:small.append(row)
print('P04 static',len(considered),'near objects',len(static),'hits',flush=True)
head={logical[x]for x in ['head_core','front_bang_leftlock','right_frontlock','rear_hair']}|{'H6_bang_magnet','H6_rightlock_magnet','H6_head_bang_magnet','H6_head_rightlock_magnet','H6_hair_M2x10_screw','H6_hair_M2_nut','H6_neck_M2x12_socket_screw'}
removed=head|{logical['torso_rear']}|{n for n in records if n.startswith(('H4_cover_M2x','H5_torso_rear_M2x'))}
def motion(label,n,fixed,distance):
 q=load(n);bb=records[n]['bb'];swept=bb.copy();swept[1,1]+=distance;near=[];rows=[]
 for k in sorted(fixed):
  if records[k]['bb']is None:load(k)
  if overlap(swept,records[k]['bb']):near.append(k)
 for k in near:
  other=load(k);peak=0.;at=0.;bad=[]
  for t in np.arange(0,distance+.001,.25):
   shift=np.array([0,t,0])
   if not overlap(bb+shift,records[k]['bb']):continue
   v=abs((q.translate(shift.tolist())^other).volume())
   if v>peak:peak=v;at=float(t)
   if v>.01:bad.append({'offset_mm':float(t),'intersection_mm3':v})
  rows.append({'obstacle':k,'maximum_intersection_mm3':peak,'at_plusY_mm':at,'fails_over0p01':bad})
 return {'id':label,'moving':n,'distance_plusY_mm':distance,'step_mm':.25,'total_nominal_poses':int(distance/.25)+1,'retained_names':sorted(fixed),'near_obstacles':near,'pairs':rows,'passed':all(not x['fails_over0p01']for x in rows)}
paths=[]
if not static:
 paths.append(motion('P04_COVER_AFTER_HEAD_REAR_TORSO_AND_FOUR_COVER_SCREWS',cover,set(records)-removed-{cover},50.))
 paths.append(motion('UNCHANGED_REAR_HAIR_WITH_NEW_P04_ONLY',logical['rear_hair'],{cover},45.))
out={'scope':'Only changed P04 and directly affected rear-hair/P04 path; no unchanged330-pair,PCB or full-head rerun','source_bindings':sources,'registered_objects':len(records),'loaded_nearby_objects':len(loaded),'P04_static_near_obstacles':considered,'static_hits_over0p01':static,'static_small_intersections':small,'paths':paths,'passed_local_static_and_paths':not static and len(paths)==2 and all(x['passed']for x in paths),'limits':['Actual STL finite0.25mm translations, not continuous/tolerance-aware or hand/fixture proof.','Cover stage follows frozen H6 sequence: head and rear torso/four cover screws removed; bezel/support remain.','Only rear hair versus changed P04 is recomputed; other unchanged pairs retain the H6 evidence.','All original H6 glue,tool,flexible-wire,print and physical test restrictions remain.'],'all_sources_stable':all(sha(B/x['path'])==x['sha256']for x in sources),'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
p=O/(rev+'-fit-service-independent.json');assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n','utf8');print(json.dumps({'static_hits':len(static),'paths':[{k:x[k]for k in ['id','passed','total_nominal_poses']}for x in paths],'stable':out['all_sources_stable']}),flush=True)

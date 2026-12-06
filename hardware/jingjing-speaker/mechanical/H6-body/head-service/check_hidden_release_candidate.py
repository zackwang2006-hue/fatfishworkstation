"""Author finite service check of the sole bounded head-interface candidate."""
from pathlib import Path
import hashlib,json
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();src=[];parts={}
index=B/'verification/h6/candidate-static-print-index.json';doc=json.loads(index.read_text());src.append({'path':index.relative_to(B).as_posix(),'sha256':sha(index)})
overrides={'head_core':O/'output/H6_head_core_front_release_closed.stl','front_bang_leftlock':O/'output/H6_bang_front_release_candidate.stl','right_frontlock':O/'output/H6_rightlock_front_release_candidate.stl','skirt':D/'skin/output/parts/H6_skirt_lower_panel_service.stl','rear_cover':D/'skin/output/parts/H6_curved_cover_lower_panel_service.stl'}
for r in doc['print_parts']+doc['magnet_hardware']:
 k=r.get('logical_id',r['name']);p=overrides.get(k,D/'skin'/r['path']);m=trimesh.load_mesh(p,process=True)
 assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1,k
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 parts[k]=(q,m.bounds);src.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
results=[]
def move(label,moving,fixed,start,end):
 start=np.array(start,float);end=np.array(end,float);delta=end-start;n=int(np.ceil(np.linalg.norm(delta)/.25));hits=[];small=[];calls=0
 for a in moving:
  q,bb=parts[a];swept=np.array([np.minimum(bb[0]+start,bb[0]+end),np.maximum(bb[1]+start,bb[1]+end)])
  for b in fixed:
   z,zb=parts[b]
   if np.any(np.minimum(swept[1],zb[1])-np.maximum(swept[0],zb[0])<=1e-7):continue
   peak=0;at=None;hit=None
   for t in np.linspace(0,1,n+1):
    shift=start+delta*t;bnow=bb+shift
    if np.any(np.minimum(bnow[1],zb[1])-np.maximum(bnow[0],zb[0])<=1e-7):continue
    inter=q.translate(shift)^z;v=abs(float(inter.volume()));calls+=1
    if v>peak:peak=v;at=shift.tolist()
    if v>.01:hit={'moving':a,'fixed':b,'volume_mm3':v,'translation_mm':at,'intersection_bounds_mm':list(inter.bounding_box())};break
   if hit:hits.append(hit)
   elif peak>1e-7:small.append({'moving':a,'fixed':b,'peak_mm3':peak,'at_mm':at})
  print(label,a,'checked',flush=True)
 row={'id':label,'moving':moving,'start_mm':start.tolist(),'end_mm':end.tolist(),'samples':n+1,'step_mm':float(np.linalg.norm(delta)/n),'fixed':sorted(fixed),'failures':hits,'small_residuals':small,'boolean_calls':calls};results.append(row);print(json.dumps({'id':label,'failures':hits}),flush=True)
names=set(parts);right={'right_frontlock','H6_rightlock_magnet'};left={'front_bang_leftlock','H6_bang_magnet'}
move('RIGHT_FIRST_MINUS_Y',sorted(right),names-right,[0,0,0],[0,-35,0])
move('LEFT_SECOND_MINUS_Y',sorted(left),names-right-left,[0,0,0],[0,-35,0])
fixed=names-left-right-{'rear_hair'}
move('REAR_RELEASE_KEYS_Y4',['rear_hair'],fixed,[0,0,0],[0,4,0])
move('REAR_RAISE_Z2_AFTER_KEYS',['rear_hair'],fixed,[0,4,0],[0,4,2])
move('REAR_COMPLETE_PLUS_Y45_Z2',['rear_hair'],fixed,[0,4,2],[0,45,2])
assert all(sha(B/x['path'])==x['sha256']for x in src)
record={'status':'AUTHOR_ACTUAL_PRINTS_AND_MAGNETS_FINITE_PATH_NOT_FULL_ASSEMBLY_INDEPENDENT_RELEASE','sources':src,'results':results,'limits':['All physical print parts and four magnets included. Engineering internals, screws, Mic wires and hand/tool interaction must be verified independently before release.','Finite <=.25mm poses, not a continuous/tolerance proof.','Proposed right-before-left order differs from rejected old left-first order.','Rear+Y4 fully disengages nominal2.8mm locating pins before2mm lift; physical handling not certified.']}
(O/'hidden-release-path-review.json').write_text(json.dumps(record,indent=2)+'\n','utf8')
print('failures',sum(len(x['failures'])for x in results),flush=True)

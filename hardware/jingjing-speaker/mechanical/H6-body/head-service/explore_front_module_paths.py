"""Finite initial-motion diagnostic; fixed original geometry, no editing."""
from pathlib import Path
import hashlib,json,itertools
import numpy as np,trimesh,manifold3d as mf
D=Path(__file__).resolve().parents[1];B=D.parents[1];O=Path(__file__).resolve().parent
O.mkdir(exist_ok=True);sources=[];items={};sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
index=B/'verification/h6/candidate-static-print-index.json';d=json.loads(index.read_text());sources.append({'path':index.relative_to(B).as_posix(),'sha256':sha(index)})
for row in d['print_parts']+d['magnet_hardware']:
 p=D/'skin'/row['path'];assert sha(p)==row['sha256'];m=trimesh.load_mesh(p,process=True)
 if m.bounds[1,2]<165:continue
 assert m.is_volume and len(m.split(only_watertight=False,repair=False))==1
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError
 k=row.get('logical_id',row['name']);items[k]={'solid':q,'bounds':m.bounds};sources.append({'path':p.relative_to(B).as_posix(),'sha256':sha(p)})
def hit(a,b,t):
 aa=items[a]['bounds']+t;bb=items[b]['bounds']
 if np.any(np.minimum(aa[1],bb[1])-np.maximum(aa[0],bb[0])<=1e-7):return 0
 return abs(float((items[a]['solid'].translate(t)^items[b]['solid']).volume()))
results=[]
for side,mod,mag,other,othermag in [('Left','front_bang_leftlock','H6_bang_magnet','right_frontlock','H6_rightlock_magnet'),('Right','right_frontlock','H6_rightlock_magnet','front_bang_leftlock','H6_bang_magnet')]:
 for prior in [False,True]:
  moving=[mod,mag];fixed=[k for k in items if k not in moving and not(prior and k in[other,othermag])]
  for sx,sz in itertools.product([-.015,0,.015],repeat=2):
   vec=np.array([sx,-1.,sz]);checks=[];failed=None
   for t in [.05,.1,.25,.5,1,2,4,7.5]:
    shift=vec*t
    for a in moving:
     for b in fixed:
      v=hit(a,b,shift)
      if v>.01:failed={'distance_Y_mm':t,'moving':a,'fixed':b,'volume_mm3':v};break
     if failed:break
    if failed:break
    checks.append(t)
   results.append({'side':side,'other_front_removed_first':prior,'direction_per_mm_negative_Y':vec.tolist(),'initial_poses_passed':checks,'first_collision':failed})
 print(side,'complete',flush=True)
assert all(sha(B/r['path'])==r['sha256']for r in sources)
out={'scope':'Initial finite-motion directional diagnostic; no edits and no global assembly certification.','sources':sources,'results':results,'pin_constraint':'Directions limited to |dx/dy|,|dz/dy|<=.015; two Y-axis round locating pins remain engaged for about6..7mm, so larger transverse motion is not assumed feasible.','limitations':['Only physical print parts and four magnets in the frozen index are included; engineering internals must be checked for any successful route.','Failure of these finite directions does not prove all possible rigid motions impossible.','No real magnet release force, hand access or print tolerance certification.']}
p=O/'initial-direction-search.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n','utf8');print('passed directions',sum(x['first_collision']is None for x in results),'of',len(results),flush=True)

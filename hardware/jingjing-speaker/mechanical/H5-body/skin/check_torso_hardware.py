from pathlib import Path
import trimesh,numpy as np,json,hashlib
R=Path(__file__).resolve().parent;D=R.parent;parts=[];sources=[]
for rp,folder in[(D/'internals-report.json',D/'internals'),(D/'harness-report.json',D/'harness')]:
 sources.append({'path':str(rp),'sha256':hashlib.sha256(rp.read_bytes()).hexdigest()});parts.extend((folder/(p['name']+'.stl'),p['name'])for p in json.loads(rp.read_text())['parts'])
rows=[]
for label in['front_integrated','rear']:
 fp=R/'output'/('H5_torso_'+label+'_candidate.stl');shell=trimesh.load_mesh(fp);checks=[]
 for p,name in parts:
  if label=='front_integrated'and name.endswith('_front_cradle'):continue
  m=trimesh.load_mesh(p)
  if np.any(np.minimum(shell.bounds[1],m.bounds[1])-np.maximum(shell.bounds[0],m.bounds[0])<=1e-6):continue
  if not m.is_volume:print('INVALID_SOURCE_STL',name,m.is_watertight,m.is_winding_consistent,flush=True);checks.append({'part':name,'error':'source_STL_not_volume','overlap_mm3':None});continue
  x=trimesh.boolean.intersection([shell,m],engine='manifold');vol=abs(float(x.volume));checks.append({'part':name,'overlap_mm3':vol,'bounds':x.bounds.tolist()if len(x.faces)else None})
  if vol>.01:print(label,name,vol,flush=True)
 rows.append({'shell':label,'sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'checks':checks,'overlaps_above_0p01':[a for a in checks if a['overlap_mm3']is not None and a['overlap_mm3']>.01]})
front=trimesh.load_mesh(R/'output/H5_torso_front_integrated_candidate.stl');rear=trimesh.load_mesh(R/'output/H5_torso_rear_candidate.stl');overlap=trimesh.boolean.intersection([front,rear],engine='manifold');(R/'evidence/torso-hardware-intersections.json').write_text(json.dumps({'status':'ACTUAL_TORSO_HARDWARE_CHECK','inputs':sources,'rows':rows,'front_rear_overlap_mm3':float(overlap.volume)},indent=2));print('front_rear',overlap.volume)

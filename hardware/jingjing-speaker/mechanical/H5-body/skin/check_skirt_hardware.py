"""Real closed skirt shell versus all current root CAD, retaining intersections as failures."""
from pathlib import Path
import numpy as np,json,trimesh,hashlib
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';p=R/'output/H5_skirt_engineering_shell_ports.stl';shell=trimesh.load_mesh(p,process=True);rows=[];inputs=[]
sources=[(R.parent/'internals-report.json',R.parent/'internals'),(R.parent/'support/cad-report.json',R.parent/'support/output'),(H4/'cover-hardware-report.json',H4/'cover-hardware'),(R.parent/'harness-report.json',R.parent/'harness')]
parts=[]
for rp,folder in sources:
 d=json.loads(rp.read_text());inputs.append({'file':str(rp),'sha256':hashlib.sha256(rp.read_bytes()).hexdigest()});parts.extend((folder/(q['name']+'.stl'),q)for q in d['parts'])
for n in['SKIN_H4_curved_perforated_cover_with_duct','SKIN_H4_fixed_curved_lip_with_seats']:parts.append((H4/'skin/output'/(n+'.stl'),{'name':n,'role':'physical'}))
for fp,q in parts:
 m=trimesh.load_mesh(fp,process=True)
 if np.any(np.minimum(shell.bounds[1],m.bounds[1])-np.maximum(shell.bounds[0],m.bounds[0])<=1e-6):continue
 x=trimesh.boolean.intersection([shell,m],engine='manifold');v=abs(float(x.volume));row={'part':q['name'],'role':q.get('role'),'overlap_mm3':v,'bounds':x.bounds.tolist()if len(x.faces)else None,'source_sha256':hashlib.sha256(fp.read_bytes()).hexdigest()};rows.append(row)
 if v>.01:print(q['name'],v,flush=True)
report={'status':'STATIC_SHELL_INTERSECTION_REVIEW_NOT_PASSED_IF_OVERLAPS','shell_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_reports':inputs,'parts_considered':len(parts),'boolean_pairs':len(rows),'overlaps_above_0p01':[x for x in rows if x['overlap_mm3']>.01],'all_pairs':rows};(R/'evidence/skirt-hardware-intersections.json').write_text(json.dumps(report,indent=2));print('done',len(report['overlaps_above_0p01']))

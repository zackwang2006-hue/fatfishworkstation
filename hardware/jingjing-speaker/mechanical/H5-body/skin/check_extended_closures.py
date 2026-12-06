from pathlib import Path
import numpy as np,trimesh,manifold3d as md,json,hashlib
R=Path(__file__).resolve().parent;D=R.parent
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
parts=[]
for rp,folder in[('internals-report.json','internals'),('harness-report.json','harness'),('support/cad-report.json','support/output'),('cover-hardware-report.json','cover-hardware'),('torso-hardware-report.json','torso-hardware')]:
 for row in json.loads((D/rp).read_text())['parts']:
  if row['name'].endswith('_MIC_front_cradle'):continue
  p=D/folder/(row['name']+'.stl');m=trimesh.load_mesh(p);parts.append((row['name'],m,man(m)))
names=['H5_skirt_shell_clearance','H5_curved_perforated_cover_with_duct','H5_removable_curved_bezel'];own=[]
for name in names:
 p=R/'output'/(name+'.stl');m=trimesh.load_mesh(p);own.append((name,m,man(m)));parts.append((name,m,man(m)))
rows=[]
for name,m,mm in own:
 for on,om,oo in parts:
  if name==on or on in names and names.index(on)<names.index(name):continue
  if np.any(np.minimum(m.bounds[1],om.bounds[1])-np.maximum(m.bounds[0],om.bounds[0])<=1e-7):continue
  hit=md.Manifold.batch_boolean([mm,oo],md.OpType.Intersect);vol=max(0,float(hit.volume()))
  if vol>.001:
   q=hit.to_mesh64();b=np.array(q.vert_properties)[:,:3];row={'shell':name,'other':on,'overlap_mm3':vol,'bounds':[b.min(0).tolist(),b.max(0).tolist()]};rows.append(row);print(row,flush=True)
(R/'evidence/extended-closures-static-review.json').write_text(json.dumps({'overlaps_above_0p001':rows,'shells':[{'name':n,'sha256':hashlib.sha256((R/'output'/(n+'.stl')).read_bytes()).hexdigest()}for n in names]},indent=2));print('DONE',len(rows))

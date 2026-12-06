from pathlib import Path
import json,hashlib
import numpy as np
import trimesh,manifold3d as mf
ROOT=Path(__file__).resolve().parent;PROJ=ROOT.parent.parent
(ROOT/'evidence').mkdir(parents=True,exist_ok=True)
p=PROJ/'mechanical/H6T-tail/output/H6T_P04_tail_enlarged_R4.stl'
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
assert sha(p)=='f4593dfa64da7642cf94018b377c9024fcd2ecc273470383999d1e817eea25f7'
m=trimesh.load_mesh(p,process=True);q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
assert q.status()==mf.Error.NoError
rows=[]
for name,lo,hi in [('tight',[3.5,8,149.5],[10.5,26,157]),('border',[2.5,7,148.5],[11.5,27,158]),('wide',[1.5,6,147.5],[12.5,28,159])]:
 cut=q^mf.Manifold.cube(np.array(hi)-lo).translate(lo);components=[]
 for c in cut.decompose():
  d=c.to_mesh64();v=d.vert_properties[:,:3]
  components.append({'volume_mm3':float(c.volume()),'bounds_mm':[v.min(0).tolist(),v.max(0).tolist()],'faces':len(d.tri_verts)})
 rows.append({'name':name,'ROI_mm':[lo,hi],'volume_mm3':float(cut.volume()),'components':components})
r={'source':{'path':p.relative_to(PROJ).as_posix(),'sha256':sha(p)},'regions':rows}
(ROOT/'evidence/region-analysis.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))

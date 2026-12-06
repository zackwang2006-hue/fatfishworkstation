from pathlib import Path
import trimesh,numpy as np,json
R=Path(__file__).resolve().parent;m=trimesh.load_mesh(R/'input/skirt_actual_component49.stl');edges=m.edges_unique[np.bincount(m.edges_unique_inverse)==1];adj={}
for a,b in edges:adj.setdefault(int(a),[]).append(int(b));adj.setdefault(int(b),[]).append(int(a))
assert all(len(v)==2 for v in adj.values());seen=set();loops=[]
for a in adj:
 if a in seen:continue
 loop=[a];prev=None;current=a
 while True:
  nxt=next(x for x in adj[current]if x!=prev)
  if nxt==a:break
  loop.append(nxt);prev,current=current,nxt
 seen.update(loop);v=m.vertices[loop];loops.append({'indices':loop,'vertices':len(loop),'bounds':[v.min(axis=0).tolist(),v.max(axis=0).tolist()],'mean':v.mean(axis=0).tolist()})
(R/'evidence/skirt_actual_boundaries.json').write_text(json.dumps({'loops':loops},indent=2));print(json.dumps([{k:v for k,v in l.items()if k!='indices'}for l in loops],indent=2))

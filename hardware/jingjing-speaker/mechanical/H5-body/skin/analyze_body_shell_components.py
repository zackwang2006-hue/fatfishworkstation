from pathlib import Path
import numpy as np,json,trimesh
R=Path(__file__).resolve().parent;I=R.parents[1]/'H4-slim/skin/input';raw=np.load(I/'R3e_actual_meshes.npz');meta=json.loads((I/'R3e_actual_meshes.json').read_text());rows=[]
for src in['Body','Spring_59_skirt']:
 a=next(x for x in meta['meshes']if x['source']==src);m=trimesh.Trimesh(raw[a['key']+'_vertices']*1.2,raw[a['key']+'_faces'],process=False);groups=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy');items=[]
 for k,g in enumerate(groups):
  v=m.vertices[np.unique(m.faces[g])];items.append({'component':k,'faces':len(g),'bounds_mm':[v.min(axis=0).tolist(),v.max(axis=0).tolist()],'area_mm2':float(m.area_faces[g].sum())})
 items.sort(key=lambda q:-q['faces']);rows.append({'source':src,'components':items});np.savez_compressed(R/'input'/(src+'_components.npz'),vertices=m.vertices,faces=m.faces,**{f'component_{k}':g for k,g in enumerate(groups)});print(src,json.dumps(items[:15],indent=2))
(R/'evidence/source_body_component-analysis.json').write_text(json.dumps(rows,indent=2))

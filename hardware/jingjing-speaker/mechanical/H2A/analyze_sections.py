"""Section actual H1 cloth/body surfaces; this is not a watertight interior claim."""
from pathlib import Path
import numpy as np, trimesh, json
ROOT=Path(__file__).resolve().parent
data=np.load(ROOT/'input/H1_character_meshes.npz')
info=json.loads((ROOT/'input/H1_character_meshes.json').read_text(encoding='utf-8'))
meshes={r['source']:trimesh.Trimesh(data[r['key']+'_vertices'],data[r['key']+'_faces'],process=False) for r in info['meshes']}

def intercepts(segments,x):
    ys=[]
    for a,b in segments:
        if min(a[0],b[0])-1e-6<=x<=max(a[0],b[0])+1e-6 and abs(b[0]-a[0])>1e-8:
            t=(x-a[0])/(b[0]-a[0]);ys.append(float(a[1]+t*(b[1]-a[1])))
    return sorted(set(round(y,3) for y in ys))

rows=[]
for z in list(range(20,131,5)):
    row={'z_mm':z,'surfaces':{}}
    for name in ['Spring_59_skirt','Body']:
        seg=trimesh.intersections.mesh_plane(meshes[name],[0,0,1],[0,0,z])
        if not len(seg):continue
        points=seg.reshape(-1,3)
        row['surfaces'][name]={'xy_min':points[:,:2].min(axis=0).round(3).tolist(),'xy_max':points[:,:2].max(axis=0).round(3).tolist(),'y_intercepts_at_x':{str(x):intercepts(seg,x) for x in [0,22,27.5,30,32.5,36,40]}}
    rows.append(row)
report={'status':'SURFACE_SECTIONS_ONLY_NOT_INTERNAL_CLEARANCE_CERTIFICATION','warning':'Body includes original skin/arms/clothing; skirt includes overlapping apron. No watertight solid interior exists yet. Crossings cannot automatically be treated as usable cavity.','sections':rows}
(ROOT/'evidence/character-sections.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for row in rows:
    print(row['z_mm'],[(n,v['xy_min'],v['xy_max'],v['y_intercepts_at_x']['0'],v['y_intercepts_at_x']['32.5']) for n,v in row['surfaces'].items()])

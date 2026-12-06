"""Necessary (not sufficient) fit checks against measured H1 section convex hulls."""
from pathlib import Path
import numpy as np, trimesh,json
from shapely.geometry import MultiPoint,Point
ROOT=Path(__file__).resolve().parent
data=np.load(ROOT/'input/H1_character_meshes.npz');info=json.loads((ROOT/'input/H1_character_meshes.json').read_text(encoding='utf-8'))
skin={r['source']:trimesh.Trimesh(data[r['key']+'_vertices'],data[r['key']+'_faces'],process=False) for r in info['meshes'] if r['source'] in ['Body','Spring_59_skirt']}
report=json.loads((ROOT/'evidence/structure-report.json').read_text(encoding='utf-8'))
meshes={r['name']:trimesh.load(ROOT/'output'/r['stl'],force='mesh',process=False) for r in report['parts'] if r['kind'] in ['structure','seal','reference'] or r['name'].startswith('CLEARANCE_J')}
rows=[]
for z in np.arange(24.5,137,2):
    segments=[trimesh.intersections.mesh_plane(mesh,[0,0,1],[0,0,z]) for mesh in skin.values()]
    points=np.concatenate([s.reshape(-1,3) for s in segments if len(s)],axis=0)
    hull=MultiPoint(points[:,:2]).convex_hull
    for name,mesh in meshes.items():
        seg=trimesh.intersections.mesh_plane(mesh,[0,0,1],[0,0,z])
        if not len(seg):continue
        pts=seg.reshape(-1,3)[:,:2]
        outside=[(float(hull.distance(Point(p))),p.tolist()) for p in pts if not hull.buffer(.02).covers(Point(p))]
        if outside:
            worst=max(outside,key=lambda q:q[0]);rows.append({'z_mm':float(z),'part':name,'outside_points':len(outside),'worst_beyond_convex_surface_mm':round(worst[0],3),'point_xy':worst[1],'intentional_skin_crossing':'mic_boot' in name})
result={'status':'NECESSARY_CONVEX_SECTION_CHECK_NOT_CLOSED_SHELL_FIT','sampling_z_step_mm':2,'interpretation':'Outside the measured hull necessarily exceeds the sampled body/skirt section. Inside the convex hull does NOT prove containment in concave/open cloth, wall clearance, or assembly access. Internal skin and cloth layers must still be removed. Mic duct ends intentionally meet/future-cross shoulder ports.','outside_rows':rows,'surface_parts_used':['Body','Spring_59_skirt']}
(ROOT/'evidence/surface-envelope-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))

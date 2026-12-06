from pathlib import Path
import numpy as np,trimesh,json
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parent;D=R.parent;outer=trimesh.load_mesh(R/'output/H5_skirt_outer_solid_construction.stl');tree=cKDTree(outer.triangles_center);report=json.loads((D/'internals-report.json').read_text());allparts=[]
for p in report['parts']:
 if not(p['name']=='PCB_MainPower'or p['name'].startswith('ENV_MainPower_')):continue
 m=trimesh.load_mesh(D/'internals'/(p['name']+'.stl'))
 if p['name']=='PCB_MainPower':m=trimesh.load_mesh(R/'output/CHECK_Main_chamfer_2mm.stl')
 pts=np.vstack([m.vertices,m.triangles_center]);allparts.append((p['name'],pts))
rows=[]
for dy in[-3,-4,-4.5,-5]:
 checks=[]
 for name,pts in allparts:
  q=pts+[0,dy,0];_,idx=tree.query(q,k=16);c=trimesh.triangles.closest_point(outer.triangles[idx.ravel()],np.repeat(q,16,axis=0));dist=np.linalg.norm(c-np.repeat(q,16,axis=0),axis=1).reshape(-1,16).min(axis=1);i=dist.argmin();checks.append({'name':name,'minimum_vertex_trianglecentroid_distance':float(dist[i]),'point':q[i].tolist(),'bottom_port_exception':name in ['ENV_MainPower_J1','ENV_MainPower_SW4']})
 s=sorted([x for x in checks if not x['bottom_port_exception']],key=lambda a:a['minimum_vertex_trianglecentroid_distance']);rows.append({'deltaY':dy,'limiting_10':s[:10],'checks':checks})
(R/'evidence/Main-actual-placement-necessary-screen.json').write_text(json.dumps({'status':'NECESSARY_SAMPLED_ACTUAL_COMPONENT_DISTANCES_NOT_FINAL_FIT','parts':len(allparts),'rows':rows},indent=2));print(json.dumps([{'dy':r['deltaY'],'limiting':r['limiting_10'][:3]}for r in rows]))

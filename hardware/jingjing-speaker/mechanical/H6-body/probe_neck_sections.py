from pathlib import Path
import trimesh,numpy as np,json
R=Path(__file__).resolve().parent;rows=[]
for name in ['H5_torso_front_integrated_clearance','H5_torso_rear_clearance']:
 m=trimesh.load_mesh(R.parent/'H5-body/skin/output'/(name+'.stl'),process=True)
 for x in [-8,-6,-4,0,4,6,8]:
  for z in [215,216,217,218,219,219.8]:
   p,_,_=m.ray.intersects_location(np.array([[x,50,z]]),np.array([[0,-1,0]]),multiple_hits=True)
   rows.append({'part':name,'x':x,'z':z,'intersections_y':sorted(p[:,1].tolist())})
(R/'evidence/neck-section-rays.json').write_text(json.dumps(rows,indent=2))
print(json.dumps([r for r in rows if r['x']in[-6,0,6]and r['z']in[216,218,219.8]]))

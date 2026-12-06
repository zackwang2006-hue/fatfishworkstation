from pathlib import Path
import trimesh,numpy as np,json
R=Path(__file__).resolve().parent;outer=trimesh.load_mesh(R/'output/H5_torso_outer_solid_construction.stl');rows=[]
for x in[-8,8]:
 for radius in[3.5,4.5,5.]:
  T=np.eye(4);T[:3,3]=[x,-6,168];p=trimesh.creation.cylinder(radius,4,sections=96,transform=T);diff=trimesh.boolean.difference([p,outer],engine='manifold');rows.append({'x':x,'y':-6,'z_range':[166,170],'radius':radius,'outside_actual_torso_envelope_mm3':abs(float(diff.volume))})
(R/'evidence/torso-post-screen.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))

from pathlib import Path
import numpy as np,json,trimesh
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parent;outer=trimesh.load_mesh(R/'output/H5_skirt_outer_solid_construction.stl');shell=trimesh.load_mesh(R/'output/H5_skirt_engineering_shell_ports.stl');tree=cKDTree(outer.triangles_center);rows=[]
for c in[0,2,3,4]:
 poly=np.array([[25-c,25],[-25+c,25],[-25,25-c],[-25,-15],[25,-15],[25,25-c]])if c else np.array([[25,25],[-25,25],[-25,-15],[25,-15]]);n=len(poly);v=np.vstack([np.c_[poly,np.full(n,83.4)],np.c_[poly,np.full(n,85.)]]);f=[]
 for i in range(1,n-1):f.extend([[0,i+1,i],[n,n+i,n+i+1]])
 for i in range(n):j=(i+1)%n;f.extend([[i,j,n+j],[i,n+j,n+i]])
 m=trimesh.Trimesh(v,np.array(f),process=True)
 if m.volume<0:m.invert()
 assert m.is_volume;sample=[]
 for i in range(n):
  a=poly[i];b=poly[(i+1)%n]
  for z in[83.4,84.2,85]:sample.extend([[*p,z]for p in a[None,:]+np.linspace(0,1,401)[:,None]*(b-a)])
 sample=np.array(sample);_,idx=tree.query(sample,k=16);cp=trimesh.triangles.closest_point(outer.triangles[idx.reshape(-1)],np.repeat(sample,16,axis=0));ds=np.linalg.norm(cp-np.repeat(sample,16,axis=0),axis=1).reshape(-1,16).min(axis=1);lim=ds.argmin();x=trimesh.boolean.intersection([m,shell],engine='manifold');rows.append({'chamfer':c,'minimum_perimeter_to_outer_wall_distance_mm':float(ds[lim]),'limiting_board_point':sample[lim].tolist(),'current_thick_shell_overlap_mm3':float(x.volume),'sample_count':len(sample)});m.export(R/'output'/f'CHECK_Main_chamfer_{c}mm.stl')
(R/'evidence/Main-corner-chamfer-wall-screen.json').write_text(json.dumps({'status':'BOARD_CORNER_GEOMETRY_SCREEN_NOT_DFM_RELEASE','rows':rows,'limits':['Outerloftalreadyinset.35mmfromsourcecloth;distanceisnominalbeforeclearance.','Actualparts/globalminimumandchamferfabricationtolerancesremainseparate.']},indent=2));print(json.dumps(rows,indent=2))

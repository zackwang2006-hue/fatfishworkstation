from geometry_core import *
rows=[]
for side,x,y in [('Right',13.6400682,5.4751571),('Left',-13.6136887,5.2391054)]:
 m=trimesh.load_mesh(R/'output/parts'/f'H6_{side}_leg_shoe_core.stl');side_mesh=m.submesh([np.flatnonzero(m.face_normals[:,2]<.9)],append=True);pts=[]
 for cy,zmin in [(y-2.5,76),(y+2.5,72)]:
  v=np.array([[x+1.65*np.cos(a),cy+1.65*np.sin(a),z] for z in np.linspace(zmin,79.99,17)for a in np.linspace(0,2*np.pi,96,endpoint=False)]);near,dist,idx=trimesh.proximity.closest_point(side_mesh,v);rows.append({'side':side,'axis_x_y':[x,cy],'z_range':[zmin,80],'pocket_diameter_mm':3.3,'sampled_min_wall_to_original_side_mm':float(dist.min()),'worst_point_mm':v[dist.argmin()].tolist(),'all_wall_samples_inside_original_solid':bool(m.contains(v).all()),'sample_count':len(v)})
(E/'leg-double-dowel-rear-long-wall-screen.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))

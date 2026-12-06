from pathlib import Path
import bpy,numpy as np,json,hashlib
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');outer=BVHTree.FromPolygons([Vector(v/1000)for v in d['outer_vertices']],d['outer_faces'].tolist(),all_triangles=True);vv=[];ff=[];owners=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH'or not('source_object'in o or'source_parent'in o):continue
 o.data.calc_loop_triangles();b=len(vv);vv.extend([o.matrix_world@v.co for v in o.data.vertices]);ff.extend([tuple(b+i for i in t.vertices)for t in o.data.loop_triangles]);owners.extend([o.get('source_object',o.name)]*len(o.data.loop_triangles))
tree=BVHTree.FromPolygons(vv,ff,all_triangles=True);axis=Vector((0,1,0));defs=json.loads((R/'evidence/finished-cover-parts-report.json').read_text());rows=[]
for i,m in enumerate(defs['vents']):
 samples=[]
 for dx in (np.arange(24)+.5)/24*m['width']-m['width']/2:
  for dz in (np.arange(12)+.5)/12*m['height']-m['height']/2:
   x=m['x']+dx;z=m['z']+dz;p=outer.ray_cast(Vector((x/1000,.1,z/1000)),Vector((0,-1,0)),.2)[0];assert p is not None;q=tree.ray_cast(p+axis*.00005,axis,.1);samples.append({'point_mm':list(p*1000),'distance_mm':q[3]*1000+.05 if q[0]is not None else None,'source':owners[q[2]]if q[0]is not None else None})
 area=m['width']*m['height'];rows.append({'index':i,'vent':m,'area_mm2':area,'samples':samples,'minimum_distance_mm':min((s['distance_mm']for s in samples if s['distance_mm']is not None),default=None),'clear_projected_area_mm2':{str(t):area*sum(s['distance_mm']is None or s['distance_mm']>t for s in samples)/len(samples)for t in[2,5,10,20,50,100]}})
summary={zone:{'nominal_projected_area_mm2':sum(r['area_mm2']for r in rows if r['vent']['zone']==zone),'clear_area_at_distance_mm':{str(t):sum(r['clear_projected_area_mm2'][str(t)]for r in rows if r['vent']['zone']==zone)for t in[2,5,10,20,50,100]}}for zone in['lower','upper']}
out={'status':'ACTUAL_THERMAL_VENT_SOURCE_OCCLUSION_GEOMETRY_ONLY','source_blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'direction':[0,1,0],'samples_per_slot':288,'summary':summary,'vents':rows,'limits':['Projected clear area does not certify natural-convection flow, thermal resistance or temperatures.','Near-source distances are actual surface ray distances; distant hair is not a sealed vent.']};(R/'evidence/thermal-vent-source-occlusion.json').write_text(json.dumps(out,indent=2));print(json.dumps(summary,indent=2));print('nearest',[(r['index'],r['minimum_distance_mm'],r['clear_projected_area_mm2']['2'])for r in rows])

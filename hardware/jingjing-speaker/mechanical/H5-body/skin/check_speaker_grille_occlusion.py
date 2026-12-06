"""Actual final-source decorative-surface rays from all machined grille apertures; not acoustic simulation."""
import bpy,numpy as np,json,math,hashlib,sys
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
defs=json.loads((H4/'skin/evidence/finished-cover-parts-report.json').read_text());holes=defs['grille_hole_centers_XZ'];d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');outer=BVHTree.FromPolygons([Vector(v/1000)for v in d['outer_vertices']],d['outer_faces'].tolist(),all_triangles=True)
if '--new'in sys.argv:holes=json.loads((R/'evidence/grille-layout-proposal.json').read_text())['grille_hole_centers_XZ']
verts=[];faces=[];owners=[];sources=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH'or not('source_object'in o or 'source_parent'in o):continue
 o.data.calc_loop_triangles();base=len(verts);verts.extend([o.matrix_world@v.co for v in o.data.vertices]);faces.extend([tuple(base+i for i in t.vertices)for t in o.data.loop_triangles]);owners.extend([o.get('source_object',o.name)]*len(o.data.loop_triangles));sources.append({'name':o.name,'source':o.get('source_object'),'parent':o.get('source_parent'),'triangles':len(o.data.loop_triangles)})
tree=BVHTree.FromPolygons(verts,faces,all_triangles=True);axis=Vector((0,1,0));thresholds=[2,5,10,20,50,100];rows=[];samples=[];r=1.2;n=48;area=n/2*r*r*math.sin(2*math.pi/n)
for k in range(n):
 a=np.array([math.cos(2*math.pi*k/n),math.sin(2*math.pi*k/n)])*r;b=np.array([math.cos(2*math.pi*(k+1)/n),math.sin(2*math.pi*(k+1)/n)])*r;samples.extend([(a+b)/6,(4*a+b)/6,(a+4*b)/6,(a+b)/3])
def ray(x,z):
 h=outer.ray_cast(Vector((x/1000,.1,z/1000)),Vector((0,-1,0)),.2);assert h[0]is not None
 P=h[0];q=tree.ray_cast(P+axis*.00005,axis,.100)
 return {'outer_point_mm':list(P*1000),'hit_source':owners[q[2]]if q[0]is not None else None,'distance_mm':q[3]*1000+.05 if q[0]is not None else None}
for i,(x,z)in enumerate(holes):
 center=ray(x,z);ss=[ray(x+v[0],z+v[1])for v in samples];counts={str(t):sum(s['distance_mm']is not None and s['distance_mm']<=t for s in ss)for t in thresholds};by={}
 for s in ss:
  if s['hit_source']:by[s['hit_source']]=by.get(s['hit_source'],0)+1
 rows.append({'index':i,'center_XZ':[x,z],'center':center,'sample_count':len(ss),'blocked_sample_counts_within_mm':counts,'unoccluded_projected_area_mm2_at_distance':{t:area*(1-c/len(ss))for t,c in counts.items()},'nearest_surface_distance_mm':min((s['distance_mm']for s in ss if s['distance_mm']is not None),default=None),'first_hit_sources_counts':by,'samples':ss})
total=area*len(holes);summary={str(t):{'center_rays_hit_count':sum(a['center']['distance_mm']is not None and a['center']['distance_mm']<=t for a in rows),'projected_area_clear_mm2':sum(a['unoccluded_projected_area_mm2_at_distance'][str(t)]for a in rows)}for t in thresholds}
for q in summary.values():q['projected_clear_fraction']=q['projected_area_clear_mm2']/total
out={'status':'FINAL_SOURCE_APERTURE_OCCLUSION_GEOMETRY_SCREEN_NOT_ACOUSTIC_RESPONSE','source_blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'cover_sha256':hashlib.sha256((R/'output/H5_curved_perforated_cover_with_duct.stl').read_bytes()).hexdigest(),'hole_count':len(holes),'diameter_mm':2.4,'actual_polygon_sides':48,'area_each_XZ_projection_mm2':area,'total_polygon_projected_area_mm2':total,'sampling':'48 triangular aperture sectors each subdivided into four equal-area centroid samples;192 samples/hole; +Y from actual curved outer surface +.05mm','direction':[0,1,0],'sources':sources,'distance_summaries':summary,'holes':rows,'limits':['Projected ray-clear area is NOT effective acoustic area or frequency response; diffraction and lateral flow are not simulated.','A distant ribbon/hair hit is not a sealed hole; distances are measured from the actual local curved aperture, not a common plane.','Sampling can miss thin edges; no fabrication tolerance, fabric motion, thermal airflow or acoustic performance pass is implied.']}
(R/'evidence'/('speaker-grille-source-occlusion-new.json'if '--new'in sys.argv else'speaker-grille-source-occlusion.json')).write_text(json.dumps(out,indent=2));print(json.dumps({'holes':len(holes),'total_area':total,'summary':summary},indent=2),flush=True)

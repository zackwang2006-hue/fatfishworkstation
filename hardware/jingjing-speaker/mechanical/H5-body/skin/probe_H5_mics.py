"""Healthy source: exact Blender first-hit surface, multiple-direction acoustic rays and full mechanical-envelope sampling."""
import bpy,json,numpy as np,math,hashlib
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
chars=[o for o in bpy.context.scene.objects if o.type=='MESH'and'source_object'in o];trees=[]
for o in chars:
 M=o.matrix_world.copy()
 for v in o.data.vertices:v.co=(M@v.co)*1.2
 o.matrix_world=Matrix.Identity(4);o.data.calc_loop_triangles();trees.append((o['source_object'],BVHTree.FromPolygons([v.co.copy()for v in o.data.vertices],[tuple(t.vertices)for t in o.data.loop_triangles],all_triangles=True)))
body=next(t for n,t in trees if n=='Body')
def first(origin,direction,distance=.2,source=None):
 hits=[]
 for n,t in trees:
  if source is not None and n!=source:continue
  p,no,i,d=t.ray_cast(Vector(origin)/1000,Vector(direction),distance)
  if p is not None:hits.append({'source':n,'point_mm':list(p*1000),'normal':list(no),'distance_mm':d*1000})
 return min(hits,key=lambda x:x['distance_mm'])if hits else None
def mechanical(T):
 # Full9x11x6 clamp and 4mm lower wire/strain-relief allocation.
 boxes=[('full_clip',[-1.5,-1.5,-4],[7.5,9.5,2]),('wire_exit',[.5,-4,-2.5],[5.5,1.75,1.5])];rows=[];worst=999;miss=0;external=0
 for name,lo,hi in boxes:
  vals=[]
  for u in np.linspace(lo[0],hi[0],5):
   for v in np.linspace(lo[1],hi[1],6):
    for w in [lo[2],hi[2]]:
     p=T[:3,:3]@np.array([u,v,w])+T[:3,3];front=first([p[0],-100,p[2]],[0,1,0],source='Body');back=first([p[0],100,p[2]],[0,-1,0],source='Body')
     if not front or not back:miss+=1;continue
     margin=min(p[1]-front['point_mm'][1],back['point_mm'][1]-p[1]);vals.append(margin);external+=margin<.25
  rows.append({'part':name,'minimum_directional_margin_mm':min(vals)if vals else None})
  if vals:worst=min(worst,min(vals))
 return {'minimum_margin':worst,'missing':miss,'exterior_samples':external,'parts':rows}
rows=[]
for half in [20.2,21,22,23,24,25]:
 for z in range(174,217,2):
  placements=[]
  for side in [-1,1]:
   h=first([half*side,-100,z],[0,1,0],source='Body')
   if not h:break
   P=np.array(h['point_mm']);n=np.array(h['normal']);n=n if n[1]<0 else -n
   # Try strictly forward and near-tangent orientation, but inspect every ray.
   w=np.array([0.,-1,0]);u=np.array([1.,0,0]);v=np.array([0.,0,1]);depth=3.8;T=np.eye(4);T[:3,:3]=np.stack([u,v,w],axis=1);T[:3,3]=P-w*depth-u*3-v*5.125
   mech=mechanical(T);hits=[]
   directions=[('forward',[0,-1,0]),('surface_normal',n)]
   for a in [-30,-15,15,30]:
    ar=math.radians(a);directions.extend([(f'horizontal_{a}',[math.sin(ar),-math.cos(ar),0]),(f'vertical_{a}',[0,-math.cos(ar),math.sin(ar)])])
   for name,d in directions:
    d=np.array(d);d=d/np.linalg.norm(d);hit=first(P+d*.05,d,.05);hits.append({'direction':name,'axis':d.tolist(),'hit':hit})
   minimum=min([h['hit']['distance_mm']+.05 for h in hits if h['hit']],default=50.)
   placements.append({'side':'left'if side<0 else'right','port_world_mm':P.tolist(),'source_surface_normal':n.tolist(),'outward_axis':w.tolist(),'board_local_to_world':T.tolist(),'actual_microphone_top_port_world_mm':(T[:3,:3]@np.array([3,5.125,1.1])+T[:3,3]).tolist(),'assembled_top_port_world_mm':(T[:3,:3]@np.array([3,5.125,1.25])+T[:3,3]).tolist(),'straight_duct_length_mm':2.7,'assembled_straight_air_path_mm':2.55,'duct_inner_diameter_mm':2.4,'full_mechanical_screen':mech,'outward_rays':hits,'minimum_outward_distance_mm':minimum})
  if len(placements)==2:
   spacing=np.linalg.norm(np.array(placements[0]['actual_microphone_top_port_world_mm'])-placements[1]['actual_microphone_top_port_world_mm']);rows.append({'half':half,'z':z,'actual_spacing':float(spacing),'minimum_both':min(p['full_mechanical_screen']['minimum_margin']for p in placements),'missing':sum(p['full_mechanical_screen']['missing']for p in placements),'minimum_outward_clearance':min(p['minimum_outward_distance_mm']for p in placements),'placements':placements})
rows.sort(key=lambda a:(a['missing'],a['minimum_both']<.25,a['minimum_outward_clearance']<10,-min(a['minimum_both'],a['minimum_outward_clearance'])));report={'status':'EXACT_SURFACE_AND_FULL_ENVELOPE_NECESSARY_SCREEN_NOT_PRINT_OR_ACOUSTIC_RELEASE','source_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'scale':1.2,'candidates':rows,'limits':['Exterior directional bounds cannot certify hollow cavity or remove internal artist layers.','Multiple acoustic rays include all source meshes; not a full-wave acoustic simulation.','Full fixture triangle crossings and actual preview are additional gates.']};(R/'evidence/H5-microphone-directional-probes.json').write_text(json.dumps(report,indent=2,default=lambda x:x.item()));print(json.dumps([{k:v for k,v in r.items()if k!='placements'}for r in rows[:15]],indent=2))

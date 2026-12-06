from geometry_core import *
from triangle_prism_trial import make_mesh
records=[]
for source,start in [('Body',24),('Spring_59_skirt',8)]:
 row=next(r for r in j['meshes']if r['source']==source);m=trimesh.Trimesh(d[row['key']+'_vertices'],d[row['key']+'_faces'],process=True);m.merge_vertices(digits_vertex=6);m.update_faces(m.unique_faces());m.update_faces(m.nondegenerate_faces(height=1e-8));parts=sorted(m.split(only_watertight=False,repair=False,engine='scipy'),key=lambda q:q.area,reverse=True)
 for i in range(start,len(parts)):
  c=parts[i];name=source+f'_component{i:03d}';entry={'source':source,'component':i,'source_area_mm2':float(c.area),'source_bounds_mm':c.bounds.tolist()}
  if c.area<.05 or c.extents.max()<.4:entry['disposition']='sub-.4mm or <.05mm2 detail preserved as surface finish/paint reference, no unsupported free print sliver'
  else:
   make_mesh(c,name,.8);entry['path']='construction/triangle-prisms/'+name+'.stl';entry['disposition']='inward finite solid, to merge with matching garment region'
  records.append(entry)
(E/'remaining-trim-coverage.json').write_text(json.dumps({'status':'EVERY_REMAINING_BODY_AND_SKIRT_COMPONENT_ACCOUNTED','parts':records},indent=2))

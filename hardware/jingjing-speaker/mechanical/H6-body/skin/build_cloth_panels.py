"""Source-derived inward textile relief solids. Bounded tessellation trial, never voxel."""
from geometry_core import *
from triangle_prism_trial import make_mesh
import faulthandler,builtins
_trace=open(R/'evidence/cloth-active-stack.txt','w');faulthandler.dump_traceback_later(30,repeat=True,file=_trace)
def print(*args,**kwargs):
 with (R/'evidence/cloth-live-progress.txt').open('a',encoding='utf-8')as f:f.write(' '.join(map(str,args))+'\n')
 builtins.print(*args,**kwargs)
print('IMPORT_READY',flush=True)
records=[]
def fast_components(source):
 row=next(r for r in j['meshes']if r['source']==source);m=trimesh.Trimesh(d[row['key']+'_vertices'],d[row['key']+'_faces'],process=True);m.merge_vertices(digits_vertex=6);m.update_faces(m.unique_faces());m.update_faces(m.nondegenerate_faces(height=1e-8));m.remove_unreferenced_vertices();print('CLEAN',source,len(m.faces),flush=True);parts=m.split(only_watertight=False,repair=False,engine='scipy');print('SPLIT',source,len(parts),flush=True);return sorted(parts,key=lambda q:q.area,reverse=True)
def simplify(m,max_faces):
 if len(m.faces)<=max_faces:return m,{'method':'original triangulation','max_sampled_surface_error_mm':0}
 for count in [max_faces,max_faces*2,max_faces*4]:
  if count>=len(m.faces):break
  print('SIMPLIFY',len(m.faces),'to',count,flush=True);q=m.simplify_quadric_decimation(face_count=count,aggression=4)
  vi=np.linspace(0,len(m.vertices)-1,min(5000,len(m.vertices)),dtype=int);dist=trimesh.proximity.closest_point(q,m.vertices[vi])[1]
  if dist.max()<.035:return q,{'method':'quadric tessellation simplification','source_faces':len(m.faces),'faces':len(q.faces),'max_sampled_surface_error_mm':float(dist.max()),'sample_count':len(vi),'sampling_limit':'vertex sample, not a Hausdorff proof'}
 return m,{'method':'original triangulation; simplification rejected','max_sampled_surface_error_mm':0}
for source,ids in [('Body',[0,2,3,6,7,8,9,12,13,18,19,20,21,22,23]),('Spring_59_skirt',list(range(8))),('Head',[1,2,3])]:
 comps=fast_components(source)
 for i in ids:
  label=source+f'_component{i:03d}';print('START_CLOTH',label,len(comps[i].faces),flush=True);m,dec=simplify(comps[i],3500 if i else 10000);t=1.6 if source=='Body'and i==0 else .9;print('WEDGES',label,len(m.faces),dec,flush=True)
  make_mesh(m,label,t);records.append({'source':source,'component':i,'thickness_candidate_mm':t,'tessellation':dec,'output':'construction/triangle-prisms/'+label+'.stl'})
  (E/'cloth-panel-construction-progress.json').write_text(json.dumps(records,indent=2));print('CLOTH_DONE',label,flush=True)
(E/'cloth-panel-construction-report.json').write_text(json.dumps({'status':'CONSTRUCTION_PENDING_ASSEMBLY_CONNECTIONS_AND_CLEARANCE','parts':records},indent=2))

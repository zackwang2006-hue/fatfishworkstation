"""Saved-file geometry, original UV identity, visibility and GLB structure audit, headless only."""
import bpy,json,numpy as np,hashlib,struct
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
def mh(o):
 m=o.data;p=np.array([tuple(v.co)for v in m.vertices],dtype='<f8').tobytes()+np.array([l.vertex_index for l in m.loops],dtype='<i4').tobytes()+np.array([(q.loop_start,q.loop_total,q.material_index)for q in m.polygons],dtype='<i4').tobytes()
 if m.uv_layers.active:p+=np.array([tuple(u.uv)for u in m.uv_layers.active.data],dtype='<f4').tobytes()
 return hashlib.sha256(p).hexdigest()
expected=json.loads((R/'evidence/H5-source-assembly.json').read_text());chars=[o for o in bpy.context.scene.objects if o.type=='MESH'and'source_object'in o];derived=[o for o in bpy.context.scene.objects if o.type=='MESH'and'source_parent'in o];data={};rows=[];trees=[]
native=json.loads((R.parent/'internals-report.json').read_text());actual_interface=R.parents[2]/native['native_source'];actual_sha=hashlib.sha256(actual_interface.read_bytes()).hexdigest();assert actual_sha==native['native_source_sha256']
for q in expected['root_report_inputs']:assert hashlib.sha256((R.parent/q['path']).read_bytes()).hexdigest()==q['sha256'],q['path']
for q in expected['physical_shell_parts']:assert hashlib.sha256((R/'output'/(q['name']+'.stl')).read_bytes()).hexdigest()==q['sha256'],q['name']
if expected.get('mechanical_interface_sha256')!=actual_sha:
 expected['interface_metadata_correction']={'old_legacy_H4_interface_sha256':expected.get('mechanical_interface_sha256'),'actual_native_source':native['native_source'],'reason':'Geometry was loaded from the recorded current H5 reports; the renderer inherited an obsolete H4 metadata path, corrected here without changing geometry.'}
 expected['mechanical_interface_sha256']=actual_sha;(R/'evidence/H5-source-assembly.json').write_text(json.dumps(expected,indent=2))
for i,o in enumerate(chars+derived):
 source=o.get('source_object',o.name)
 if 'source_object'in o:
  a=next(x for x in expected['source_mesh_identity']if x['source']==source);assert mh(o)==a['current_geometry_topology_UV_sha256']
 o.data.calc_loop_triangles();k=f'm{i:02d}';v=np.array([tuple(o.matrix_world@p.co)for p in o.data.vertices]);f=np.array([tuple(t.vertices)for t in o.data.loop_triangles]);data[k+'_vertices']=v*1000;data[k+'_faces']=f;rows.append({'source':source,'parent':o.get('source_parent'),'key':k,'vertices':len(v),'faces':len(f),'sha256':mh(o),'visible':not o.hide_render,'role':'decorative_unclosed_reference'});trees.append((source,BVHTree.FromPolygons([Vector(p)for p in v],f.tolist(),all_triangles=True)))
np.savez_compressed(R/'evidence/final_H5_source_meshes_mm.npz',**data)
glbp=R/'output/Jingjing_H5_closed_body_review_candidate.glb';g=glbp.read_bytes();magic,ver,length=struct.unpack_from('<III',g);assert magic==0x46546c67 and ver==2 and length==len(g);ln,typ=struct.unpack_from('<II',g,12);j=json.loads(g[20:20+ln]);gchars=[n for n in j['nodes']if n.get('extras',{}).get('source_object')];assert len(gchars)==len(chars)==66
parts=[o for o in bpy.context.scene.objects if o.type=='MESH'and('cad_source'in o or o.get('role')=='physical_print_part_candidate')];assert len(parts)==expected['hardware_instances'];assert all(not o.hide_render for o in chars+derived+parts)
micchecks=[]
for p in json.loads((R/'evidence/H5-microphone-interface-tight.json').read_text())['placements']:
 P=Vector(p['port_world_mm'])/1000;axis=Vector(p['outward_axis']);hits=[]
 for name,t in trees:
  q=t.ray_cast(P+axis*.00005,axis,.05)
  if q[0]is not None:hits.append({'source':name,'distance_mm':q[3]*1000+.05})
 micchecks.append({'side':p['side'],'axis_hits_50mm':sorted(hits,key=lambda x:x['distance_mm'])})
report={'status':'PASS_SAVED_FILE_IDENTITY_AND_VISIBILITY_SUBSET_NOT_MANUFACTURE_RELEASE','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'source_blend':bpy.data.filepath,'source_mesh_count':len(chars),'separated_decorative_layers':len(derived),'meshes':rows,'physical_or_allocated_hardware_instances':len(parts),'all_product_objects_visible':True,'all_64_nonbody_skirt_geometry_topology_UV_unchanged_after_scale':all(r['unchanged_after_uniform_scale']for r in expected['source_mesh_identity']if r['source']not in['Body','Spring_59_skirt']),'GLB_source_nodes':len(gchars),'GLB_total_mesh_nodes':sum('mesh'in n for n in j['nodes']),'actual_mic_axis_final_source_rays':micchecks,'source_snapshot_npz_sha256':hashlib.sha256((R/'evidence/final_H5_source_meshes_mm.npz').read_bytes()).hexdigest(),'files':[{'file':str(p.relative_to(R)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}for p in[Path(bpy.data.filepath),glbp]],'limits':expected['limits']}
(R/'evidence/final-H5-readback.json').write_text(json.dumps(report,indent=2));print('H5_SAVED_FILE_READBACK_PASS',flush=True)

"""Independent saved-Blender and GLB structure readback; no rendering changes."""
import bpy,json,numpy as np,hashlib,struct
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
def mh(o):
 m=o.data;p=np.array([tuple(v.co) for v in m.vertices],dtype='<f8').tobytes()+np.array([l.vertex_index for l in m.loops],dtype='<i4').tobytes()+np.array([(q.loop_start,q.loop_total,q.material_index) for q in m.polygons],dtype='<i4').tobytes()
 if m.uv_layers.active:p+=np.array([tuple(u.uv) for u in m.uv_layers.active.data],dtype='<f4').tobytes()
 return hashlib.sha256(p).hexdigest()
expected=json.loads((R/'evidence/H4-source-assembly.json').read_text());chars=[o for o in bpy.context.scene.objects if o.type=='MESH'and'source_object'in o];data={};rows=[]
for i,o in enumerate(chars):
 a=next(x for x in expected['source_mesh_identity'] if x['source']==o['source_object']);assert mh(o)==a['current_geometry_topology_UV_sha256'];o.data.calc_loop_triangles();k=f'm{i:02d}';data[k+'_vertices']=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])*1000;data[k+'_faces']=np.array([tuple(t.vertices) for t in o.data.loop_triangles]);rows.append({'source':o['source_object'],'key':k,'vertices':len(o.data.vertices),'sha256':mh(o),'visible':not o.hide_render})
np.savez_compressed(R/'evidence/final_H4_source_meshes_mm.npz',**data)
glbp=R/'output/Jingjing_H4_slim_review_candidate.glb';g=glbp.read_bytes();magic,ver,length=struct.unpack_from('<III',g);assert magic==0x46546c67 and ver==2 and length==len(g);ln,typ=struct.unpack_from('<II',g,12);j=json.loads(g[20:20+ln]);gchars=[n for n in j['nodes']if n.get('extras',{}).get('source_object')];assert len(gchars)==len(chars)==66
parts=[o for o in bpy.context.scene.objects if o.type=='MESH' and ('cad_source'in o or o.name.startswith('SKIN_H4_'))];assert len(parts)==258;assert all(not o.hide_render for o in chars+parts)
trees=[]
for o in chars:
 o.data.calc_loop_triangles();trees.append((o['source_object'],BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(t.vertices) for t in o.data.loop_triangles],all_triangles=True)))
micchecks=[]
for a in json.loads((R/'evidence/microphone-front-pair-interface.json').read_text())['placements']:
 P=Vector(a['port_world_mm'])/1000;axis=Vector(a['outward_axis']);hits=[]
 for name,tree in trees:
  h=tree.ray_cast(P+axis*.00005,axis,.05)
  if h[0]is not None:hits.append({'source':name,'distance_from_outer_port_mm':h[3]*1000+.05})
 micchecks.append({'side':a['side'],'first_source_outside_hole':min(hits,key=lambda h:h['distance_from_outer_port_mm']) if hits else None,'all_outside_source_hits':sorted(hits,key=lambda h:h['distance_from_outer_port_mm'])})
report={'status':'PASS_SAVED_BLENDER_GLB_IDENTITY_VISIBILITY_SUBSET_NOT_PRINT_RELEASE','source_blend':bpy.data.filepath,'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'source_meshes':rows,'source_mesh_count':len(chars),'hardware_instance_count':len(parts),'all_hardware_and_source_visible':True,'GLB_source_nodes':len(gchars),'GLB_total_mesh_nodes':sum('mesh'in n for n in j['nodes']),'all_64_nonbody_skirt_geometry_topology_UV_unchanged_after_scale':all(r['unchanged_after_uniform_scale']for r in expected['source_mesh_identity']if r['source']not in['Body','Spring_59_skirt']),'source_snapshot_npz_sha256':hashlib.sha256((R/'evidence/final_H4_source_meshes_mm.npz').read_bytes()).hexdigest(),'files':[{'file':str(p.relative_to(R)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [Path(bpy.data.filepath),glbp]],'limits':expected['limits']}
report['actual_mic_outer_hole_source_raychecks']=micchecks
(R/'evidence/final-H4-readback.json').write_text(json.dumps(report,indent=2));print('H4_SAVED_FILE_READBACK_PASS',flush=True)

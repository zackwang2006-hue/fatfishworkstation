"""Fresh-process readback, retaining original source NPZ and all five shell bytes."""
import bpy,numpy as np,json,hashlib,struct
from pathlib import Path
R=Path(__file__).resolve().parent;E=R/'evidence';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
def mh(o):
 m=o.data;p=np.array([tuple(v.co)for v in m.vertices],dtype='<f8').tobytes()+np.array([v.vertex_index for v in m.loops],dtype='<i4').tobytes()+np.array([(v.loop_start,v.loop_total,v.material_index)for v in m.polygons],dtype='<i4').tobytes()
 for uv in m.uv_layers:p+=uv.name.encode()+np.array([tuple(v.uv)for v in uv.data],dtype='<f4').tobytes()
 p+=np.array(o.matrix_world,dtype='<f8').tobytes()+json.dumps([m.name if m else None for m in o.data.materials]).encode();return hashlib.sha256(p).hexdigest()
sync=json.loads((E/'final-four-low-parts-scene-sync.json').read_text());report=json.loads((E/'H5-source-assembly.json').read_text())
for n,h in sync['protected_scene_mesh_geometry_UV_matrix_material_hashes'].items():assert mh(bpy.data.objects[n])==h,n
for q in sync['changes']:assert mh(bpy.data.objects[q['name']])==q['new_mesh_matrix_UV_material_sha256'],q['name']
for n,h in sync['shell_STL_hashes_unchanged'].items():assert sha(R/'output'/(n+'.stl'))==h
for q in sync['root_report_inputs']:assert sha(R.parent/q['path'])==q['sha256']
assert sha(R.parents[2]/'requirements/h1d-mechanical-interface.json')==sync['native_interface_sha256']
hist=R/sync['history'];old=json.loads((hist/'evidence/final-H5-readback.json').read_text());assert sha(E/'final_H5_source_meshes_mm.npz')==old['source_snapshot_npz_sha256']
glbp=R/'output/Jingjing_H5_closed_body_review_candidate.glb';g=glbp.read_bytes();magic,ver,length=struct.unpack_from('<III',g);assert magic==0x46546c67 and ver==2 and length==len(g);ln,typ=struct.unpack_from('<II',g,12);j=json.loads(g[20:20+ln]);gn=[n for n in j['nodes']if n.get('extras',{}).get('source_object')];assert len(gn)==66
parts=[o for o in bpy.context.scene.objects if o.type=='MESH'and('cad_source'in o or o.get('role')=='physical_print_part_candidate')];assert len(parts)==old['physical_or_allocated_hardware_instances']
assert all(not o.hide_render for o in bpy.context.scene.objects if o.type=='MESH'and('source_object'in o or 'source_parent'in o or 'cad_source'in o or o.get('role')=='physical_print_part_candidate'))
files=[{'file':str(p.relative_to(R)),'bytes':p.stat().st_size,'sha256':sha(p)}for p in[Path(bpy.data.filepath),glbp]];assert files==sync['files']
sync['status']='PASS_FOUR_RELOCATIONS_FOUR_QUANTIZED_ENVELOPES_AND_FRESH_FILE_READBACK';sync['fresh_readback_file']='evidence/final-H5-readback.json';(E/'final-four-low-parts-scene-sync.json').write_text(json.dumps(sync,indent=2))
old['files']=files;old['source_blend']=bpy.data.filepath;old['final_native_four_low_component_sync']={'status':'PASS_FRESH_PROCESS_GEOMETRY_UV_MATRIX_IDENTITY_READBACK','native_interface_sha256':sync['native_interface_sha256'],'sync_report_sha256':sha(E/'final-four-low-parts-scene-sync.json'),'protected_meshes':len(sync['protected_scene_mesh_geometry_UV_matrix_material_hashes']),'five_shell_STLs_byte_identical':True,'source_NPZ_byte_identical':True,'changed_objects':[{'name':x['name'],'kind':x['change_kind']}for x in sync['changes']]};old['GLB_total_mesh_nodes']=sum('mesh'in n for n in j['nodes']);old['root_report_inputs']=sync['root_report_inputs'];(E/'final-H5-readback.json').write_text(json.dumps(old,indent=2));print('FINAL_FOUR_LOW_PARTS_READBACK_PASS',flush=True)

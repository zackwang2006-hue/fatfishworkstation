"""Read saved I3 without mutation; retain earlier inspection evidence."""
import bpy, json, hashlib, struct
import numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
assert Path(bpy.data.filepath).name=='Jingjing_H3I_I3_review_candidate.blend'
code=(ROOT/'inspect_edited_skin.py').read_text(encoding='utf-8').replace("ROOT/'evidence/edited_skin_meshes", "ROOT/'evidence-delivery/I3-readback-meshes")
exec(compile(code,str(ROOT/'inspect_edited_skin.py'),'exec'))
meta=json.loads((ROOT/'evidence-delivery/I3-readback-meshes.json').read_text())
current=np.load(ROOT/'evidence-delivery/I3-readback-meshes.npz')
previous=np.load(ROOT/'evidence-delivery/edited_skin_meshes.npz')
previous_meta=json.loads((ROOT/'evidence-delivery/edited_skin_meshes.json').read_text())
same=[]
for r in meta['meshes']:
 if r['source']=='SKIN_rear_transition_adapter_candidate': continue
 p=next(x for x in previous_meta['meshes'] if x['source']==r['source'])
 same.append({'source':r['source'],'vertices_equal':bool(np.array_equal(current[r['key']+'_vertices'],previous[p['key']+'_vertices'])),'triangles_equal':bool(np.array_equal(current[r['key']+'_faces'],previous[p['key']+'_faces']))})
source=np.load(ROOT/'input/R3e_actual_meshes.npz');sm=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text())
head=next(r for r in meta['meshes'] if r['source']=='Head'); sh=next(r for r in sm['meshes'] if r['source']=='Head')
head_delta=float(np.abs(current[head['key']+'_vertices']-source[sh['key']+'_vertices']*1.2).max())
glb=ROOT/'output-delivery/Jingjing_H3I_I3_review_candidate.glb';raw=glb.read_bytes();magic,version,length=struct.unpack_from('<4sII',raw);jn,jt=struct.unpack_from('<II',raw,12);g=json.loads(raw[20:20+jn]);adapter_nodes=[n for n in g['nodes'] if n.get('name')=='SKIN_rear_transition_adapter_candidate'];assert len(adapter_nodes)==1
adapter_triangles=sum(g['accessors'][p['indices']]['count']//3 for p in g['meshes'][adapter_nodes[0]['mesh']]['primitives'])
cad=[o for o in bpy.context.scene.objects if 'cad_source' in o]; phys=[o for o in cad if o.get('kind') not in ['keepout','reservation','clearance']]
checks={'background':bool(bpy.app.background),'autoexec_disabled':not bpy.context.preferences.filepaths.use_scripts_auto_execute,'character_mesh_count_66':len(same)==66,'all_character_vertices_and_faces_unchanged_since_preclearance':all(x['vertices_equal'] and x['triangles_equal'] for x in same),'Head_uniform_1p20_scale_error_below_0p00005mm':head_delta<.00005,'CAD_instances_62':len(cad)==62,'physical_CAD_instances_56':len(phys)==56,'reference_vs_skin_surface_hits_zero':not meta['reference_vs_skin_BVH_overlap_candidates'],'GLB_binary_header_and_length':magic==b'glTF' and version==2 and length==len(raw),'GLB_adapter_4616_triangles':adapter_triangles==4616}
report={'status':'PASS_SAVED_FILE_READBACK_SUBSET_NOT_COMPLETE_PRINTABLE_OR_FIT_RELEASE','checks':checks,'all_checks_pass':all(checks.values()),'head_max_uniform_scale_error_mm':head_delta,'source_char_geometry_comparison':same,'adapter_GLb_triangles':adapter_triangles,'GLB_nodes':len(g['nodes']),'GLB_meshes':len(g['meshes']),'outputs':[{'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [Path(bpy.data.filepath),glb]],'limitations':['Only final main adapter has independent closed-solid/56-reference nominal intersection review.','Original skin and bottom/interface joins remain open; not a complete printable housing.','Source-skin BVH zero intersections is not containment, wall thickness, full PCB layout or manufacture approval.']}
(ROOT/'evidence-delivery/I3-native-readback.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
assert all(checks.values()),checks
print('I3_NATIVE_READBACK_PASS',json.dumps(checks),flush=True)

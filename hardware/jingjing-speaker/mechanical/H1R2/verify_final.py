"""Independent read-back: mesh identity, A1 retained body, final GLB container."""
import bpy,numpy as np,json,hashlib,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
EXPECTED_SOURCE='b9326bcc62988be97a22d3ef73c8401121dfbd321a5bfca95a84238d3052602a'
EXPECTED_OLD='db5d6d8a8aab07e0cf27c5662f43fef9441f88d4ac0ac1276d21c29c2b25bf7b'
baseline=json.loads((ROOT/'evidence/A_iteration1_meshes.json').read_text(encoding='utf-8'));arrays=np.load(ROOT/'evidence/A_iteration1_meshes.npz');rows_by_source={x['source']:x for x in baseline['meshes']}
a2=json.loads((ROOT/'evidence/candidate_A2.json').read_text(encoding='utf-8'));fp_by_source={x['source']:x for x in a2['mesh_provenance']};modified=set(a2['front_hair_revision']['objects']);checks=[]
for o in [o for o in bpy.context.scene.objects if o.type=='MESH' and 'source_object' in o]:
 name=o['source_object'];row=rows_by_source[name];v=np.array([tuple(o.matrix_world@x.co) for x in o.data.vertices])*1000;old=arrays[row['key']+'_vertices'];max_delta=float(np.abs(v-old).max());t=hashlib.sha256();u=hashlib.sha256()
 for p in o.data.polygons:t.update(struct.pack('<I',len(p.vertices)));t.update(struct.pack('<'+'I'*len(p.vertices),*p.vertices))
 for layer in o.data.uv_layers:
  for p in layer.data:u.update(struct.pack('<ff',*p.uv))
 topology_ok=t.hexdigest()==fp_by_source[name]['topology'];uv_ok=u.hexdigest()==fp_by_source[name]['uv'];unchanged=max_delta<1e-9
 assert topology_ok and uv_ok
 if name not in modified:assert unchanged,name
 checks.append({'source':name,'vertices':len(v),'triangles':row['triangles'],'A1_max_coordinate_delta_mm':max_delta,'A1_coordinates_identical':unchanged,'topology_matches_fresh_original_source_bake':topology_ok,'UV_matches_source':uv_ok})
source_hash=hashlib.sha256((ROOT.parent/'source/tegnike-DeepSeek-chan.blend').read_bytes()).hexdigest();old_hash=hashlib.sha256((ROOT.parent/'H1/output/Jingjing_H1_source_derived_Q.blend').read_bytes()).hexdigest();assert source_hash==EXPECTED_SOURCE and old_hash==EXPECTED_OLD
g=(ROOT/'output/Jingjing_H1R2_A2_appearance_candidate.glb').read_bytes();magic,version,length=struct.unpack_from('<III',g);assert magic==0x46546C67 and version==2 and length==len(g);chunk,kind=struct.unpack_from('<II',g,12);assert kind==0x4E4F534A;doc=json.loads(g[20:20+chunk]);glb_meshes=len(doc.get('meshes',[]));assert glb_meshes==66
report={'status':'GEOMETRY_PROVENANCE_READBACK_PASS_APPEARANCE_PENDING_USER','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'source_original_unchanged':source_hash==EXPECTED_SOURCE,'old_H1_unchanged':old_hash==EXPECTED_OLD,'mesh_count':len(checks),'vertices':sum(x['vertices'] for x in checks),'changed_meshes_only':sorted(x['source'] for x in checks if not x['A1_coordinates_identical']),'critical_body_head_skirt_identical_to_hardware_snapshot':all(x['A1_coordinates_identical'] for x in checks if x['source'] in ['Body','Head','Spring_59_skirt']),'glb':{'bytes':len(g),'container_version':version,'meshes':glb_meshes,'images':len(doc.get('images',[])),'units':'meters; GLTF export_yup=true'},'checks':checks,'limitations':['Preserved mesh topology/UV does not demonstrate watertightness or printability.','Hardware necessary-envelope screening may refer to unchanged Body/Head/Skirt only; not an installation clearance approval.','Source head is open and character surfaces overlap; no engineered internal shell in R2.']}
(ROOT/'evidence/final-independent-readback.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FINAL_READBACK_PASS '+str(len(checks))+' meshes; Body/Head/Skirt exactly unchanged from A1',flush=True)

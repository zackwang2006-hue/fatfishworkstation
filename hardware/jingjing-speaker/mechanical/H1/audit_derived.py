"""Reopen the saved H1 .blend headlessly and audit actual source-mesh identity."""
import bpy, hashlib, json, struct
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output'; EVI=ROOT/'evidence'
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
scene=bpy.data.scenes['H1_SourceDerived_Q_220mm']
source_scene=bpy.data.scenes['SOURCE_RestPose_Comparison']
objects=[o for o in scene.objects if o.type=='MESH' and 'source_object' in o]
sources={o['source_object']:o for o in source_scene.objects if o.type=='MESH' and 'source_object' in o}

def fingerprint(mesh):
    topology=hashlib.sha256()
    for face in mesh.polygons:
        topology.update(struct.pack('<I',len(face.vertices)))
        topology.update(struct.pack('<'+'I'*len(face.vertices),*face.vertices))
    uv=hashlib.sha256()
    for layer in mesh.uv_layers:
        uv.update(layer.name.encode('utf-8'))
        for point in layer.data: uv.update(struct.pack('<ff',*point.uv))
    return {'vertices':len(mesh.vertices),'faces':len(mesh.polygons),'topology_sha256':topology.hexdigest(),'uv_sha256':uv.hexdigest(),'uv_layers':[u.name for u in mesh.uv_layers]}

rows=[]
for obj in objects:
    src=sources[obj['source_object']]
    before=fingerprint(src.data); after=fingerprint(obj.data)
    rows.append({'source':src['source_object'],'derived':obj.name,'original':before,'derived_mesh':after,'connectivity_and_uv_preserved':before==after})
pts=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
mn=Vector([min(p[i] for p in pts) for i in range(3)]); mx=Vector([max(p[i] for p in pts) for i in range(3)])
images={n.image.name:n.image for o in objects for m in o.data.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
blob=(OUT/'Jingjing_H1_source_derived_Q.glb').read_bytes()
magic,version,total=struct.unpack_from('<4sII',blob); length,chunk_type=struct.unpack_from('<II',blob,12)
assert magic==b'glTF' and version==2 and total==len(blob) and chunk_type==0x4E4F534A
gltf=json.loads(blob[20:20+length].decode('utf-8'))
character_nodes=[n for n in gltf.get('nodes',[]) if n.get('extras',{}).get('source_object')]
report={'status':'PASS_SOURCE_DERIVATION_AND_EXPORT_ONLY_NOT_MANUFACTURABILITY','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'version':bpy.app.version_string,'active_scene':bpy.context.scene.name,'scene_names':[s.name for s in bpy.data.scenes],'source_mesh_count':len(sources),'derived_mesh_count':len(objects),'derived_vertices':sum(len(o.data.vertices) for o in objects),'all_connectivity_and_uv_preserved':all(r['connectivity_and_uv_preserved'] for r in rows),'bounds_mm':{'min':[round(v*1000,3) for v in mn],'max':[round(v*1000,3) for v in mx],'size':[round(v*1000,3) for v in mx-mn]},'textures':[{'name':im.name,'size':list(im.size),'packed':bool(im.packed_file or im.packed_files)} for im in images.values()],'automatic_text_modules':[t.name for t in bpy.data.texts if t.use_module],'glb':{'bytes':len(blob),'mesh_nodes':len(character_nodes),'mesh_count':len(gltf.get('meshes',[])),'image_count':len(gltf.get('images',[])),'all_images_embedded':all('bufferView' in im for im in gltf.get('images',[])),'unit':'meters; glTF Y-up'},'source_file_sha256':hashlib.sha256((ROOT.parent/'source/tegnike-DeepSeek-chan.blend').read_bytes()).hexdigest(),'mesh_identity':rows,'not_tested':['User visual acceptance','Watertightness / printable shell','Wall thickness / clearance / assembly','PCB and chamber fit / collisions','Thermal and acoustic performance']}
assert len(objects)==66 and report['derived_vertices']==54068
assert report['all_connectivity_and_uv_preserved'] and len(character_nodes)==66
assert not report['automatic_text_modules'] and report['glb']['all_images_embedded']
assert report['source_file_sha256']=='b9326bcc62988be97a22d3ef73c8401121dfbd321a5bfca95a84238d3052602a'
(EVI/'audit-derived.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('H1_AUDIT_PASS '+json.dumps({k:report[k] for k in ['background','autoexec','active_scene','derived_mesh_count','derived_vertices','all_connectivity_and_uv_preserved','bounds_mm','glb']},ensure_ascii=False))

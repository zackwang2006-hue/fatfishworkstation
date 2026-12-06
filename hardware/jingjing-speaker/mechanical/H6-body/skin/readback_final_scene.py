import bpy,json,hashlib,struct,numpy as np
from pathlib import Path
R=Path(__file__).resolve().parent;O=R/'output';E=R/'evidence';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
idx=json.loads((R/'current-print-parts.json').read_text());build=json.loads((E/'final-scene-build.json').read_text());assert build['print_index_sha256']==sha(R/'current-print-parts.json')
def art_hash(o):
 m=o.data;v=np.array([x.co[:]for x in m.vertices],dtype='<f4');f=np.array([i for p in m.polygons for i in p.vertices],dtype='<i4');uv=np.array([x.uv[:]for x in m.uv_layers.active.data],dtype='<f4')if m.uv_layers.active else np.empty(0,dtype='<f4');return {'geometry_sha256':hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest(),'uv_sha256':hashlib.sha256(uv.tobytes()).hexdigest(),'matrix_world':[[float(x)for x in row]for row in o.matrix_world]}
art=[]
for name,old in build['source_art_before'].items():
 o=bpy.data.objects[name];now=art_hash(o);assert now==old,name;assert o.hide_render;art.append({'name':name,'geometry_uv_matrix_unchanged':True,'sha256':now['geometry_sha256']})
parts=[];allv=[]
for row in idx['print_parts']:
 objs=[o for o in bpy.context.scene.objects if o.get('part_id')==row['id']];assert len(objs)==1;obj=objs[0];p=R/row['path'];assert sha(p)==row['sha256']==obj['source_stl_sha256'];raw=p.read_bytes()
 if raw[:5].lower()==b'solid':coords=np.array([[float(x)for x in l.split()[1:]]for l in raw.decode('ascii').splitlines()if l.strip().startswith('vertex')])
 else:
  dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')]);coords=np.frombuffer(raw,dtype=dt,offset=84,count=struct.unpack_from('<I',raw,80)[0])['v'].reshape(-1,3)
 v,ix=np.unique(coords,axis=0,return_inverse=True);actual=np.array([obj.matrix_world@x.co for x in obj.data.vertices])*1000;assert len(v)==len(actual);error=float(np.max(np.linalg.norm(v-actual,axis=1)));assert error<.0001,(row['id'],error);faces=np.array([p.vertices[:]for p in obj.data.polygons]);assert np.array_equal(faces,ix.reshape(-1,3));allv.append(actual);parts.append({'id':row['id'],'logical_id':row['logical_id'],'source_sha256':sha(p),'vertices':len(v),'triangles':len(faces),'max_import_quantization_mm':error,'assembled_transform_identity':bool(np.allclose(np.array(obj.matrix_world),np.eye(4))), 'uv_layers':len(obj.data.uv_layers)})
images=[];lazy_loaded_images=[]
for im in bpy.data.images:
 if im.source=='FILE'and bool(im.packed_file or len(im.packed_files)):
  if not im.has_data:
   assert len(im.pixels)>0,('empty packed image',im.name)
   first=float(im.pixels[0]);lazy_loaded_images.append({'name':im.name,'loaded_from_packed_bytes':True,'first_channel':first})
  assert im.has_data,('packed pixels failed to load',im.name);images.append({'name':im.name,'packed':True,'size':list(im.size)})
(E/'packed-texture-lazy-load-review.json').write_text(json.dumps({'reason':'Blender may reopen packed images without decoding pixels until their first access. Assert packed bytes, force pixel access, then assert loaded data. No model or texture mutation.','loaded_images':lazy_loaded_images},indent=2))
used_texture_nodes=[]
for obj in bpy.context.scene.objects:
 if not obj.get('physical_print_part'):continue
 for mat in obj.data.materials:
  if not mat or not mat.use_nodes:continue
  for node in mat.node_tree.nodes:
   if node.type=='TEX_IMAGE':
    assert node.image and node.image.has_data,(obj.name,mat.name,'missing texture pixels')
    assert node.image.packed_file or len(node.image.packed_files),(obj.name,mat.name,'external texture dependency')
    used_texture_nodes.append({'object':obj.name,'material':mat.name,'image':node.image.name})
engineering=[]
for obj in bpy.context.scene.objects:
 if not(obj.get('physical_engineering_or_envelope')or obj.get('physical_hardware')):continue
 p=Path(obj['source_stl_path']);assert sha(p)==obj['source_stl_sha256'],obj.name
 if obj.get('cad_source_report'):assert sha(Path(obj['cad_source_report']))==obj['cad_source_report_sha256']
 assert np.allclose(np.array(obj.matrix_world),np.eye(4)),obj.name
 engineering.append({'name':obj.name,'source_path':str(p),'source_sha256':sha(p),'assembled_transform_identity':True,'role':obj.get('engineering_role','purchased_magnet')})
assert len(engineering)==build['engineering_objects']
for bind in build['engineering_report_bindings']:assert sha(Path(bind['path']))==bind['sha256']
(E/'final-H6-engineering-readback.json').write_text(json.dumps({'status':'PASS_SOURCE_BINDINGS_AND_ASSEMBLED_TRANSFORMS','blend_sha256':sha(O/'Jingjing_H6_print_parts_review_candidate.blend'),'index_sha256':sha(R/'current-print-parts.json'),'engineering_and_magnet_nodes':engineering,'used_print_texture_nodes':used_texture_nodes,'limitations':'Engineering source hashes and saved transforms are checked here; independent geometric collision and mass review remains separate.'},indent=2))
glb=O/'Jingjing_H6_print_parts_review_candidate.glb';data=glb.read_bytes();magic,version,length=struct.unpack_from('<4sII',data);assert magic==b'glTF'and version==2 and length==len(data);n,typ=struct.unpack_from('<II',data,12);g=json.loads(data[20:20+n].decode('utf8'));assert all('uri'not in im and'bufferView'in im for im in g.get('images',[]));gn=[n for n in g['nodes']if n.get('extras',{}).get('physical_print_part')];assert len(gn)==13
glb_part_topology=[]
for node in gn:
 pid=node['extras']['part_id'];expected=next(p for p in parts if p['id']==pid);primitives=g['meshes'][node['mesh']]['primitives'];assert all(p.get('mode',4)==4 for p in primitives)
 triangles=sum(g['accessors'][p['indices']]['count']//3 for p in primitives);assert triangles==expected['triangles'],(pid,'GLB triangle count',triangles,expected['triangles'])
 assert node['extras']['source_stl_sha256']==expected['source_sha256']
 glb_part_topology.append({'id':pid,'triangle_count':triangles,'source_hash_matches':True,'material_primitives':len(primitives)})
(E/'final-H6-GLB-part-topology.json').write_text(json.dumps({'scope':'All indexed print nodes retain their source binding and triangle count after material/UV splitting. This is not an independent continuous surface-distance proof.','glb_sha256':sha(glb),'parts':glb_part_topology},indent=2))
face=[m for m in g.get('materials',[])if m.get('name','').startswith('H6_visible_original_face_painted_on_actual_solid')];assert len(face)==1 and'KHR_materials_unlit'in face[0].get('extensions',{})and'baseColorTexture'in face[0].get('pbrMetallicRoughness',{}),'Face paint must be an actual embedded unlit color texture in GLB'
selection=json.loads((E/'scene-export-object-selection.json').read_text());mesh_nodes=[n for n in g['nodes']if'mesh'in n];assert set(n['name']for n in mesh_nodes)==set(selection['exported_names']);assert not any(n.get('extras',{}).get('reference_only_not_printable')for n in g['nodes'])
report={'status':'PASS_SAVED_BLEND_AND_GLB_SOURCE_BINDING_REVIEW_SCOPE','blend_sha256':sha(O/'Jingjing_H6_print_parts_review_candidate.blend'),'glb_sha256':sha(glb),'index_sha256':sha(R/'current-print-parts.json'),'physical_print_part_count':len(parts),'physical_parts':parts,'unchanged_art_reference_count':len(art),'unchanged_art_reference':art,'art_reference_hidden_not_rendered':True,'packed_images':images,'glb_embedded_images':len(g.get('images',[])),'glb_physical_print_nodes':len(gn),'glb_mesh_count':len(g.get('meshes',[])),'print_geometry_bounds_mm':[np.vstack(allv).min(0).tolist(),np.vstack(allv).max(0).tolist()],'background':bpy.app.background,'autoexec_enabled':bpy.context.preferences.filepaths.use_scripts_auto_execute,'limits':['Geometry/UV/source bindings and embedded assets verified; no printer, assembly, acoustic or thermal qualification is implied.','GLB vertices retain float quantization bounded above; authoritative print geometry is the individual STL index.']};(E/'final-H6-readback.json').write_text(json.dumps(report,indent=2));print('H6_READBACK_PASS',len(parts),len(art),len(images),flush=True)

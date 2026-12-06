"""Exercise the actual Blender exporter on the opaque painted face texture."""
import bpy,json,struct,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent;out=R/'construction/face-texture-interop';out.mkdir(parents=True,exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_plane_add(size=1);o=bpy.context.object
m=bpy.data.materials.new('H6_visible_original_face_painted_on_actual_solid');m.use_nodes=True;m.node_tree.nodes.clear()
t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(R/'output/H6_original_face_paint_opaque.png'));t.image.pack()
end=m.node_tree.nodes.new('ShaderNodeOutputMaterial');m.node_tree.links.new(t.outputs['Color'],end.inputs['Surface']);o.data.materials.append(m)
p=out/'face-texture-interop.glb';bpy.ops.export_scene.gltf(filepath=str(p),export_format='GLB',use_selection=True)
data=p.read_bytes();n,_=struct.unpack_from('<II',data,12);g=json.loads(data[20:20+n]);a=g['materials'][0]
assert 'KHR_materials_unlit'in a.get('extensions',{}) and 'baseColorTexture'in a.get('pbrMetallicRoughness',{})
assert all('bufferView'in im and 'uri'not in im for im in g['images'])
(R/'evidence/face-texture-glb-interop.json').write_text(json.dumps({'status':'PASS_ACTUAL_EXPORTER_EMBEDDED_UNLIT_TEXTURE','blender_version':bpy.app.version_string,'glb_sha256':hashlib.sha256(data).hexdigest(),'material':a,'image_count':len(g['images']),'scope':'Texture interoperability only, not a geometry or appearance approval.'},indent=2))
print('FACE_GLB_INTEROP_PASS',flush=True)

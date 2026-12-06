"""Read source model metadata only. Run Blender --background --disable-autoexec."""
import bpy,json
from pathlib import Path
from mathutils import Vector

HERE=Path(__file__).resolve().parent
OUT=HERE/'evidence';OUT.mkdir(exist_ok=True)
def box(obj):
    coords=[obj.matrix_world@Vector(c) for c in obj.bound_box]
    return {'min':[min(v[i] for v in coords) for i in range(3)],'max':[max(v[i] for v in coords) for i in range(3)]}

data={'blender':bpy.app.version_string,'background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'active_scene':bpy.context.scene.name,'scenes':[],'materials':[],'images':[]}
for scene in bpy.data.scenes:
    entry={'name':scene.name,'objects':[]}
    for o in scene.objects:
        item={'name':o.name,'type':o.type,'hide_render':o.hide_render,'hide_viewport':o.hide_viewport,'hide_get':o.hide_get(),'collections':[c.name for c in o.users_collection],'location':list(o.location),'rotation':list(o.rotation_euler),'scale':list(o.scale),'parent':o.parent.name if o.parent else None}
        if o.type=='MESH':
            item.update(vertices=len(o.data.vertices),polygons=len(o.data.polygons),materials=[m.name if m else None for m in o.data.materials],vertex_groups=[v.name for v in o.vertex_groups],modifiers=[{'name':m.name,'type':m.type,'show_render':m.show_render} for m in o.modifiers],bounds=box(o),shape_keys=list(o.data.shape_keys.key_blocks.keys()) if o.data.shape_keys else [])
        if o.type=='ARMATURE':
            item['bones']=[{'name':b.name,'head':list(b.head_local),'tail':list(b.tail_local),'parent':b.parent.name if b.parent else None} for b in o.data.bones]
        entry['objects'].append(item)
    data['scenes'].append(entry)
for m in bpy.data.materials:
    data['materials'].append({'name':m.name,'nodes':[{'name':n.name,'type':n.type,'image':n.image.name if n.type=='TEX_IMAGE' and n.image else None} for n in m.node_tree.nodes] if m.use_nodes else [],'diffuse':list(m.diffuse_color)})
for im in bpy.data.images: data['images'].append({'name':im.name,'size':list(im.size),'packed':bool(im.packed_file),'filepath':im.filepath})
(OUT/'source-inventory.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'scene':data['active_scene'],'scenes':[{'name':s['name'],'objects':len(s['objects']),'meshes':sum(o['type']=='MESH' for o in s['objects'])} for s in data['scenes']],'background':data['background'],'autoexec':data['autoexec'],'inventory':str(OUT/'source-inventory.json')},ensure_ascii=False))

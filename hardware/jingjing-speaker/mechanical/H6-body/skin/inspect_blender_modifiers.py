import bpy,json
from pathlib import Path
R=Path(__file__).resolve().parent
rows=[{'name':o.name,'source':o.get('source_object'),'modifiers':[{'name':m.name,'type':m.type,'show_render':m.show_render,'show_viewport':m.show_viewport,'thickness':getattr(m,'thickness',None),'offset':getattr(m,'offset',None),'levels':getattr(m,'levels',None),'render_levels':getattr(m,'render_levels',None)}for m in o.modifiers]}for o in bpy.context.scene.objects if o.type=='MESH'and'source_object'in o]
(R/'evidence/source-modifier-inventory.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows[:9],indent=2))

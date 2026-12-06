"""Read final saved scene without mutation; verify CAD scale and unchanged character."""
import bpy,json,hashlib,numpy as np
from pathlib import Path
R=Path(__file__).resolve().parent
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
report=json.loads((R/'support-cad-report.json').read_text(encoding='utf-8'))
actual={o.name:o for o in bpy.context.scene.objects if o.get('support_concept')}
assert set(actual)=={p['name'] for p in report['parts']}
checks=[]
for p in report['parts']:
    o=actual[p['name']];v=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])*1000
    err=float(np.max(np.abs(np.array([v.min(0),v.max(0)])-np.array(p['bounds_mm']))))
    assert err<.1,(p['name'],err)
    checks.append({'part':p['name'],'cad_bounds_max_error_mm':err,'tolerance_mm':.1})
current={o['source_object']:o for o in bpy.context.scene.objects if 'source_object' in o}
source=R.parents[1]/'H1R3-face/output/Jingjing_H1R3e_face_candidate.blend'
with bpy.data.libraries.load(str(source),link=False) as (a,b):b.objects=a.objects
incoming={o['source_object']:o for o in b.objects if o and 'source_object' in o}
assert set(current)==set(incoming) and len(current)==66
character_checks=[]
for name,o in current.items():
    a=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices]);ref=incoming[name];b=np.array([tuple(ref.matrix_world@v.co) for v in ref.data.vertices]);assert a.shape==b.shape and np.array_equal(a,b),name
    character_checks.append({'source':name,'coordinates_identical':True})
out={'status':'SAVED_SCENE_GEOMETRY_READBACK_PASS_NOT_ASSEMBLY_APPROVAL','source_face_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'cad_report_sha256':hashlib.sha256((R/'support-cad-report.json').read_bytes()).hexdigest(),'support_parts':checks,'character_meshes':character_checks,'geometry_scale':'Blender metres, CAD millimetres; STL bbox tolerance0.1mm','limits':['No character-support collision, load path, material strength or manufacturability pass is inferred.','The two upper attachment holes are still proposed interfaces.']}
(R/'saved-scene-readback.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS:18 CAD parts and66 unchanged character meshes',flush=True)

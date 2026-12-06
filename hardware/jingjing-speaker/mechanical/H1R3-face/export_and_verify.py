"""Export one final face candidate; prove other meshes remain unchanged."""
import bpy,json,hashlib,struct,numpy as np,math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent;PRE=ROOT/'preview-final';PRE.mkdir(exist_ok=True)
assert bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute
s=bpy.context.scene;character=[o for o in s.objects if o.type=='MESH' and 'source_object' in o];current={o['source_object']:np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices]) for o in character}
original=ROOT.parent/'H1R2/output/Jingjing_H1R2_A2_appearance_candidate.blend'
assert hashlib.sha256(original.read_bytes()).hexdigest()=='19af56ace9a189f98d86e599fdbcd5fb326658928ba798bd7d0b753387b9e76a'
with bpy.data.libraries.load(str(original),link=False) as (available,chosen):chosen.scenes=['R2_A2']
old=chosen.scenes[0];rows=[]
for o in [o for o in old.objects if o.type=='MESH' and 'source_object' in o]:
 name=o['source_object'];v=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices]);same=name!='Head' and v.shape==current[name].shape and np.array_equal(v,current[name]);row={'source':name,'original_vertices':len(v),'current_vertices':len(current[name]),'coordinates_identical':same}
 if name!='Head':assert same,name;row['max_delta_mm']=float(np.abs(v-current[name]).max()*1000)
 rows.append(row)
bpy.context.window.scene=s
keep=set(s.objects)
for o in list(bpy.data.objects):
 if o not in keep:bpy.data.objects.remove(o,do_unlink=True)
for other in list(bpy.data.scenes):
 if other!=s:bpy.data.scenes.remove(other)
s['status']='FACE_STYLE_CANDIDATE_PENDING_USER_REVIEW_BODY_NOT_APPROVED'
s['face_scope']='Only Head mesh and its materials changed; all other character coordinates exactly equal H1R2 A2.'
for view,angle in [('front',0),('threequarter',25)]:
 target=Vector((0,-.002,.216));a=math.radians(angle);cam=s.camera;cam.data.ortho_scale=.087;cam.location=target+Vector((math.sin(a),-math.cos(a),0))*.65;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();s.render.resolution_x=900;s.render.resolution_y=900;s.cycles.samples=24;s.render.filepath=str(PRE/('H1R3_face_'+view+'.png'));bpy.ops.render.render(write_still=True)
for txt in bpy.data.texts:txt.use_module=False
bpy.data.orphans_purge(do_recursive=True);bpy.ops.file.pack_all();bpy.ops.object.select_all(action='DESELECT')
for o in character:o.select_set(True)
bpy.context.view_layer.objects.active=character[0]
blend=ROOT/'output/Jingjing_H1R3_face_candidate.blend';glb=ROOT/'output/Jingjing_H1R3_face_candidate.glb';bpy.ops.wm.save_as_mainfile(filepath=str(blend),check_existing=False)
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_extras=True,export_apply=False,export_yup=True,export_animations=False)
blob=glb.read_bytes();magic,version,length=struct.unpack_from('<III',blob);chunk,kind=struct.unpack_from('<II',blob,12);assert magic==0x46546c67 and version==2 and length==len(blob) and kind==0x4e4f534a;doc=json.loads(blob[20:20+chunk]);mats=doc['materials'];unlit=[]
for name in ['H1R3_Painted_Skin','H1R3_Painted_Blue_Iris']:
 idx=next(i for i,x in enumerate(mats) if x['name']==name);mat=mats[idx];assert 'KHR_materials_unlit' in mat.get('extensions',{}),name;prims=[p for mesh in doc['meshes'] for p in mesh['primitives'] if p.get('material')==idx];assert prims and all('COLOR_0' in p['attributes'] for p in prims);unlit.append({'material':name,'unlit_verified':True,'vertex_COLOR_0_verified':True,'primitive_count':len(prims)})
report={'status':'GEOMETRY_EXPORT_CHECKS_PASS_FACE_AND_BODY_APPEARANCE_NOT_ACCEPTED','background':bpy.app.background,'autoexec':bpy.context.preferences.filepaths.use_scripts_auto_execute,'source_H1R2_unchanged':True,'mesh_count':len(character),'total_vertices':sum(len(o.data.vertices) for o in character),'non_head_meshes_exactly_unchanged':all(r['coordinates_identical'] for r in rows if r['source']!='Head'),'checks':rows,'gltf_material_checks':unlit,'outputs':[{'file':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [blend,glb]],'not_claimed':['uncanny-valley response solved','user approval','printability','mechanical stability','sound quality'],'render':{'resolution':[900,900],'samples':24,'orthographic_field_mm':87}}
(ROOT/'evidence/final-export-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('FACE_FINAL_EXPORT_AND_CHECKS_PASS',flush=True)
